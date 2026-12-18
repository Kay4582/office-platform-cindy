# -*- coding: utf-8 -*-
"""R-336 Phase 1 · Cindy 只读导入/缓存模块

职责（不依赖 server.py / HTTP Handler，可独立单测）：
  - 只读打开 Cindy 本地库（file:...?mode=ro + query_only，短事务、不阻塞、不写 Cindy）
  - Cindy schema 探针（表/列白名单 + migration_history 摘要，不含路径）
  - 在平台自有库幂等建表 cindy_* 镜像表（白名单列，不整库镜像）
  - 水位增量幂等同步：
      * bots/sessions/links/usage（小表每次幂等 upsert/刷新）
      * messages 按 rowid 水位增量，仅导入 role IN ('user','assistant') 且
        rewind_at IS NULL、所属 session.status != 'deleted' 的工作内容；
        排除 tool_use/tool_result/thinking（role 过滤）；同时维护会话 last_message_at
      * subagent_runs 仅导入摘要/用量指标（标题/summary/model/tokens/tool_uses/duration/cost/时间），
        导入 description/activity/returned_result 原文字段
      * daily_model_usage / daily_spend 日用量与花费
  - 只读查询 helper：list_workitems / list_subagent_runs / usage_by_day / summary
  - collect_live_work_cached：按镜像缓存计算真实工作状态，替代每次请求对 messages 做
    全表 GROUP BY；返回与既有 collect_live_work() 相同的 (available, warning, by_uid)

server.py 只读路由接线由后端负责（`ensure_mirror_tables(conn)` + `sync_cindy_read(...)`
+ `collect_live_work_cached(...)` + 查询 helper）。
"""
import base64
import json
import os
import pathlib
import sqlite3
import time

LIVE_STALE_MS = 15 * 60 * 1000
MIRROR_PREFIX = "cindy_"
WORK_ROLES = ("user", "assistant")
SUBAGENT_SUMMARY_MAX = 8192
DEFAULT_BATCH_SIZE = 2000

# ---------------------------------------------------------------- 镜像表 DDL

MIRROR_DDL = (
    """CREATE TABLE IF NOT EXISTS cindy_bots(
        bot_id TEXT PRIMARY KEY,
        uid TEXT NOT NULL DEFAULT '',
        display_name TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        avatar TEXT NOT NULL DEFAULT '',
        avatar_color TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT '',
        current_version INTEGER NOT NULL DEFAULT 0,
        canonical_session_id TEXT NOT NULL DEFAULT '',
        created_at INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL DEFAULT 0,
        synced_at INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS cindy_session_links(
        link_id TEXT PRIMARY KEY,
        bot_id TEXT NOT NULL,
        uid TEXT NOT NULL DEFAULT '',
        session_id TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT '',
        profile_version INTEGER NOT NULL DEFAULT 0,
        created_at INTEGER NOT NULL DEFAULT 0,
        archived_at INTEGER
    )""",
    "CREATE INDEX IF NOT EXISTS idx_cindy_links_session ON cindy_session_links(session_id)",
    "CREATE INDEX IF NOT EXISTS idx_cindy_links_bot ON cindy_session_links(bot_id)",
    """CREATE TABLE IF NOT EXISTS cindy_sessions(
        session_id TEXT PRIMARY KEY,
        title TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT '',
        created_by_bot_id TEXT NOT NULL DEFAULT '',
        created_at INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL DEFAULT 0,
        active_turn_started_at INTEGER,
        last_turn_ended_at INTEGER,
        last_activity_at INTEGER,
        last_message_at INTEGER,
        archived_at INTEGER,
        synced_at INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS cindy_work_items(
        message_id TEXT PRIMARY KEY,
        source_rowid INTEGER NOT NULL,
        session_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at INTEGER NOT NULL DEFAULT 0,
        agent_kind TEXT NOT NULL DEFAULT '',
        synced_at INTEGER NOT NULL DEFAULT 0
    )""",
    "CREATE INDEX IF NOT EXISTS idx_cindy_work_session_time ON cindy_work_items(session_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_cindy_work_time ON cindy_work_items(created_at)",
    """CREATE TABLE IF NOT EXISTS cindy_subagent_runs(
        run_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        model TEXT NOT NULL DEFAULT '',
        total_tokens INTEGER NOT NULL DEFAULT 0,
        tool_uses INTEGER NOT NULL DEFAULT 0,
        duration_ms INTEGER NOT NULL DEFAULT 0,
        cost_usd REAL,
        started_at INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL DEFAULT 0,
        ended_at INTEGER,
        synced_at INTEGER NOT NULL DEFAULT 0
    )""",
    "CREATE INDEX IF NOT EXISTS idx_cindy_subagent_session ON cindy_subagent_runs(session_id, updated_at)",
    """CREATE TABLE IF NOT EXISTS cindy_usage_daily(
        day TEXT NOT NULL,
        agent_kind TEXT NOT NULL DEFAULT '',
        model TEXT NOT NULL DEFAULT '',
        cost_usd REAL NOT NULL DEFAULT 0,
        cost_amount REAL NOT NULL DEFAULT 0,
        cost_currency TEXT NOT NULL DEFAULT '',
        cost_is_approximate INTEGER NOT NULL DEFAULT 0,
        input_tokens INTEGER NOT NULL DEFAULT 0,
        output_tokens INTEGER NOT NULL DEFAULT 0,
        cache_read_tokens INTEGER NOT NULL DEFAULT 0,
        cache_create_tokens INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(day, agent_kind, model, cost_currency)
    )""",
    """CREATE TABLE IF NOT EXISTS cindy_spend_daily(
        day TEXT NOT NULL,
        cost_currency TEXT NOT NULL,
        cost_usd REAL NOT NULL DEFAULT 0,
        cost_amount REAL NOT NULL DEFAULT 0,
        cost_is_approximate INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(day, cost_currency)
    )""",
    """CREATE TABLE IF NOT EXISTS cindy_session_usage_daily(
        day TEXT NOT NULL,
        session_id TEXT NOT NULL,
        tokens INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(day, session_id)
    )""",
    """CREATE TABLE IF NOT EXISTS cindy_sync_meta(
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL DEFAULT '',
        updated_at INTEGER NOT NULL DEFAULT 0
    )""",
)

# 各镜像表白名单列（审计/测试用；列外字段禁止入库）
MIRROR_COLUMNS = {
    "cindy_bots": ["bot_id", "uid", "display_name", "description", "avatar", "avatar_color", "status",
                   "current_version", "canonical_session_id", "created_at", "updated_at", "synced_at"],
    "cindy_session_links": ["link_id", "bot_id", "uid", "session_id", "role", "profile_version",
                            "created_at", "archived_at"],
    "cindy_sessions": ["session_id", "title", "status", "source", "created_by_bot_id", "created_at",
                       "updated_at", "active_turn_started_at", "last_turn_ended_at", "last_activity_at",
                       "last_message_at", "archived_at", "synced_at"],
    "cindy_work_items": ["message_id", "source_rowid", "session_id", "role", "content", "created_at",
                         "agent_kind", "synced_at"],
    "cindy_subagent_runs": ["run_id", "session_id", "status", "title", "description", "summary", "model", "total_tokens",
                            "tool_uses", "duration_ms", "cost_usd", "started_at", "updated_at", "ended_at",
                            "synced_at"],
    "cindy_usage_daily": ["day", "agent_kind", "model", "cost_usd", "cost_amount", "cost_currency",
                          "cost_is_approximate", "input_tokens", "output_tokens", "cache_read_tokens",
                          "cache_create_tokens", "updated_at"],
    "cindy_spend_daily": ["day", "cost_currency", "cost_usd", "cost_amount", "cost_is_approximate", "updated_at"],
    "cindy_session_usage_daily": ["day", "session_id", "tokens", "updated_at"],
    "cindy_sync_meta": ["key", "value", "updated_at"],
}

# Cindy 源库只读探针要求（表 -> 必需列）；其它列不读取
REQUIRED_CINDY_COLUMNS = {
    "bot_profiles": ["id", "display_name", "description", "avatar", "avatar_color", "status",
                     "current_version", "canonical_session_id", "created_at", "updated_at"],
    "sessions": ["id", "title", "status", "source", "created_by_session", "created_at", "updated_at",
                 "active_turn_started_at", "last_turn_ended_at", "last_activity_at"],
    "messages": ["id", "session_id", "role", "content", "created_at", "rewind_at", "agent_kind"],
    "bot_session_links": ["id", "bot_id", "session_id", "role", "profile_version", "created_at", "archived_at"],
    "subagent_runs": ["id", "session_id", "status", "title", "summary", "model", "total_tokens", "tool_uses",
                      "duration_ms", "cost_usd", "started_at", "updated_at", "ended_at", "rewind_at", "deleted_at"],
    "migration_history": ["seq", "file_name", "content_hash"],
}
OPTIONAL_USAGE_TABLES = {
    "daily_model_usage": ["day", "agent_kind", "model", "cost_usd", "cost_amount", "cost_currency",
                          "cost_is_approximate", "input_tokens", "output_tokens", "cache_read_tokens",
                          "cache_create_tokens", "updated_at"],
    "daily_spend": ["day", "cost_currency", "cost_usd", "cost_amount", "cost_is_approximate", "updated_at"],
    "daily_session_usage": ["day", "session_id", "tokens", "updated_at"],
}


# ---------------------------------------------------------------- 基础工具

def _query(con, sql, params=()):
    """执行只读查询并返回 sqlite3.Row 列表（不依赖调用方连接 row_factory）。"""
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    return cur.execute(sql, params).fetchall()


def _now_ms():
    return int(time.time() * 1000)


def _ms_iso(ms):
    try:
        if ms is None or ms <= 0:
            return ""
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(ms) / 1000.0))
    except Exception:
        return ""


def _ts_to_ms(value):
    """兼容毫秒整数 / 秒整数 / ISO 字符串的时间戳归一为毫秒。"""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        v = int(value)
        if v <= 0:
            return None
        return v if v >= 100000000000 else v * 1000
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            if s.endswith("Z"):
                s = s[:-1] + "+00:00"
            import datetime
            dt = datetime.datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            return int(dt.timestamp() * 1000)
        except Exception:
            try:
                return _ts_to_ms(int(s))
            except Exception:
                return None
    return None


def _parse_created_bot_id(raw):
    """从 sessions.created_by_session 解析 botId（与 server.py 既有口径一致）。"""
    if not raw:
        return ""
    try:
        obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except Exception:
        return ""
    if isinstance(obj, dict) and isinstance(obj.get("botId"), str):
        return obj["botId"]
    return ""


def _match_bot_member(display_name, members):
    """按中文名+花名匹配平台伙伴 uid（与 server.py _match_bot_member 同口径；仅 12 伙伴）。"""
    if not isinstance(display_name, str) or not display_name.strip():
        return ""
    dn = display_name.strip()
    for m in members or []:
        if not m or m.get("is_boss"):
            continue
        name = m.get("name") or ""
        alias = m.get("alias") or ""
        if not name:
            continue
        if (dn.startswith(name + "（") or dn == name) and (not alias or alias in dn):
            return str(m.get("id") or "")
    for m in members or []:
        if not m or m.get("is_boss"):
            continue
        name = m.get("name") or ""
        alias = m.get("alias") or ""
        if name and name in dn and (not alias or alias in dn):
            return str(m.get("id") or "")
    # 兜底：Cindy display_name 改名（职位/花名变化）后中文名仍在「中文名（…）」开头，按中文名唯一归属
    for m in members or []:
        if not m or m.get("is_boss"):
            continue
        name = m.get("name") or ""
        if name and (dn.startswith(name + "（") or dn == name):
            return str(m.get("id") or "")
    return ""


# ---------------------------------------------------------------- 只读连接/探针

def open_ro(path, busy_timeout_ms=300, timeout_s=1.0):
    """只读打开 Cindy 库：优先 file:...?mode=ro，失败退回普通连接并 PRAGMA query_only=1。
    调用方负责 close()。返回 sqlite3.Connection（row_factory=sqlite3.Row）。"""
    if not path:
        raise ValueError("cindy db path required")
    con = None
    try:
        uri = pathlib.Path(os.path.abspath(path)).as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=timeout_s)
        con.execute("PRAGMA busy_timeout=%d" % int(busy_timeout_ms))
    except Exception:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass
        con = sqlite3.connect(os.path.abspath(path), timeout=timeout_s)
        try:
            con.execute("PRAGMA query_only=1")
            con.execute("PRAGMA busy_timeout=%d" % int(busy_timeout_ms))
        except Exception:
            try:
                con.close()
            except Exception:
                pass
            raise
    con.row_factory = sqlite3.Row
    return con


def resolve_cindy_db(explicit_path=""):
    """解析 Cindy 活动库路径（不对外暴露）：显式参数 > OFFICE_CINDY_DB > %APPDATA%/Cindy/cindy-*.db（排除 local，按 mtime 最新且含 sessions+bot_profiles）。
    仅返回路径字符串；找不到返回 ''。"""
    def _valid(fp):
        con = None
        try:
            con = open_ro(fp)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            return "sessions" in tables and "bot_profiles" in tables
        except Exception:
            return False
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass

    p = (explicit_path or "").strip()
    if p:
        p = os.path.abspath(p)
        return p if os.path.isfile(p) else ""
    env = (os.environ.get("OFFICE_CINDY_DB") or "").strip()
    if env:
        env = os.path.abspath(env)
        return env if os.path.isfile(env) else ""
    appdata = (os.environ.get("APPDATA") or "").strip()
    if not appdata:
        return ""
    cdir = os.path.join(appdata, "Cindy")
    try:
        names = os.listdir(cdir)
    except OSError:
        return ""
    cands = []
    for fn in names:
        if not fn.startswith("cindy-") or not fn.endswith(".db") or fn == "cindy-local-v1.db":
            continue
        fp = os.path.join(cdir, fn)
        if os.path.isfile(fp):
            cands.append(fp)
    cands.sort(key=lambda fp: os.path.getmtime(fp), reverse=True)
    for fp in cands[:5]:
        if _valid(fp):
            return fp
    return ""


def schema_probe(con):
    """Cindy 只读 schema 探针（接受连接）。返回 dict，不含绝对路径。"""
    out = {
        "ok": False, "missing_tables": [], "missing_columns": [],
        "tables": [], "migration_rows": 0, "migration_max_seq": 0,
        "last_migration_file": "", "last_migration_hash": "",
        "usage_available": False, "spend_available": False, "session_usage_available": False,
    }
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    except Exception:
        return out
    out["tables"] = sorted(t for t in tables if not t.startswith("sqlite_"))
    for t, cols in REQUIRED_CINDY_COLUMNS.items():
        if t not in tables:
            out["missing_tables"].append(t)
            continue
        try:
            have = {r[1] for r in con.execute('PRAGMA table_info("%s")' % t).fetchall()}
        except Exception:
            have = set()
        miss = [c for c in cols if c not in have]
        if miss:
            out["missing_columns"].append({"table": t, "columns": miss})
    if "daily_model_usage" in tables:
        try:
            have = {r[1] for r in con.execute('PRAGMA table_info("daily_model_usage")').fetchall()}
            out["usage_available"] = all(c in have for c in OPTIONAL_USAGE_TABLES["daily_model_usage"])
        except Exception:
            out["usage_available"] = False
    if "daily_spend" in tables:
        try:
            have = {r[1] for r in con.execute('PRAGMA table_info("daily_spend")').fetchall()}
            out["spend_available"] = all(c in have for c in OPTIONAL_USAGE_TABLES["daily_spend"])
        except Exception:
            out["spend_available"] = False
    if "daily_session_usage" in tables:
        try:
            have = {r[1] for r in con.execute('PRAGMA table_info("daily_session_usage")').fetchall()}
            out["session_usage_available"] = all(c in have for c in OPTIONAL_USAGE_TABLES["daily_session_usage"])
        except Exception:
            out["session_usage_available"] = False
    if "migration_history" in tables:
        try:
            r = con.execute("SELECT COUNT(*), MAX(seq) FROM migration_history").fetchone()
            out["migration_rows"] = int(r[0] or 0)
            out["migration_max_seq"] = int(r[1] or 0)
            last = con.execute("SELECT file_name, content_hash FROM migration_history ORDER BY seq DESC LIMIT 1").fetchone()
            if last:
                out["last_migration_file"] = str(last[0] or "")
                out["last_migration_hash"] = str(last[1] or "")
        except Exception:
            pass
    out["ok"] = (not out["missing_tables"]) and (not out["missing_columns"])
    return out


# ---------------------------------------------------------------- 平台镜像表

def ensure_mirror_tables(con):
    """在平台自有库幂等建 cindy_* 镜像表（不含任何 Cindy 路径/凭据）。"""
    for ddl in MIRROR_DDL:
        con.execute(ddl)
    # 兼容旧镜像库的增量换列（仅补缺失列，不动已有数据）
    try:
        for tbl, want_cols in MIRROR_COLUMNS.items():
            have = {r[1] for r in con.execute("PRAGMA table_info(" + tbl + ")").fetchall()}
            if not have:
                continue
            for col in want_cols:
                if col not in have:
                    con.execute("ALTER TABLE " + tbl + " ADD COLUMN " + col + " TEXT NOT NULL DEFAULT ''")
    except Exception:
        pass
    try:
        con.commit()
    except Exception:
        pass
    return True


def _read_platform_members(con):
    """从平台 users 表读取伙伴名册（用于 display_name -> uid 归属）；失败退回空列表。"""
    try:
        rows = con.execute("SELECT id,name,alias,role,dept,color,is_boss FROM users ORDER BY rowid").fetchall()
        out = []
        for r in rows:
            out.append({"id": r[0], "name": r[1], "alias": r[2], "role": r[3], "dept": r[4],
                        "color": r[5], "is_boss": bool(r[6])})
        return out
    except Exception:
        return []


def _meta_get(con, key, default=""):
    try:
        r = con.execute("SELECT value FROM cindy_sync_meta WHERE key=?", (key,)).fetchone()
        return r[0] if r and r[0] is not None else default
    except Exception:
        return default


def _meta_set(con, key, value, now_ms):
    con.execute(
        "INSERT INTO cindy_sync_meta(key,value,updated_at) VALUES(?,?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (key, str(value), now_ms),
    )


def _delete_missing(con, table, key_col, keep_keys):
    keep = set(keep_keys)
    try:
        existing = [r[0] for r in con.execute('SELECT "%s" FROM "%s"' % (key_col, table)).fetchall()]
    except Exception:
        return 0
    remove = [k for k in existing if k not in keep]
    for i in range(0, len(remove), 500):
        chunk = remove[i:i + 500]
        con.executemany('DELETE FROM "%s" WHERE "%s"=?' % (table, key_col), [(k,) for k in chunk])
    return len(remove)


def _empty_caches(con):
    for t in ("cindy_work_items", "cindy_subagent_runs", "cindy_sessions", "cindy_session_links",
              "cindy_bots", "cindy_usage_daily", "cindy_spend_daily", "cindy_session_usage_daily"):
        con.execute('DELETE FROM "%s"' % t)
    try:
        con.execute("DELETE FROM cindy_sync_meta WHERE key IN ('messages_rowid','messages_max_created_at','messages_last_id','last_sync_at','last_full_sync_at')")
    except Exception:
        pass


# ---------------------------------------------------------------- 同步

def sync_cindy_read(platform_con, cindy_path=None, members=None, full=False, batch_size=DEFAULT_BATCH_SIZE,
                    max_batches=None, sync_messages=True, now_ms=None):
    """只读同步 Cindy -> 平台 cindy_* 镜像表（幂等、水位增量）。
    返回 dict：ok/full/stats/watermark/warning/error；不包含 Cindy 绝对路径。"""
    t_start = now_ms if now_ms is not None else _now_ms()
    out = {
        "ok": False, "full": bool(full), "error": "", "warning": "",
        "stats": {"bots": 0, "links": 0, "sessions": 0, "work_items_inserted": 0, "work_items_total": 0,
                  "subagent_runs": 0, "usage_rows": 0, "spend_rows": 0, "deleted_work_removed": 0},
        "watermark": {"messages_rowid": 0, "messages_max_created_at": 0},
        "synced_at": t_start, "schema_ok": False,
    }
    path = cindy_path if cindy_path is not None else resolve_cindy_db()
    if not path or not os.path.isfile(path):
        out["error"] = "cindy_unavailable"
        out["warning"] = "Cindy 活动库暂不可用，已降级"
        return out
    ensure_mirror_tables(platform_con)
    ccon = None
    try:
        ccon = open_ro(path)
        probe = schema_probe(ccon)
        out["schema_ok"] = bool(probe.get("ok"))
        if not probe.get("ok"):
            out["error"] = "cindy_schema_mismatch"
            out["warning"] = "Cindy 库结构不符合预期，已暂停只读同步"
            out["probe"] = {k: probe.get(k) for k in ("missing_tables", "missing_columns", "migration_rows", "migration_max_seq")}
            return out
        members = members if members is not None else _read_platform_members(platform_con)
        # 确保起始事务状态干净
        try:
            platform_con.commit()
        except Exception:
            pass
        if full:
            _empty_caches(platform_con)
        # ---------- 1) bots / links / sessions / usage / spend（小表全量幂等） ----------
        bot_rows = ccon.execute(
            "SELECT id, display_name, description, avatar, avatar_color, status, current_version, "
            "canonical_session_id, created_at, updated_at FROM bot_profiles"
        ).fetchall()
        bot_to_uid = {}
        keep_bots = []
        for r in bot_rows:
            bid = str(r["id"])
            keep_bots.append(bid)
            uid = _match_bot_member(r["display_name"], members)
            bot_to_uid[bid] = uid
            platform_con.execute(
                """INSERT INTO cindy_bots(bot_id,uid,display_name,description,avatar,avatar_color,status,
                       current_version,canonical_session_id,created_at,updated_at,synced_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(bot_id) DO UPDATE SET
                     uid=excluded.uid, display_name=excluded.display_name, description=excluded.description,
                     avatar=excluded.avatar, avatar_color=excluded.avatar_color, status=excluded.status,
                     current_version=excluded.current_version, canonical_session_id=excluded.canonical_session_id,
                     created_at=excluded.created_at, updated_at=excluded.updated_at, synced_at=excluded.synced_at""",
                (bid, uid, str(r["display_name"] or ""), str(r["description"] or ""), str(r["avatar"] or ""),
                 str(r["avatar_color"] or ""), str(r["status"] or ""), int(r["current_version"] or 0),
                 str(r["canonical_session_id"] or ""), int(r["created_at"] or 0), int(r["updated_at"] or 0), t_start),
            )
        out["stats"]["bots"] = len(keep_bots)
        _delete_missing(platform_con, "cindy_bots", "bot_id", keep_bots)

        link_rows = ccon.execute(
            "SELECT id, bot_id, session_id, role, profile_version, created_at, archived_at FROM bot_session_links"
        ).fetchall()
        keep_links = []
        for r in link_rows:
            lid = str(r["id"])
            keep_links.append(lid)
            bid = str(r["bot_id"] or "")
            platform_con.execute(
                """INSERT INTO cindy_session_links(link_id,bot_id,uid,session_id,role,profile_version,created_at,archived_at)
                   VALUES(?,?,?,?,?,?,?,?)
                   ON CONFLICT(link_id) DO UPDATE SET
                     bot_id=excluded.bot_id, uid=excluded.uid, session_id=excluded.session_id, role=excluded.role,
                     profile_version=excluded.profile_version, created_at=excluded.created_at, archived_at=excluded.archived_at""",
                (lid, bid, bot_to_uid.get(bid, ""), str(r["session_id"] or ""), str(r["role"] or ""),
                 int(r["profile_version"] or 0), int(r["created_at"] or 0),
                 int(r["archived_at"]) if r["archived_at"] is not None else None),
            )
        out["stats"]["links"] = len(keep_links)
        _delete_missing(platform_con, "cindy_session_links", "link_id", keep_links)

        # 保留 sessions 既有 last_message_at（增量/全量 message 扫描会更新它）
        old_last_msg = {}
        if not full:
            try:
                for r in platform_con.execute("SELECT session_id,last_message_at FROM cindy_sessions").fetchall():
                    old_last_msg[r[0]] = r[1]
            except Exception:
                old_last_msg = {}
        sess_rows = ccon.execute(
            "SELECT id, title, status, source, created_by_session, created_at, updated_at, "
            "active_turn_started_at, last_turn_ended_at, last_activity_at, archived_at FROM sessions"
        ).fetchall()
        keep_sessions = []
        session_last_msg = dict(old_last_msg)
        for r in sess_rows:
            sid = str(r["id"])
            keep_sessions.append(sid)
            platform_con.execute(
                """INSERT INTO cindy_sessions(session_id,title,status,source,created_by_bot_id,created_at,updated_at,
                       active_turn_started_at,last_turn_ended_at,last_activity_at,last_message_at,archived_at,synced_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(session_id) DO UPDATE SET
                     title=excluded.title, status=excluded.status, source=excluded.source,
                     created_by_bot_id=excluded.created_by_bot_id, created_at=excluded.created_at,
                     updated_at=excluded.updated_at, active_turn_started_at=excluded.active_turn_started_at,
                     last_turn_ended_at=excluded.last_turn_ended_at, last_activity_at=excluded.last_activity_at,
                     archived_at=excluded.archived_at, synced_at=excluded.synced_at""",
                (sid, str(r["title"] or ""), str(r["status"] or ""), str(r["source"] or ""),
                 _parse_created_bot_id(r["created_by_session"]), int(r["created_at"] or 0),
                 int(r["updated_at"] or 0),
                 int(r["active_turn_started_at"]) if r["active_turn_started_at"] is not None else None,
                 int(r["last_turn_ended_at"]) if r["last_turn_ended_at"] is not None else None,
                 int(r["last_activity_at"]) if r["last_activity_at"] is not None else None,
                 session_last_msg.get(sid), int(r["archived_at"]) if r["archived_at"] is not None else None,
                 t_start),
            )
        out["stats"]["sessions"] = len(keep_sessions)
        _delete_missing(platform_con, "cindy_sessions", "session_id", keep_sessions)

        # usage（小表全量刷新）
        if probe.get("usage_available"):
            urows = ccon.execute(
                "SELECT day, agent_kind, model, cost_usd, cost_amount, cost_currency, cost_is_approximate, "
                "input_tokens, output_tokens, cache_read_tokens, cache_create_tokens, updated_at FROM daily_model_usage"
            ).fetchall()
            platform_con.execute("DELETE FROM cindy_usage_daily")
            for r in urows:
                platform_con.execute(
                    """INSERT INTO cindy_usage_daily(day,agent_kind,model,cost_usd,cost_amount,cost_currency,
                           cost_is_approximate,input_tokens,output_tokens,cache_read_tokens,cache_create_tokens,updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(r["day"] or ""), str(r["agent_kind"] or ""), str(r["model"] or ""),
                     float(r["cost_usd"] or 0), float(r["cost_amount"] or 0), str(r["cost_currency"] or ""),
                     1 if r["cost_is_approximate"] else 0, int(r["input_tokens"] or 0), int(r["output_tokens"] or 0),
                     int(r["cache_read_tokens"] or 0), int(r["cache_create_tokens"] or 0), int(r["updated_at"] or 0)),
                )
            out["stats"]["usage_rows"] = len(urows)
        else:
            platform_con.execute("DELETE FROM cindy_usage_daily")
        if probe.get("spend_available"):
            srows = ccon.execute(
                "SELECT day, cost_currency, cost_usd, cost_amount, cost_is_approximate, updated_at FROM daily_spend"
            ).fetchall()
            platform_con.execute("DELETE FROM cindy_spend_daily")
            for r in srows:
                platform_con.execute(
                    """INSERT INTO cindy_spend_daily(day,cost_currency,cost_usd,cost_amount,cost_is_approximate,updated_at)
                       VALUES(?,?,?,?,?,?)""",
                    (str(r["day"] or ""), str(r["cost_currency"] or ""), float(r["cost_usd"] or 0),
                     float(r["cost_amount"] or 0), 1 if r["cost_is_approximate"] else 0, int(r["updated_at"] or 0)),
                )
            out["stats"]["spend_rows"] = len(srows)
        else:
            platform_con.execute("DELETE FROM cindy_spend_daily")
        if probe.get("session_usage_available"):
            sur = ccon.execute("SELECT day, session_id, tokens, updated_at FROM daily_session_usage").fetchall()
            platform_con.execute("DELETE FROM cindy_session_usage_daily")
            for r in sur:
                platform_con.execute(
                    "INSERT INTO cindy_session_usage_daily(day,session_id,tokens,updated_at) VALUES(?,?,?,?)",
                    (str(r["day"] or ""), str(r["session_id"] or ""), int(r["tokens"] or 0), int(r["updated_at"] or 0)),
                )
        else:
            platform_con.execute("DELETE FROM cindy_session_usage_daily")

        # ---------- 2) subagent_runs（小表全量刷新，仅摘要/指标） ----------
        sr_rows = ccon.execute(
            "SELECT id, session_id, status, title, description, summary, model, total_tokens, tool_uses, duration_ms, "
            "cost_usd, started_at, updated_at, ended_at, rewind_at, deleted_at FROM subagent_runs"
        ).fetchall()
        platform_con.execute("DELETE FROM cindy_subagent_runs")
        sr_keep = 0
        for r in sr_rows:
            if r["rewind_at"] is not None or r["deleted_at"] is not None:
                continue
            summary = str(r["summary"] or "")
            if len(summary) > SUBAGENT_SUMMARY_MAX:
                summary = summary[:SUBAGENT_SUMMARY_MAX]
            desc = str(r["description"] or "")
            if len(desc) > SUBAGENT_SUMMARY_MAX:
                desc = desc[:SUBAGENT_SUMMARY_MAX]
            platform_con.execute(
                """INSERT INTO cindy_subagent_runs(run_id,session_id,status,title,description,summary,model,total_tokens,
                       tool_uses,duration_ms,cost_usd,started_at,updated_at,ended_at,synced_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (str(r["id"]), str(r["session_id"] or ""), str(r["status"] or ""), str(r["title"] or ""),
                 desc, summary, str(r["model"] or ""), int(r["total_tokens"] or 0), int(r["tool_uses"] or 0),
                 int(r["duration_ms"] or 0), (float(r["cost_usd"]) if r["cost_usd"] is not None else None),
                 int(r["started_at"] or 0), int(r["updated_at"] or 0),
                 int(r["ended_at"]) if r["ended_at"] is not None else None, t_start),
            )
            sr_keep += 1
        out["stats"]["subagent_runs"] = sr_keep

        # ---------- 3) messages 水位增量 -> cindy_work_items ----------
        last_rowid = 0 if full else int(_meta_get(platform_con, "messages_rowid", "0") or 0)
        max_created = 0 if full else int(_meta_get(platform_con, "messages_max_created_at", "0") or 0)
        if sync_messages:
            try:
                upper_rowid = int(ccon.execute("SELECT COALESCE(MAX(rowid),0) FROM messages").fetchone()[0] or 0)
            except Exception:
                upper_rowid = 0
            cur = last_rowid
            batches = 0
            inserted = 0
            last_msg_id = str(_meta_get(platform_con, "messages_last_id", "") or "")
            while cur < upper_rowid:
                if max_batches is not None and batches >= int(max_batches):
                    break
                q = (
                    "SELECT m.rowid AS src_rowid, m.id, m.session_id, m.role, m.created_at, m.agent_kind, "
                    "m.rewind_at, s.status AS s_status, "
                    "CASE WHEN m.role IN ('user','assistant') AND m.rewind_at IS NULL "
                    "AND COALESCE(s.status,'') <> 'deleted' THEN m.content ELSE NULL END AS content "
                    "FROM messages m LEFT JOIN sessions s ON s.id = m.session_id "
                    "WHERE m.rowid > ? AND m.rowid <= ? ORDER BY m.rowid ASC LIMIT ?"
                )
                rows = ccon.execute(q, (cur, upper_rowid, int(batch_size))).fetchall()
                if not rows:
                    break
                batches += 1
                for r in rows:
                    rid = int(r["src_rowid"])
                    if rid > cur:
                        cur = rid
                        last_msg_id = str(r["id"])
                    ct = int(r["created_at"] or 0)
                    if ct > max_created:
                        max_created = ct
                    sid = str(r["session_id"] or "")
                    if ct > (session_last_msg.get(sid) or 0):
                        session_last_msg[sid] = ct
                    content = r["content"]
                    if content is None:
                        continue
                    platform_con.execute(
                        """INSERT INTO cindy_work_items(message_id,source_rowid,session_id,role,content,created_at,agent_kind,synced_at)
                           VALUES(?,?,?,?,?,?,?,?)
                           ON CONFLICT(message_id) DO UPDATE SET
                             source_rowid=excluded.source_rowid, session_id=excluded.session_id, role=excluded.role,
                             content=excluded.content, created_at=excluded.created_at, agent_kind=excluded.agent_kind,
                             synced_at=excluded.synced_at""",
                        (str(r["id"]), rid, sid, str(r["role"]), str(content), ct,
                         str(r["agent_kind"] or ""), t_start),
                    )
                    inserted += 1
            last_rowid = cur
            out["stats"]["work_items_inserted"] = inserted
            # 会话 last_message_at 刷新
            for sid, lv in session_last_msg.items():
                if lv is not None:
                    platform_con.execute("UPDATE cindy_sessions SET last_message_at=? WHERE session_id=? AND (last_message_at IS NULL OR last_message_at < ?)", (int(lv), sid, int(lv)))
            # deleted 会话的镜像工作内容清理（source 明确 deleted 时）
            cur_del = platform_con.execute(
                "DELETE FROM cindy_work_items WHERE session_id IN (SELECT session_id FROM cindy_sessions WHERE status='deleted')"
            )
            out["stats"]["deleted_work_removed"] = cur_del.rowcount if cur_del.rowcount and cur_del.rowcount > 0 else 0
            _meta_set(platform_con, "messages_rowid", str(last_rowid), t_start)
            _meta_set(platform_con, "messages_max_created_at", str(max_created), t_start)
            _meta_set(platform_con, "messages_last_id", last_msg_id, t_start)
        else:
            out["stats"]["work_items_inserted"] = 0
            last_rowid = int(_meta_get(platform_con, "messages_rowid", "0") or 0)
            max_created = int(_meta_get(platform_con, "messages_max_created_at", "0") or 0)
        out["stats"]["work_items_total"] = int(platform_con.execute("SELECT COUNT(*) FROM cindy_work_items").fetchone()[0] or 0)
        out["watermark"] = {"messages_rowid": last_rowid, "messages_max_created_at": max_created}
        _meta_set(platform_con, "last_sync_at", str(t_start), t_start)
        if full:
            _meta_set(platform_con, "last_full_sync_at", str(t_start), t_start)
        platform_con.commit()
        out["ok"] = True
        return out
    except Exception as exc:
        try:
            platform_con.rollback()
        except Exception:
            pass
        out["error"] = "sync_failed"
        out["warning"] = "Cindy 只读同步失败（%s）" % type(exc).__name__
        return out
    finally:
        if ccon is not None:
            try:
                ccon.close()
            except Exception:
                pass


# ---------------------------------------------------------------- 只读查询 helper

def summary(platform_con):
    """镜像同步摘要（不含路径/凭据）。"""
    out = {"synced": False, "bots": 0, "sessions": 0, "links": 0, "work_items": 0, "subagent_runs": 0,
           "usage_rows": 0, "spend_rows": 0, "watermark_messages_rowid": 0, "last_sync_at": 0, "last_full_sync_at": 0}
    try:
        for t, key in (("cindy_bots", "bots"), ("cindy_sessions", "sessions"), ("cindy_session_links", "links"),
                       ("cindy_work_items", "work_items"), ("cindy_subagent_runs", "subagent_runs"),
                       ("cindy_usage_daily", "usage_rows"), ("cindy_spend_daily", "spend_rows")):
            try:
                out[key] = int(platform_con.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0] or 0)
            except Exception:
                out[key] = 0
        out["watermark_messages_rowid"] = int(_meta_get(platform_con, "messages_rowid", "0") or 0)
        out["last_sync_at"] = int(_meta_get(platform_con, "last_sync_at", "0") or 0)
        out["last_full_sync_at"] = int(_meta_get(platform_con, "last_full_sync_at", "0") or 0)
        out["synced"] = out["last_sync_at"] > 0
    except Exception:
        pass
    return out


def list_workitems(platform_con, uid=None, bot_id=None, session_id=None, since_ms=None, until_ms=None,
                   limit=50, offset=0):
    """只读工作内容分页查询（仅镜像表；返回 items/total/limit/offset/has_more）。
    过滤口径：工作内容已在同步阶段过滤 role/rewind/deleted；这里按归属/会话/时间分页。"""
    limit = max(1, min(int(limit or 50), 200))
    offset = max(0, int(offset or 0))
    conds = []
    params = []
    if session_id:
        conds.append("w.session_id = ?")
        params.append(str(session_id))
    if uid:
        conds.append("EXISTS (SELECT 1 FROM cindy_session_links l WHERE l.session_id=w.session_id AND l.uid=?)")
        params.append(str(uid))
    if bot_id:
        conds.append("EXISTS (SELECT 1 FROM cindy_session_links l2 WHERE l2.session_id=w.session_id AND l2.bot_id=?)")
        params.append(str(bot_id))
    if since_ms is not None:
        conds.append("w.created_at >= ?")
        params.append(int(since_ms))
    if until_ms is not None:
        conds.append("w.created_at <= ?")
        params.append(int(until_ms))
    conds.append(WORKITEM_DISPLAYABLE_SQL)  # R-339：空信封不展示，total/分页同步扣除
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    total = int(platform_con.execute(
        "SELECT COUNT(*) FROM cindy_work_items w" + where, params
    ).fetchone()[0] or 0)
    rows = _query(platform_con,
        "SELECT w.message_id, w.session_id, w.role, w.content, w.created_at, w.agent_kind, s.title "
        "FROM cindy_work_items w LEFT JOIN cindy_sessions s ON s.session_id = w.session_id"
        + where + " ORDER BY w.created_at DESC, w.message_id DESC LIMIT ? OFFSET ?",
        params + [limit, offset])
    items = []
    for r in rows:
        sid = r["session_id"]
        owners = _query(platform_con,
            "SELECT DISTINCT l.uid, l.bot_id FROM cindy_session_links l WHERE l.session_id=? ORDER BY l.uid, l.bot_id",
            (sid,))
        uids = []
        bids = []
        for o in owners:
            if o["uid"] and o["uid"] not in uids:
                uids.append(o["uid"])
            if o["bot_id"] and o["bot_id"] not in bids:
                bids.append(o["bot_id"])
        items.append({
            "id": r["message_id"], "session_id": sid, "session_title": r["title"] or "",
            "role": r["role"], "content": normalize_workitem_text(r["role"], r["content"]), "created_at": int(r["created_at"] or 0),
            "created_at_iso": _ms_iso(r["created_at"]), "agent_kind": r["agent_kind"] or "",
            "uids": uids, "bot_ids": bids,
        })
    return {"items": items, "total": total, "limit": limit, "offset": offset, "has_more": offset + len(items) < total}


def list_subagent_runs(platform_con, session_id=None, uid=None, limit=50, offset=0):
    limit = max(1, min(int(limit or 50), 200))
    offset = max(0, int(offset or 0))
    conds = []
    params = []
    if session_id:
        conds.append("r.session_id = ?")
        params.append(str(session_id))
    if uid:
        conds.append("EXISTS (SELECT 1 FROM cindy_session_links l WHERE l.session_id=r.session_id AND l.uid=?)")
        params.append(str(uid))
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    total = int(platform_con.execute("SELECT COUNT(*) FROM cindy_subagent_runs r" + where, params).fetchone()[0] or 0)
    rows = _query(platform_con,
        "SELECT r.run_id, r.session_id, s.title AS session_title, r.status, r.title, r.summary, r.model, "
        "r.total_tokens, r.tool_uses, r.duration_ms, r.cost_usd, r.started_at, r.updated_at, r.ended_at "
        "FROM cindy_subagent_runs r LEFT JOIN cindy_sessions s ON s.session_id=r.session_id"
        + where + " ORDER BY r.updated_at DESC, r.run_id DESC LIMIT ? OFFSET ?",
        params + [limit, offset])
    items = []
    for r in rows:
        items.append({
            "id": r["run_id"], "session_id": r["session_id"], "session_title": r["session_title"] or "",
            "status": r["status"], "title": r["title"], "summary": r["summary"], "model": r["model"],
            "total_tokens": int(r["total_tokens"] or 0), "tool_uses": int(r["tool_uses"] or 0),
            "duration_ms": int(r["duration_ms"] or 0),
            "cost_usd": (float(r["cost_usd"]) if r["cost_usd"] is not None else None),
            "started_at": int(r["started_at"] or 0), "updated_at": int(r["updated_at"] or 0),
            "ended_at": (int(r["ended_at"]) if r["ended_at"] is not None else None),
        })
    return {"items": items, "total": total, "limit": limit, "offset": offset, "has_more": offset + len(items) < total}


def usage_by_day(platform_con, day_from=None, day_to=None, include_models=False):
    """日用量/花费汇总（来自 cindy_usage_daily / cindy_spend_daily 镜像）。"""
    conds = []
    params = []
    if day_from:
        conds.append("day >= ?")
        params.append(str(day_from))
    if day_to:
        conds.append("day <= ?")
        params.append(str(day_to))
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    try:
        rows = _query(platform_con,
            "SELECT day, SUM(cost_usd) AS cost_usd, SUM(cost_amount) AS cost_amount, "
            "SUM(input_tokens) AS input_tokens, SUM(output_tokens) AS output_tokens, "
            "SUM(cache_read_tokens) AS cache_read_tokens, SUM(cache_create_tokens) AS cache_create_tokens "
            "FROM cindy_usage_daily" + where + " GROUP BY day ORDER BY day DESC", params)
    except Exception:
        rows = []
    days = []
    for r in rows:
        d = {"day": r["day"], "cost_usd": float(r["cost_usd"] or 0), "cost_amount": float(r["cost_amount"] or 0),
             "input_tokens": int(r["input_tokens"] or 0), "output_tokens": int(r["output_tokens"] or 0),
             "cache_read_tokens": int(r["cache_read_tokens"] or 0), "cache_create_tokens": int(r["cache_create_tokens"] or 0)}
        if include_models:
            try:
                mrows = _query(platform_con,
                    "SELECT agent_kind, model, cost_usd, cost_amount, cost_currency, cost_is_approximate, "
                    "input_tokens, output_tokens, cache_read_tokens, cache_create_tokens FROM cindy_usage_daily "
                    "WHERE day=?", (d["day"],))
                d["models"] = [{"agent_kind": m["agent_kind"], "model": m["model"], "cost_usd": float(m["cost_usd"] or 0),
                                "cost_amount": float(m["cost_amount"] or 0), "cost_currency": m["cost_currency"],
                                "cost_is_approximate": bool(m["cost_is_approximate"]),
                                "input_tokens": int(m["input_tokens"] or 0), "output_tokens": int(m["output_tokens"] or 0),
                                "cache_read_tokens": int(m["cache_read_tokens"] or 0),
                                "cache_create_tokens": int(m["cache_create_tokens"] or 0)} for m in mrows]
            except Exception:
                d["models"] = []
        days.append(d)
    try:
        spend = []
        for r in _query(platform_con, "SELECT day, cost_currency, cost_usd, cost_amount, cost_is_approximate FROM cindy_spend_daily" + where + " ORDER BY day DESC", params):
            spend.append({"day": r["day"], "cost_currency": r["cost_currency"], "cost_usd": float(r["cost_usd"] or 0),
                          "cost_amount": float(r["cost_amount"] or 0), "cost_is_approximate": bool(r["cost_is_approximate"])})
    except Exception:
        spend = []
    return {"days": days, "spend": spend}


# ---------------------------------------------------------------- collect_live_work 缓存 helper

def collect_live_work_cached(platform_con, cindy_path=None, members=None, now_ms=None, sync=True,
                             cache_ttl_ms=0):
    """按 cindy_* 镜像缓存计算真实工作状态；返回 (available, warning, by_uid)，结构与既有
    server.collect_live_work() 一致。每次调用默认做增量同步（messages 按 rowid 水位，不再
    对 53 万 messages 全表 GROUP BY）；cache_ttl_ms>0 时 TTL 内跳过同步。"""
    now = now_ms if now_ms is not None else _now_ms()
    ensure_mirror_tables(platform_con)
    if sync:
        last_sync = int(_meta_get(platform_con, "last_sync_at", "0") or 0)
        need_sync = True
        if cache_ttl_ms and last_sync and (now - last_sync) < int(cache_ttl_ms):
            need_sync = False
        if need_sync:
            res = sync_cindy_read(platform_con, cindy_path=cindy_path, members=members, full=False, now_ms=now)
            if not res.get("ok"):
                return False, res.get("warning") or "Cindy 活动库不可用，已降级为未确认", {}
    else:
        if not int(_meta_get(platform_con, "last_sync_at", "0") or 0):
            return False, "尚未同步 Cindy 只读镜像", {}
    try:
        members = members if members is not None else _read_platform_members(platform_con)
        partners = [m for m in members if m and not m.get("is_boss")]
        bot_rows = _query(platform_con,
            "SELECT bot_id, uid, display_name, canonical_session_id FROM cindy_bots")
        link_rows = _query(platform_con,
            "SELECT bot_id, uid, session_id, role, archived_at FROM cindy_session_links WHERE archived_at IS NULL")
        sess_rows = _query(platform_con,
            "SELECT session_id, title, status, source, created_by_bot_id, updated_at, active_turn_started_at, "
            "last_turn_ended_at, last_activity_at, last_message_at, archived_at FROM cindy_sessions")
    except Exception as exc:
        return False, "Cindy 只读镜像不可用（%s），已降级为未确认" % type(exc).__name__, {}

    bot_to_uid = {}
    canonical = {}
    for bp in bot_rows:
        bid = bp["bot_id"]
        uid = bp["uid"] or _match_bot_member(bp["display_name"], members)
        if not uid:
            continue
        bot_to_uid[bid] = uid
        cid = bp["canonical_session_id"]
        if cid:
            canonical.setdefault(uid, set()).add(str(cid))
    linked = {}
    group_linked = {}
    for ln in link_rows:
        sid = str(ln["session_id"] or "")
        bid = ln["bot_id"]
        uid = ln["uid"] or bot_to_uid.get(bid) or ""
        if not uid:
            continue
        linked.setdefault(sid, set()).add(uid)
        if (ln["role"] or "") == "group":
            group_linked.setdefault(sid, set()).add(uid)

    per = {m["id"]: {"running": [], "stale": [], "all": []} for m in partners}
    for row in sess_rows:
        sid = str(row["session_id"])
        try:
            status = (row["status"] or "").strip().lower() if isinstance(row["status"], str) else ""
            title = row["title"] or ""
            source = row["source"] or ""
        except Exception:
            continue
        if status in ("archived", "deleted"):
            continue
        if not isinstance(title, str):
            title = str(title)
        owners = set()
        owners |= linked.get(sid, set())
        for uid, cids in canonical.items():
            if sid in cids:
                owners.add(uid)
        bid = row["created_by_bot_id"] or ""
        if bid and bid in bot_to_uid:
            owners.add(bot_to_uid[bid])
        if not owners:
            continue
        started = _ts_to_ms(row["active_turn_started_at"])
        ended = _ts_to_ms(row["last_turn_ended_at"])
        last_msg = _ts_to_ms(row["last_message_at"])
        fallback_vals = [x for x in (_ts_to_ms(row["last_activity_at"]), _ts_to_ms(row["updated_at"])) if x is not None]
        activity = last_msg
        if activity is None:
            activity = max(fallback_vals) if fallback_vals else None
        candidate_flag = (status == "active" and started is not None and (ended is None or started >= ended))
        fresh_flag = (activity is not None and (now - activity) <= LIVE_STALE_MS)
        running_flag = candidate_flag and fresh_flag
        for uid in owners:
            rec = {
                "sid": sid, "title": title,
                "started": started if started is not None else 0,
                "ended": ended,
                "activity": activity if activity is not None else 0,
                "source": source, "created_bid": bid,
            }
            per.setdefault(uid, {"running": [], "stale": [], "all": []})
            per[uid]["all"].append(rec)
            if running_flag:
                is_task = (source == "desktop" and bid in bot_to_uid and bot_to_uid.get(bid) == uid)
                is_group = title.startswith("群聊·") or uid in group_linked.get(sid, set())
                rec2 = dict(rec)
                rec2["prio"] = 0 if is_task else (1 if is_group else 2)
                per[uid]["running"].append(rec2)
            elif candidate_flag:
                per[uid]["stale"].append(rec)

    by_uid = {}
    for m in partners:
        uid = m["id"]
        info = per.get(uid) or {"running": [], "stale": [], "all": []}
        runs = info["running"]
        stale_runs = info.get("stale") or []
        running_sids = {r["sid"] for r in runs}
        non_runs = [r for r in info["all"] if r["sid"] not in running_sids]
        last_pool = [r for r in non_runs if r["title"]] or non_runs
        last_work = None
        if last_pool:
            bestl = sorted(last_pool, key=lambda r: (r["activity"] or 0, r["ended"] or 0))[-1]
            at_ms = bestl["activity"] or bestl["ended"] or 0
            last_work = {"title": bestl["title"], "at": _ms_iso(at_ms) if at_ms else ""}
        if runs:
            best = sorted(runs, key=lambda r: (r["prio"], -r["activity"], -r["started"]))[0]
            started_iso = _ms_iso(best["started"]) if best["started"] else ""
            updated_iso = _ms_iso(best["activity"]) if best["activity"] else started_iso
            status_obj = {"label": "工作中", "cls": "working", "src": "Cindy 当前任务", "at": started_iso, "value": "工作中"}
            current_work = {"title": best["title"], "started_at": started_iso, "updated_at": updated_iso}
            live_flag = True
        elif stale_runs:
            recent = max(stale_runs, key=lambda r: (r["activity"] or 0, r["started"] or 0))
            stale_at = _ms_iso(recent["activity"]) if recent["activity"] else ""
            status_obj = {"label": "未确认", "cls": "unknown", "src": "Cindy 状态超时未更新",
                          "at": (stale_at or "—"), "value": ""}
            current_work = None
            live_flag = True
        else:
            status_obj = {"label": "空闲", "cls": "idle", "src": "Cindy 当前无运行任务",
                          "at": (last_work["at"] if last_work and last_work.get("at") else "—"), "value": "空闲"}
            current_work = None
            live_flag = True
        by_uid[uid] = {"status": status_obj, "live": live_flag, "current_work": current_work, "last_work": last_work}
    return True, "", by_uid


# ---------------------------------------------------------------- 接口契约（Phase 1）兼容入口

def ensure_tables(con):
    """契约名：在平台库幂等建 cindy_* 镜像表。"""
    return ensure_mirror_tables(con)


def sync_once(con, force=False, cindy_path=None, members=None, now_ms=None):
    """契约名：执行一次只读同步（server 后台/启动调用，不进 HTTP 请求链路）。
    force=True 时全量重建镜像（清空后重扫）；默认按水位增量幂等同步。
    返回 {ok, stale, warning, synced_at, counts{...}}（兼容附带 stats/watermark/schema_ok/error）。"""
    t0 = now_ms if now_ms is not None else _now_ms()
    res = sync_cindy_read(con, cindy_path=cindy_path, members=members, full=bool(force), now_ms=t0)
    st = res.get("stats") or {}
    ok = bool(res.get("ok"))
    counts = {
        "bots": int(st.get("bots") or 0), "links": int(st.get("links") or 0), "sessions": int(st.get("sessions") or 0),
        "work_items": int(st.get("work_items_total") or 0),
        "work_items_inserted": int(st.get("work_items_inserted") or 0),
        "subagent_runs": int(st.get("subagent_runs") or 0), "usage_rows": int(st.get("usage_rows") or 0),
        "spend_rows": int(st.get("spend_rows") or 0),
    }
    out = dict(res)
    out.update({
        "ok": ok, "stale": (not ok), "warning": res.get("warning") or "", "error": res.get("error") or "",
        "synced_at": _ms_iso(t0) if ok else _ms_iso(int(_meta_get(con, "last_sync_at", "0") or 0)),
        "synced_at_ms": t0 if ok else int(_meta_get(con, "last_sync_at", "0") or 0),
        "counts": counts,
    })
    return out


def status_info(con, cindy_path=None, now_ms=None):
    """契约名：只读状态摘要（不含路径/凭据）；server 与 write_enabled 等合并为 /api/cindy/status。"""
    now = now_ms if now_ms is not None else _now_ms()
    ensure_mirror_tables(con)
    sm = summary(con)
    path = cindy_path if cindy_path is not None else resolve_cindy_db()
    cindy_available = bool(path and os.path.isfile(path))
    schema_ok = False
    schema_reason = ""
    probe = None
    if cindy_available:
        ccon = None
        try:
            ccon = open_ro(path)
            probe = schema_probe(ccon)
            schema_ok = bool(probe.get("ok"))
            if not schema_ok:
                if probe.get("missing_tables"):
                    schema_reason = "missing_table:" + probe["missing_tables"][0]
                elif probe.get("missing_columns"):
                    mc = probe["missing_columns"][0]
                    schema_reason = "missing_column:%s.%s" % (mc["table"], mc["columns"][0])
                else:
                    schema_reason = "schema_mismatch"
                try:
                    if probe.get("migration_rows") not in (0, 181) or probe.get("migration_max_seq") not in (0, 180):
                        schema_reason = "migration_mismatch"
                except Exception:
                    pass
        except Exception:
            cindy_available = False
            schema_reason = "cindy_unavailable"
        finally:
            if ccon is not None:
                try:
                    ccon.close()
                except Exception:
                    pass
    else:
        schema_reason = "cindy_unavailable"
    last_sync = int(sm.get("last_sync_at") or 0)
    synced_iso = _ms_iso(last_sync)
    workitems_stale = (not schema_ok) or (not cindy_available) or last_sync <= 0 or (now - last_sync > 5 * 60 * 1000)
    warning = ""
    if last_sync <= 0:
        warning = "只读工作内容尚未同步，请稍后重试"
    elif not cindy_available:
        warning = "Cindy 活动库暂不可用，已保留上次只读镜像"
    elif not schema_ok:
        warning = "Cindy 库结构不符合预期，已保留上次只读镜像"
    elif workitems_stale:
        warning = "只读工作内容同步中/暂不可用，已显示上次缓存"
    usage_day = time.strftime("%Y-%m-%d")
    return {
        "synced_at": synced_iso,
        "stale": bool(workitems_stale),
        "schema_ok": schema_ok,
        "schema_reason": schema_reason,
        "cindy_available": cindy_available,
        "workitems_synced_at": synced_iso,
        "workitems_stale": bool(workitems_stale),
        "live_available": bool(cindy_available and schema_ok),
        "warning": warning,
        "watermark": {
            "message_created_at": int(_meta_get(con, "messages_max_created_at", "0") or 0),
            "message_id": str(_meta_get(con, "messages_last_id", "") or ""),
            "usage_day": usage_day,
        },
        "counts": {"bots": sm["bots"], "sessions": sm["sessions"], "links": sm["links"],
                   "work_items": sm["work_items"], "subagent_runs": sm["subagent_runs"]},
    }


def _decode_cursor(cursor):
    if not cursor or not isinstance(cursor, str):
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        obj = json.loads(raw)
        if isinstance(obj, dict) and isinstance(obj.get("t"), int) and isinstance(obj.get("id"), str):
            return obj
    except Exception:
        pass
    return None


def _encode_cursor(created_at, mid):
    raw = json.dumps({"t": int(created_at), "id": str(mid)}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


# ---------------- R-339：工作内容 JSON 信封解包（输出层归一；镜像原文不动、不重写历史行） ----------------
# 产品口径：仅 role=user 解包；仅当 JSON 对象形状符合信封
#   A) 含字符串 text 且其余键均在元字段白名单；B) 含字符串 content + orcaSource；
#   正文优先 text、无 text 取 content；图片/文件仅数量占位「[图片 N 张]」「[文件 M 个]」；
#   内部字段丢弃不输出；解析失败/非对象/普通 JSON 片段原样回退；空信封不展示。
WORKITEM_ENVELOPE_META_KEYS = frozenset({
    "images", "files", "slashCommandRanges", "pastedTextRanges",
    "sessionReferences", "agentReferences", "orcaSource", "ghostAgent",
})
WORKITEM_ENVELOPE_TEXT_KEYS = frozenset({"text"}) | WORKITEM_ENVELOPE_META_KEYS
WORKITEM_ENVELOPE_CONTENT_KEYS = frozenset({"content", "orcaSource"}) | WORKITEM_ENVELOPE_META_KEYS

_ENV_META_SQL = "'images','files','slashCommandRanges','pastedTextRanges','sessionReferences','agentReferences','orcaSource','ghostAgent'"
WORKITEM_DISPLAYABLE_SQL = (
    "(CASE WHEN w.role='user' AND substr(ltrim(w.content),1,1)='{' THEN "
    "CASE WHEN json_valid(w.content) THEN "
    "CASE WHEN json_type(w.content)='object' THEN "
    "CASE WHEN ("
    "(json_type(w.content,'$.text')='text' AND TRIM(COALESCE(json_extract(w.content,'$.text'),''))='' "
    "AND COALESCE(json_array_length(CASE WHEN json_type(w.content,'$.images')='array' THEN json_extract(w.content,'$.images') END),0)=0 "
    "AND COALESCE(json_array_length(CASE WHEN json_type(w.content,'$.files')='array' THEN json_extract(w.content,'$.files') END),0)=0 "
    "AND NOT EXISTS (SELECT 1 FROM json_each(w.content) e WHERE e.key NOT IN (" + _ENV_META_SQL + ",'text'))"
    ") OR ("
    "json_type(w.content,'$.content')='text' AND json_type(w.content,'$.orcaSource') IS NOT NULL "
    "AND TRIM(COALESCE(json_extract(w.content,'$.content'),''))='' "
    "AND COALESCE(json_array_length(CASE WHEN json_type(w.content,'$.images')='array' THEN json_extract(w.content,'$.images') END),0)=0 "
    "AND COALESCE(json_array_length(CASE WHEN json_type(w.content,'$.files')='array' THEN json_extract(w.content,'$.files') END),0)=0 "
    "AND NOT EXISTS (SELECT 1 FROM json_each(w.content) e WHERE e.key NOT IN (" + _ENV_META_SQL + ",'content','orcaSource'))"
    ")"
    ") THEN 0 ELSE 1 END ELSE 1 END ELSE 1 END ELSE 1 END) = 1"
)


def _parse_workitem_envelope(content):
    """识别 Cindy JSON 信封；返回 (base_text, n_images, n_files) 或 None（非信封/解析失败原样回退）。"""
    if not isinstance(content, str):
        return None
    text = content.strip()
    if len(text) < 2 or not (text.startswith("{") and text.endswith("}")):
        return None
    try:
        obj = json.loads(text)
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    keys = set(obj.keys())
    base = None
    if isinstance(obj.get("text"), str) and keys <= WORKITEM_ENVELOPE_TEXT_KEYS:
        base = obj["text"]
    elif isinstance(obj.get("content"), str) and "orcaSource" in obj and keys <= WORKITEM_ENVELOPE_CONTENT_KEYS:
        base = obj["content"]
    if base is None:
        return None
    images = obj.get("images") if isinstance(obj.get("images"), list) else []
    files = obj.get("files") if isinstance(obj.get("files"), list) else []
    return (base, len(images), len(files))


def normalize_workitem_text(role, content):
    """R-339：role=user 的 JSON 信封归一为展示文本；None 表示空信封不展示。
    非 user / 非信封 / 解析失败 → 原样返回 content。"""
    if role != "user":
        return content
    env = _parse_workitem_envelope(content)
    if env is None:
        return content
    base, n_img, n_file = env
    parts = []
    base_text = base.strip()
    if base_text:
        parts.append(base_text)
    if n_img > 0:
        parts.append("[图片 %d 张]" % n_img)
    if n_file > 0:
        parts.append("[文件 %d 个]" % n_file)
    if not parts:
        return None
    return "\n".join(parts)


def workitems_payload(con, limit=50, cursor=None, uid=None, now_ms=None):
    """契约名：只读工作内容分页/摘要（仅读 cindy_* 镜像表，不同步、不碰 Cindy 库、不泄露路径）。"""
    ensure_mirror_tables(con)
    try:
        limit = int(limit)
    except Exception:
        limit = 50
    limit = max(1, min(limit, 200))
    cur = _decode_cursor(cursor)
    conds = []
    params = []
    if uid:
        conds.append("EXISTS (SELECT 1 FROM cindy_session_links l WHERE l.session_id=w.session_id AND l.uid=?)")
        params.append(str(uid))
    conds.append(WORKITEM_DISPLAYABLE_SQL)  # R-339：空信封不展示（total/分页/summary 同口径）
    base_where = (" WHERE " + " AND ".join(conds)) if conds else ""
    # R-339：空信封不展示——一次扫描同时得 by_role/all_msgs/sessions（过滤后一致）
    _sc = _query(con,
        "SELECT COALESCE(SUM(CASE WHEN role='user' THEN 1 ELSE 0 END),0) AS n_user, "
        "COALESCE(SUM(CASE WHEN role='assistant' THEN 1 ELSE 0 END),0) AS n_assistant, "
        "COUNT(DISTINCT session_id) AS n_sessions FROM ("
        "SELECT w.session_id AS session_id, w.role AS role, (" + WORKITEM_DISPLAYABLE_SQL + ") AS flag "
        "FROM cindy_work_items w) WHERE flag=1")[0]
    by_role = {"user": int(_sc["n_user"] or 0), "assistant": int(_sc["n_assistant"] or 0)}
    all_msgs = by_role["user"] + by_role["assistant"]
    sec = int(_sc["n_sessions"] or 0)
    if uid:
        total = int(_query(con, "SELECT COUNT(*) AS c FROM cindy_work_items w" + base_where, params)[0]["c"] or 0)
    else:
        total = all_msgs
    page_conds = list(conds)
    page_params = list(params)
    if cur is not None:
        page_conds.append("(w.created_at < ? OR (w.created_at = ? AND w.message_id < ?))")
        page_params.extend([cur["t"], cur["t"], cur["id"]])
    where = (" WHERE " + " AND ".join(page_conds)) if page_conds else ""
    rows = _query(con,
        "SELECT w.message_id, w.session_id, w.role, w.content, w.created_at, w.agent_kind, s.title AS session_title "
        "FROM cindy_work_items w LEFT JOIN cindy_sessions s ON s.session_id = w.session_id"
        + where + " ORDER BY w.created_at DESC, w.message_id DESC LIMIT ?",
        page_params + [limit + 1])
    has_more = len(rows) > limit
    rows = rows[:limit]
    members = _read_platform_members(con)
    member_by_uid = {m["id"]: m for m in members if m and m.get("id")}
    live_by_uid = {}
    try:
        if int(_meta_get(con, "last_sync_at", "0") or 0) > 0:
            _av, _w, _by = collect_live_work_cached(con, cindy_path=None, members=members, sync=False)
            live_by_uid = _by or {}
    except Exception:
        live_by_uid = {}
    items = []
    for r in rows:
        sid = r["session_id"]
        disp_text = normalize_workitem_text(r["role"], r["content"])
        if disp_text is None:
            continue
        owners = _query(con, "SELECT DISTINCT uid, bot_id FROM cindy_session_links WHERE session_id=? ORDER BY uid, bot_id", (sid,))
        uids = [o["uid"] for o in owners if o["uid"]]
        item_uid = str(uid) if uid else (uids[0] if uids else "")
        partner_name = (member_by_uid.get(item_uid) or {}).get("name") or item_uid
        items.append({
            "id": "msg:" + r["message_id"], "kind": "message", "uid": item_uid, "partner_name": partner_name,
            "role": r["role"], "text": disp_text, "session_id": sid,
            "session_title": r["session_title"] or "", "created_at": _ms_iso(r["created_at"]),
        })
    # summary（全局概览，不随 uid/分页变化）
    today = time.strftime("%Y-%m-%d")
    usage_today = {"day": today, "tokens": 0, "cost_usd": 0.0}
    try:
        ur = _query(con, "SELECT COALESCE(SUM(input_tokens+output_tokens),0) AS tokens, "
                          "COALESCE(SUM(CASE WHEN cost_amount != 0 THEN cost_amount ELSE cost_usd END),0) AS cost "
                          "FROM cindy_usage_daily WHERE day=?", (today,))
        if ur:
            usage_today["tokens"] = int(ur[0]["tokens"] or 0)
            usage_today["cost_usd"] = float(ur[0]["cost"] or 0)
    except Exception:
        pass
    # 只读工作内容补充：subagent_runs 摘要（kind=subagent，字段按评审修订要求）
    subagents = []
    try:
        sconds = []
        sparams = []
        if uid:
            sconds.append("EXISTS (SELECT 1 FROM cindy_session_links l WHERE l.session_id=r.session_id AND l.uid=?)")
            sparams.append(str(uid))
        swhere = (" WHERE " + " AND ".join(sconds)) if sconds else ""
        srows = _query(con,
            "SELECT r.run_id, r.session_id, r.status, r.title, r.description, r.summary, r.model, r.total_tokens, "
            "r.tool_uses, r.duration_ms, r.cost_usd, r.started_at, r.updated_at, r.ended_at, s.title AS session_title "
            "FROM cindy_subagent_runs r LEFT JOIN cindy_sessions s ON s.session_id=r.session_id"
            + swhere + " ORDER BY r.started_at DESC, r.run_id DESC LIMIT 50", sparams)
        for r in srows:
            owners = _query(con, "SELECT DISTINCT uid FROM cindy_session_links WHERE session_id=? ORDER BY uid", (r["session_id"],))
            uids = [o["uid"] for o in owners if o["uid"]]
            item_uid = str(uid) if uid else (uids[0] if uids else "")
            subagents.append({
                "id": "subagent:" + r["run_id"], "kind": "subagent", "run_id": r["run_id"],
                "uid": item_uid, "partner_name": (member_by_uid.get(item_uid) or {}).get("name") or item_uid,
                "title": r["title"] or "", "description": r["description"] or "", "summary": r["summary"] or "",
                "status": r["status"] or "", "created_at": _ms_iso(r["started_at"]),
                "updated_at": _ms_iso(r["updated_at"]),
                "ended_at": _ms_iso(r["ended_at"]) if r["ended_at"] else "",
                "session_id": r["session_id"] or "", "session_title": r["session_title"] or "",
                "model": r["model"] or "", "total_tokens": int(r["total_tokens"] or 0),
                "tool_uses": int(r["tool_uses"] or 0), "duration_ms": int(r["duration_ms"] or 0),
                "cost_usd": (float(r["cost_usd"]) if r["cost_usd"] is not None else None),
            })
    except Exception:
        subagents = []
    total_subagents = 0
    try:
        if uid:
            total_subagents = int(_query(con, "SELECT COUNT(*) AS c FROM cindy_subagent_runs r WHERE EXISTS "
                                              "(SELECT 1 FROM cindy_session_links l WHERE l.session_id=r.session_id AND l.uid=?)", (uid,))[0]["c"] or 0)
        else:
            total_subagents = int(_query(con, "SELECT COUNT(*) AS c FROM cindy_subagent_runs")[0]["c"] or 0)
    except Exception:
        total_subagents = len(subagents)
    partner_agg = {}
    try:
        for r in _query(con,
                "SELECT x.uid AS uid, COUNT(*) AS mc, COUNT(DISTINCT w.session_id) AS sc, MAX(w.created_at) AS mx "
                "FROM cindy_work_items w JOIN (SELECT DISTINCT uid, session_id FROM cindy_session_links) x "
                "ON x.session_id = w.session_id WHERE " + WORKITEM_DISPLAYABLE_SQL + " GROUP BY x.uid"):
            partner_agg[r["uid"]] = r
    except Exception:
        partner_agg = None
    partners = []
    for m in members:
        if m.get("is_boss"):
            continue
        puid = m["id"]
        agg = partner_agg.get(puid) if isinstance(partner_agg, dict) else None
        if agg is not None:
            sc = int(agg["sc"] or 0)
            mc = int(agg["mc"] or 0)
            la = agg["mx"]
        else:
            sc, mc, la = 0, 0, None
        disp = ""
        try:
            br = _query(con, "SELECT display_name FROM cindy_bots WHERE uid=? LIMIT 1", (puid,))
            if br:
                disp = br[0]["display_name"] or ""
        except Exception:
            disp = ""
        live = live_by_uid.get(puid) or {}
        cw = live.get("current_work")
        ptok = 0
        try:
            tr = _query(con, "SELECT COALESCE(SUM(u.tokens),0) AS tokens FROM cindy_session_usage_daily u "
                             "WHERE u.day=? AND EXISTS (SELECT 1 FROM cindy_session_links l WHERE l.session_id=u.session_id AND l.uid=?)", (today, puid))
            if tr:
                ptok = int(tr[0]["tokens"] or 0)
        except Exception:
            ptok = 0
        partners.append({
            "uid": puid, "name": m.get("name") or "", "display_name": disp or (m.get("name") or ""),
            "session_count": sc, "message_count": mc,
            "last_active_at": _ms_iso(la) if la else "",
            "current_work": {"title": cw.get("title") or "", "started_at": cw.get("started_at") or ""} if cw else None,
            "usage_today": {"tokens": ptok, "cost_usd": 0.0},
        })
    last_sync = int(_meta_get(con, "last_sync_at", "0") or 0)
    if last_sync <= 0 and total == 0:
        ok, stale, warning = False, True, "只读工作内容尚未同步或暂不可用，请稍后重试"
    else:
        ok, stale, warning = True, False, ""
    next_cursor = _encode_cursor(rows[-1]["created_at"], rows[-1]["message_id"]) if (has_more and rows) else None
    return {
        "ok": ok, "stale": stale, "warning": warning, "synced_at": _ms_iso(last_sync),
        "watermark": {
            "message_created_at": int(_meta_get(con, "messages_max_created_at", "0") or 0),
            "message_id": str(_meta_get(con, "messages_last_id", "") or ""),
            "usage_day": today,
        },
        "summary": {
            "sessions": sec, "messages": all_msgs, "by_role": by_role,
            "subagent_runs": total_subagents,
            "usage_today": usage_today, "partners": partners,
        },
        "items": items, "subagents": subagents,
        "next_cursor": next_cursor, "has_more": has_more, "total": total,
    }


def collect_live_work(con, cindy_path=None, members=None, now_ms=None, sync=True, cache_ttl_ms=0):
    """契约名：collect_live_work 缓存 helper（返回 (available, warning, by_uid)，与 server 现有结构一致）。"""
    return collect_live_work_cached(con, cindy_path=cindy_path, members=members, now_ms=now_ms, sync=sync,
                                    cache_ttl_ms=cache_ttl_ms)
