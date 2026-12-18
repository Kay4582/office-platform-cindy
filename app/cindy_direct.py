# -*- coding: utf-8 -*-
"""R-336 Phase 1 · Cindy 直连适配层

纯适配层，不依赖 server.py / HTTP：
- 连接：resolve_db_path / open_ro / open_rw（OFFICE_CINDY_DB > office.config.json cindy_activity_db > 自动发现）
- 探针：schema_probe（表/列白名单 + migration_history 181/max 180/末条 hash + app.asar 指纹，fail-closed）
- 开关：write_enabled（cindy_write_enabled 默认关；env OFFICE_CINDY_WRITE_ENABLED 优先）
- 只读：read_roster_rows（bot_profiles 直读，不写）
- 写（仅 display_name）：validate_display_name / normalize_bot_name / build_default_identity /
  rename_display_name（单一 now_ms、BEGIN IMMEDIATE、版本行、活跃六类 links、canonical sessions、
  默认人设精确公式 fail-closed + SOUL.md 原子写、nameBotProject 别名规则、写前整库 online backup +
  行/文件 pre-image、写后回读四处不变量 + foreign_key_check、锁忙重试 1 次→503；
  integrity_check 仅备份/恢复/验收/异常诊断启用（run_integrity=True），不在每次写路径强制）
- 回滚：list_backups / restore_from_backup（隔离演练用；平台不自动强杀 Cindy）

本模块只按 OFFICE_CINDY_DB/配置解析 Cindy 路径，不接受请求参数指定路径。
"""
import base64
import copy
import glob
import hashlib
import json
import os
import pathlib
import random
import re
import secrets
import shutil
import sqlite3
import time
import unicodedata
import uuid
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))


def _env_first(*names):
    for name in names:
        val = (os.environ.get(name) or "").strip()
        if val:
            return val
    return ""


CONFIG_PATH = os.path.abspath(_env_first("OFFICE_CONFIG") or os.path.join(BASE, "office.config.json"))
BACKUP_DIR = os.path.abspath(_env_first("OFFICE_CINDY_BACKUP_DIR") or os.path.join(BASE, "backups", "cindy"))
BACKUP_KEEP = 7
CINDY_WRITE_SWITCH_KEY = "cindy_write_enabled"

# 2026-12-17 基线（Cindy 0.1.189 / sourceCommit 0296c2c1...；10:28 客户端自动更新，schema 未变）：
EXPECTED_TABLE_COLUMNS = {
    "bot_profiles": ["id", "display_name", "description", "avatar", "avatar_color", "status", "hidden_at", "pinned_at",
                     "attention_reason", "attention_at", "current_version", "canonical_session_id", "created_at", "updated_at"],
    "bot_profile_versions": ["id", "bot_id", "version", "identity_source", "capabilities_json", "created_at"],
    "bot_session_links": ["id", "bot_id", "session_id", "profile_version", "role", "route_key", "created_at", "archived_at"],
    "sessions": ["id", "title", "working_dir", "model", "effort", "permission_mode", "status", "sdk_session_id",
                 "total_token_usage", "total_cost_usd", "context_tokens", "context_window", "fast_mode", "cleared_at",
                 "pinned_at", "created_at", "updated_at", "agent_kind", "user_send_at", "parent_session_id",
                 "forked_at_message_id", "worktree_path", "source", "feishu_open_id", "feishu_bot_app_id",
                 "used_project_context", "extra_dirs", "orca_role", "workspace_kind", "remote_host_id",
                 "codex_history_has_product_prompt", "im_bot_context_id", "im_user_id", "summary", "provider_id",
                 "plan_mode_enabled", "active_turn_started_at", "active_turn_pid", "last_turn_ended_at",
                 "total_cost_amount", "total_cost_currency", "total_cost_is_approximate", "codex_plan_json",
                 "list_preview", "list_preview_role", "list_message_count", "writable_dirs", "context_window_runtime",
                 "im_default_route", "agent_device_id", "orca_remote_lead", "hidden_at", "scheduled_model_baseline",
                 "last_activity_at", "notifications_muted", "project_dir", "snoozed_until", "snoozed_at",
                 "side_chat_promoted", "side_chat_close_pending", "total_cost_usd_is_approximate", "created_by_session",
                 "archived_at", "pending_model_choice", "title_source", "im_channel", "inbox_handled_at"],
    "media_refs": ["id", "hash", "ref_kind", "ref_id", "origin_session_id", "origin_kind", "origin_id", "created_at", "label"],
    "project_aliases": ["project_key", "alias", "updated_at"],
    "bot_runtime_snapshots": ["id", "bot_id", "session_id", "profile_version", "agent_kind", "working_dir",
                              "memory_scope_key", "configured_json", "resolved_json", "status", "prepared_at", "applied_at",
                              "failed_at", "failure_json"],
    "migration_history": ["seq", "file_name", "content_hash", "applied_at"],
}
EXPECTED_MIGRATION_ROWS = 181
EXPECTED_MIGRATION_MAX_SEQ = 180
EXPECTED_LAST_MIGRATION_FILE = "0180_partial_messages_rewind_at_index.sql"
EXPECTED_LAST_MIGRATION_HASH = "17db4fd369edb9244b9f91d9aeed145c3d04ad8ba6e95d06247f07a63527d11a"
EXPECTED_APP_VERSION = "0.1.189"
EXPECTED_SOURCE_COMMIT = "0296c2c1e7dfc73b03eb4abef233f0975e7cbd95"
EXPECTED_APP_ASAR_SIZE = 239255436
EXPECTED_APP_ASAR_SHA16 = "d33a0fe35b341158"
DEFAULT_APP_ASAR = r"C:\Program Files\Cindy\resources\app.asar"

DEFAULT_IDENTITY_TEMPLATE = (
    "You are %s, an intelligent AI assistant running as a Cindy Bot. You are helpful, knowledgeable, and direct. "
    "Communicate clearly, admit uncertainty when appropriate, and prioritize being genuinely useful over being verbose."
)
WRITE_NOTICE = ("已保存到 Cindy。伙伴列表中该伙伴已按最近更新排到最前；群聊标题与历史消息里的旧称呼保持原样。"
                "Cindy 中已打开的窗口可能需要切回/刷新或重启后才显示新内容；运行中的会话可能需要新开会话或重启 Cindy 后生效。")
ACTIVE_LINK_ROLES = ("canonical", "group", "channel", "thread", "routine", "collab")

_APP_HASH_CACHE = {}


class _TxAbort(Exception):
    def __init__(self, result):
        super(_TxAbort, self).__init__(result.get("code", "abort"))
        self.result = result


def _fail(http, code, error, hint="", **extra):
    out = {"ok": False, "http": int(http), "code": code, "error": error, "hint": hint}
    out.update(extra)
    return out


# ---------------- 连接与路径 ----------------

def _read_raw_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8-sig") as fh:
            raw = json.load(fh)
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def resolve_db_path():
    """路径优先级（与 server.py 一致）：OFFICE_CINDY_DB > config cindy_activity_db > 自动发现 %APPDATA%/Cindy/cindy-*.db。"""
    env = (os.environ.get("OFFICE_CINDY_DB") or "").strip()
    if env:
        return os.path.abspath(env), "env"
    cdb = _read_raw_config().get("cindy_activity_db")
    if isinstance(cdb, str) and cdb.strip():
        return os.path.abspath(cdb.strip()), "config"
    appdata = (os.environ.get("APPDATA") or "").strip()
    if not appdata:
        return "", ""
    cdir = os.path.join(appdata, "Cindy")
    if not os.path.isdir(cdir):
        return "", ""
    best, best_mtime = "", -1.0
    try:
        names = os.listdir(cdir)
    except OSError:
        return "", ""
    for fn in names:
        if not fn.startswith("cindy-") or not fn.endswith(".db") or fn == "cindy-local-v1.db":
            continue
        fp = os.path.join(cdir, fn)
        if not os.path.isfile(fp):
            continue
        con = None
        try:
            con = open_ro(fp)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "sessions" in tables and "bot_profiles" in tables:
                mt = os.path.getmtime(fp)
                if mt > best_mtime:
                    best_mtime, best = mt, fp
        except Exception:
            pass
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass
    return best, "auto"


def _busy_timeout_ms():
    try:
        v = int(_env_first("OFFICE_CINDY_BUSY_TIMEOUT_MS") or "5000")
        return max(50, v)
    except ValueError:
        return 5000


def open_ro(path=None):
    """只读打开：mode=ro URI；失败回退 query_only=1；busy_timeout。"""
    if path is None:
        path, _src = resolve_db_path()
    if not path or not os.path.isfile(path):
        raise FileNotFoundError("cindy db unavailable")
    try:
        uri = pathlib.Path(path).resolve().as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=max(1.0, _busy_timeout_ms() / 1000.0))
        con.execute("PRAGMA busy_timeout=%d" % _busy_timeout_ms())
        con.row_factory = sqlite3.Row
        return con
    except Exception:
        con = sqlite3.connect(path, timeout=max(1.0, _busy_timeout_ms() / 1000.0))
        try:
            con.execute("PRAGMA query_only=1")
            con.execute("PRAGMA busy_timeout=%d" % _busy_timeout_ms())
            con.row_factory = sqlite3.Row
        except Exception:
            try:
                con.close()
            except Exception:
                pass
            raise
        return con


def open_rw(path=None, timeout_ms=None):
    """可写打开（仅写事务内使用）：busy_timeout + foreign_keys=ON；isolation_level=None 以便显式 BEGIN IMMEDIATE。"""
    if path is None:
        path, _src = resolve_db_path()
    if not path or not os.path.isfile(path):
        raise FileNotFoundError("cindy db unavailable")
    tm = timeout_ms if timeout_ms is not None else _busy_timeout_ms()
    con = sqlite3.connect(path, timeout=max(1.0, tm / 1000.0), isolation_level=None)
    con.execute("PRAGMA busy_timeout=%d" % int(tm))
    con.execute("PRAGMA foreign_keys=ON")
    con.row_factory = sqlite3.Row
    return con


# ---------------- 开关 ----------------

def write_enabled():
    """cindy_write_enabled 默认 false。env OFFICE_CINDY_WRITE_ENABLED 存在时优先（truthy→True，其余→False）；
    否则读 office.config.json 顶层 cindy_write_enabled（仅 bool true 视为开启）。返回 (bool, source)。"""
    env = os.environ.get("OFFICE_CINDY_WRITE_ENABLED")
    if env is not None and str(env).strip() != "":
        return str(env).strip().lower() in ("1", "true", "yes", "on"), "env"
    raw = _read_raw_config()
    return (raw.get(CINDY_WRITE_SWITCH_KEY) is True), "config"


# ---------------- schema 探针 ----------------

def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _app_probe():
    """app.asar 指纹（存在则校验；不存在视为未校验不阻断隔离 fixture）。返回 (ok, reason)。"""
    path = _env_first("OFFICE_CINDY_APP_ASAR") or DEFAULT_APP_ASAR
    if not os.path.isfile(path):
        return True, ""
    try:
        st = os.stat(path)
        key = (path, st.st_size, st.st_mtime_ns)
        if key not in _APP_HASH_CACHE:
            _APP_HASH_CACHE[key] = _sha256_file(path)[:16]
        digest16 = _APP_HASH_CACHE[key]
        if st.st_size != EXPECTED_APP_ASAR_SIZE or digest16 != EXPECTED_APP_ASAR_SHA16:
            return False, "app_mismatch"
        return True, ""
    except Exception:
        return False, "app_mismatch"


def schema_probe(db_path=None):
    """Schema/版本探针（fail-closed）。返回 dict：{ok, code, reason, migration:{...}, app_checked}。"""
    if db_path is None:
        db_path, _src = resolve_db_path()
    out = {"ok": False, "code": "cindy_schema_mismatch", "reason": "", "migration": {}, "app_checked": False}
    if not db_path or not os.path.isfile(db_path):
        out["code"] = "cindy_unavailable"
        out["reason"] = "db_unavailable"
        return out
    con = None
    try:
        con = open_ro(db_path)
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        for t in EXPECTED_TABLE_COLUMNS:
            if t not in tables:
                out["reason"] = "missing_table:%s" % t
                return out
        for t, exp_cols in EXPECTED_TABLE_COLUMNS.items():
            actual = [r[1] for r in con.execute("PRAGMA table_info(%s)" % t).fetchall()]
            exp_set, act_set = set(exp_cols), set(actual)
            if exp_set != act_set:
                missing = sorted(exp_set - act_set)
                extra = sorted(act_set - exp_set)
                if missing:
                    out["reason"] = "missing_column:%s.%s" % (t, missing[0])
                else:
                    out["reason"] = "unexpected_column:%s.%s" % (t, extra[0])
                return out
        cnt = con.execute("SELECT COUNT(*) FROM migration_history").fetchone()[0]
        mx = con.execute("SELECT MAX(seq) FROM migration_history").fetchone()[0]
        last = con.execute("SELECT seq,file_name,content_hash FROM migration_history ORDER BY seq DESC LIMIT 1").fetchone()
        out["migration"] = {"rows": cnt, "max_seq": mx,
                            "last_file": last["file_name"] if last else "",
                            "last_hash": last["content_hash"] if last else ""}
        if (cnt != EXPECTED_MIGRATION_ROWS or mx != EXPECTED_MIGRATION_MAX_SEQ or not last
                or last["file_name"] != EXPECTED_LAST_MIGRATION_FILE or last["content_hash"] != EXPECTED_LAST_MIGRATION_HASH):
            out["reason"] = "migration_mismatch"
            return out
        app_ok, app_reason = _app_probe()
        out["app_checked"] = bool(app_ok and app_reason == "") or app_reason == "app_mismatch"
        if not app_ok:
            out["reason"] = app_reason
            return out
        out["ok"] = True
        out["code"] = ""
        return out
    except Exception as exc:
        out["code"] = "cindy_unavailable"
        out["reason"] = "db_error:%s" % type(exc).__name__
        return out
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


# ---------------- 名称 / 人设 助手 ----------------

_ROLE_MAX_LEN = 40
_ROLE_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9 +\-/]+$")
_ALIAS_RE = re.compile(r"^[A-Za-z]{1,16}$")
_DISPLAY_NAME_RE = re.compile(r"^([^（）()·\s]+)（([^（）()]+)）$")


def _has_control_chars(text):
    if not isinstance(text, str):
        return True
    for ch in text:
        if ord(ch) < 32 or ord(ch) == 127 or ch in ("\u2028", "\u2029"):
            return True
    return False


def normalize_bot_name(name):
    """官方 normalizeBotName：NFKC → trim → toLowerCase。"""
    if not isinstance(name, str):
        return ""
    return unicodedata.normalize("NFKC", name).strip().lower()


def _valid_role(role):
    if not isinstance(role, str):
        return False
    val = role.strip()
    if not val or len(val) > _ROLE_MAX_LEN or _has_control_chars(val):
        return False
    return bool(_ROLE_RE.fullmatch(val))


def parse_display_name(dn):
    """解析 `<中文名>（<职位>·<英文花名>）`（全角括号 / U+00B7）。成功返回 (name, role, alias)，失败 None。"""
    if not isinstance(dn, str):
        return None
    s = dn.strip()
    if not s or _has_control_chars(s):
        return None
    m = _DISPLAY_NAME_RE.fullmatch(s)
    if not m:
        return None
    inner = m.group(2)
    if inner.count("·") != 1:
        return None
    role_raw, alias_raw = inner.split("·", 1)
    role, alias = role_raw.strip(), alias_raw.strip()
    if not _valid_role(role) or not _ALIAS_RE.fullmatch(alias):
        return None
    return m.group(1), role, alias


def validate_display_name(raw):
    """display_name 校验。返回 (clean, None) 或 (None, {code,message})。"""
    if not isinstance(raw, str):
        return None, {"code": "display_name_empty", "message": "显示名需为文本且不能为空"}
    if _has_control_chars(raw):
        return None, {"code": "display_name_invalid_format", "message": "显示名不能包含换行或控制字符"}
    clean = raw.strip()
    if not clean:
        return None, {"code": "display_name_empty", "message": "显示名不能为空"}
    if len(clean) > 200:
        return None, {"code": "display_name_too_long", "message": "显示名最多 200 个字（当前 %d 字）" % len(clean)}
    if parse_display_name(clean) is None:
        return None, {"code": "display_name_invalid_format",
                      "message": "显示名需为「中文名（职位·英文花名）」格式（全角括号，中间一个 ·，职位≤40 字，花名 1–16 位字母）"}
    return clean, None


def compose_display_name(name, role, alias):
    """R-354：按约定拼 `<姓名>（<职位>·<英文花名>）`；空/非字符串分量按空串处理，结果仍应交 validate_display_name 校验。"""
    n = name.strip() if isinstance(name, str) else ""
    r = role.strip() if isinstance(role, str) else ""
    a = alias.strip() if isinstance(alias, str) else ""
    return "%s（%s·%s）" % (n, r, a)


def resolve_roster_winner(cindy_updated_at_ms, local_updated_at_ms):
    """F3 冲突判定辅助（更晚者为准）：Cindy bot_profiles.updated_at(ms) vs 本地 members[].updatedAt(ms)。
    本地有编辑（local>0）且 local > Cindy → "local"；否则（Cindy 更晚、本地未改/缺省、或相等）→ "cindy"。"""
    try:
        c = int(cindy_updated_at_ms or 0)
    except (TypeError, ValueError):
        c = 0
    try:
        l = int(local_updated_at_ms or 0)
    except (TypeError, ValueError):
        l = 0
    if l > 0 and l > c:
        return "local"
    return "cindy"


def build_default_identity(display_name, description=""):
    """官方 buildDefaultBotIdentity 精确公式：description.trim() 非空取之，否则英文模板。"""
    desc = (description or "").strip() if isinstance(description, str) else ""
    if desc:
        return desc
    name = (display_name or "").strip() if isinstance(display_name, str) else ""
    return DEFAULT_IDENTITY_TEMPLATE % (name or "Cindy Bot")


def find_bot_folder(bot_id, db_path):
    """定位 bots/<bot_id> 工作区目录：OFFICE_CINDY_BOTS_DIR > <db_dir>/bots > <db_dir>/owners/*/bots。"""
    candidates = []
    env_dir = _env_first("OFFICE_CINDY_BOTS_DIR")
    if env_dir:
        candidates.append(os.path.join(env_dir, bot_id))
    db_dir = os.path.dirname(os.path.abspath(db_path))
    candidates.append(os.path.join(db_dir, "bots", bot_id))
    for p in sorted(glob.glob(os.path.join(db_dir, "owners", "*", "bots", bot_id))):
        candidates.append(p)
    for c in candidates:
        if os.path.isdir(c):
            return c
    return candidates[0] if candidates else ""


# ---------------- 只读名册 ----------------

def read_roster_rows(db_path=None):
    """直读 bot_profiles（mode=ro 短查询；不写）。返回 {ok, code, error, items:[...], db_source}。"""
    path, source = db_path, ""
    if path is None:
        path, source = resolve_db_path()
    if not path or not os.path.isfile(path):
        return {"ok": False, "code": "cindy_unavailable", "error": "Cindy 活动库暂不可用", "items": [], "source": ""}
    con = None
    try:
        con = open_ro(path)
        rows = con.execute(
            "SELECT id, display_name, description, avatar, avatar_color, status, current_version, "
            "canonical_session_id, created_at, updated_at FROM bot_profiles ORDER BY created_at, id"
        ).fetchall()
        items = [{"bot_id": r["id"], "display_name": r["display_name"], "description": r["description"],
                  "avatar": r["avatar"], "avatar_color": r["avatar_color"], "status": r["status"],
                  "current_version": r["current_version"], "canonical_session_id": r["canonical_session_id"],
                  "created_at": r["created_at"], "updated_at": r["updated_at"]} for r in rows]
        return {"ok": True, "code": "", "error": "", "items": items, "source": source or ""}
    except Exception as exc:
        return {"ok": False, "code": "cindy_unavailable", "error": "Cindy 活动库暂不可用（%s）" % type(exc).__name__,
                "items": [], "source": ""}
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


# ---------------- 备份 / pre-image / 回滚 ----------------

def _backup_dir(backup_dir=None):
    return os.path.abspath(backup_dir or _env_first("OFFICE_CINDY_BACKUP_DIR") or BACKUP_DIR)


def _backup_sort_key(fp):
    """按创建时间排序（同一秒内多次写时不能用随机后缀的字母序判断新旧）。"""
    try:
        st = os.stat(fp)
        return (st.st_mtime_ns, st.st_ctime_ns, os.path.basename(fp))
    except OSError:
        return (0, 0, os.path.basename(fp))


def list_backups(backup_dir=None):
    d = _backup_dir(backup_dir)
    if not os.path.isdir(d):
        return []
    out = []
    for fp in sorted(glob.glob(os.path.join(d, "bk_*.db")), key=_backup_sort_key):
        bid = os.path.basename(fp)[:-3]
        out.append({"backup_id": bid, "db": fp, "preimage": os.path.join(d, bid + ".preimage.json")})
    return out


def _prune_backups(d, keep, current_id):
    files = sorted(glob.glob(os.path.join(d, "bk_*.db")), key=_backup_sort_key)
    excess = len(files) - int(keep)
    if excess <= 0:
        return
    for fp in files:
        if excess <= 0:
            break
        bid = os.path.basename(fp)[:-3]
        if bid == current_id:
            continue
        try:
            os.remove(fp)
            excess -= 1
        except OSError:
            continue
        try:
            os.remove(os.path.join(d, bid + ".preimage.json"))
        except OSError:
            pass


def _make_backup(db_path, backup_dir=None, keep=BACKUP_KEEP):
    """写前整库 online backup（sqlite3 backup API，含 WAL）＋磁盘余量检查；返回 (backup_id, backup_path, err)。"""
    d = _backup_dir(backup_dir)
    os.makedirs(d, exist_ok=True)
    db_size = os.path.getsize(db_path)
    need = db_size * (int(keep) + 1) + 64 * 1024 * 1024
    try:
        free = shutil.disk_usage(d).free
    except OSError:
        free = 0
    if free < need:
        return "", "", "disk_space_low"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_id = "bk_%s_%s" % (stamp, secrets.token_hex(3))
    dst_path = os.path.join(d, backup_id + ".db")
    src = dst = None
    try:
        src = open_ro(db_path)
        dst = sqlite3.connect(dst_path)
        src.backup(dst)
        dst.execute("PRAGMA quick_check").fetchone()
        return backup_id, dst_path, ""
    except Exception as exc:
        try:
            if os.path.exists(dst_path):
                os.remove(dst_path)
        except OSError:
            pass
        return "", "", "backup_failed:%s" % type(exc).__name__
    finally:
        for c in (dst, src):
            if c is not None:
                try:
                    c.close()
                except Exception:
                    pass


def restore_from_backup(backup_id, backup_dir=None, db_path=None, preimage_path=None):
    """隔离演练/人工回滚：用整库备份覆盖 Cindy DB（删 -wal/-shm）并恢复 SOUL.md；
    调用方须确保无写连接（平台不自动强杀/重启 Cindy）。返回 {ok, integrity, fk_rows, soul_restored}。"""
    d = _backup_dir(backup_dir)
    bk = os.path.join(d, backup_id + ".db")
    if not os.path.isfile(bk):
        return {"ok": False, "code": "backup_not_found"}
    if db_path is None:
        db_path, _src = resolve_db_path()
    pre_path = preimage_path or os.path.join(d, backup_id + ".preimage.json")
    pre = {}
    try:
        if os.path.isfile(pre_path):
            with open(pre_path, "r", encoding="utf-8") as fh:
                pre = json.load(fh)
    except Exception:
        pre = {}
    try:
        for suf in ("-wal", "-shm"):
            if os.path.exists(db_path + suf):
                os.remove(db_path + suf)
        shutil.copy2(bk, db_path)
        soul_restored = False
        soul = pre.get("soul") or {}
        if soul.get("path") and soul.get("bytes_b64") is not None:
            raw = base64.b64decode(soul["bytes_b64"].encode("ascii"))
            sp = soul["path"]
            tmp = sp + ".restore.tmp"
            with open(tmp, "wb") as fh:
                fh.write(raw)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, sp)
            soul_restored = True
        con = open_ro(db_path)
        try:
            integ = con.execute("PRAGMA integrity_check").fetchone()[0]
            fk = len(con.execute("PRAGMA foreign_key_check").fetchall())
        finally:
            con.close()
        return {"ok": True, "integrity": integ, "fk_rows": fk, "soul_restored": soul_restored}
    except Exception as exc:
        return {"ok": False, "code": "restore_failed:%s" % type(exc).__name__}


# ---------------- 写事务（仅 display_name） ----------------

def _retry_delay_s():
    try:
        return max(0.01, int(_env_first("OFFICE_CINDY_RETRY_MS") or "300") / 1000.0)
    except ValueError:
        return 0.3


def rename_display_name(bot_id, new_display_name, expected_version, db_path=None, backup_dir=None,
                        keep=BACKUP_KEEP, now_ms=None, run_integrity=False, prepare_soul=True):
    """写 display_name（唯一开放字段），完整复刻官方 writer 事务与工作区同步。

    返回 dict：成功 {ok:True, code:"", http:200, bot_id, old_display_name, display_name, old_version, version,
    backup_id, default_persona, soul_written, alias: {action,...}, elapsed_ms, integrity, fk_rows}；
    失败 {ok:False, http, code, error, hint?, current_version?, current_display_name?}。
    """
    t0 = time.time()
    if not isinstance(bot_id, str) or not bot_id.strip():
        return _fail(404, "roster_not_found", "伙伴不存在或未同步到 Cindy 名册")
    bot_id = bot_id.strip()
    if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version <= 0:
        return _fail(400, "invalid_version", "expectedVersion 必须为正整数", "请刷新后重试")
    clean, verr = validate_display_name(new_display_name)
    if verr:
        return _fail(400, verr["code"], verr["message"])
    new_name = clean

    if db_path is None:
        db_path, _src = resolve_db_path()
    if not db_path or not os.path.isfile(db_path):
        return _fail(503, "cindy_unavailable", "Cindy 活动库暂不可用，请稍后重试或联系技术负责人")
    probe = schema_probe(db_path)
    if not probe["ok"]:
        if probe["code"] == "cindy_unavailable":
            return _fail(503, "cindy_unavailable", "Cindy 活动库暂不可用，请稍后重试或联系技术负责人", reason=probe.get("reason", ""))
        return _fail(503, "cindy_schema_mismatch", "Cindy 数据结构与预期不一致，已暂停写入，请联系技术负责人",
                     reason=probe.get("reason", ""))

    # ---- 预读当前行 + 人设判定 + 准备 SOUL 临时文件 ----
    con = None
    try:
        con = open_ro(db_path)
        row = con.execute("SELECT * FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
        if not row:
            return _fail(404, "roster_not_found", "伙伴不存在或未同步到 Cindy 名册")
        cur = dict(row)
        if cur["current_version"] != expected_version:
            return _fail(409, "roster_version_conflict", "伙伴配置已更新，请刷新后重试",
                         hint="请刷新名册后重新确认保存",
                         current_version=cur["current_version"], current_display_name=cur["display_name"])
        if cur["status"] == "archived":
            return _fail(404, "roster_not_found", "伙伴不在名册中（已归档）")
        old_name = cur["display_name"]
        old_desc = cur["description"] or ""
        # 同名（排除自身后不算重名）：允许按官方「任何 update 写 updated_at / bump version」路径保存；
        # 不对未变化的新名额外新增错误码（错误码清单按技术负责人 7 点修订固定）。
        nvrow = con.execute(
            "SELECT * FROM bot_profile_versions WHERE bot_id=? AND version=?", (bot_id, cur["current_version"])
        ).fetchone()
        if not nvrow:
            return _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="version_row_missing")
        nv = dict(nvrow)
        old_identity = nv["identity_source"] or ""
        old_caps = nv["capabilities_json"] if nv["capabilities_json"] is not None else "{}"
        # 重名预检（同事务内还会再检一次）
        others = con.execute("SELECT id, display_name FROM bot_profiles WHERE id!=? AND status!='archived'", (bot_id,)).fetchall()
        target_norm = normalize_bot_name(new_name)
        if any(normalize_bot_name(o["display_name"]) == target_norm for o in others):
            return _fail(400, "display_name_duplicate", "已有同名伙伴，请换一个名字")
        # 规范人设判定：仅旧 identity_source 精确等于官方公式且工作区 SOUL.md 与 DB 源一致时按默认人设处理
        default_formula_old = build_default_identity(old_name, old_desc)
        is_formula = (old_identity == default_formula_old)
        folder = find_bot_folder(bot_id, db_path)
        soul_path = os.path.join(folder, "SOUL.md") if folder else ""
        soul_before = b""
        soul_exists = bool(soul_path and os.path.isfile(soul_path))
        if soul_exists:
            with open(soul_path, "rb") as fh:
                soul_before = fh.read()
        default_persona = False
        if is_formula:
            if not soul_exists or soul_before != old_identity.encode("utf-8"):
                return _fail(500, "cindy_write_failed",
                             "无法确认默认人设与工作区 SOUL.md 一致，已拒绝写入（fail-closed）；请联系技术负责人",
                             reason="persona_unverified")
            default_persona = True
            new_identity = build_default_identity(new_name, old_desc)
        else:
            new_identity = old_identity
        # 预读 canonical 会话/link/alias（pre-image + 事务校验）
        active_links = [dict(r) for r in con.execute(
            "SELECT * FROM bot_session_links WHERE bot_id=? AND archived_at IS NULL ORDER BY id", (bot_id,)).fetchall()]
        archived_links = [dict(r) for r in con.execute(
            "SELECT id, role, profile_version, archived_at FROM bot_session_links WHERE bot_id=? AND archived_at IS NOT NULL ORDER BY id",
            (bot_id,)).fetchall()]
        canon_ids = [l["session_id"] for l in active_links if l["role"] == "canonical"]
        if not canon_ids:
            return _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="canonical_link_missing")
        canon_rows = [dict(r) for r in con.execute(
            "SELECT id, title, updated_at, working_dir, archived_at, status FROM sessions WHERE id IN (%s)"
            % ",".join("?" * len(canon_ids)), canon_ids).fetchall()]
        working_dir = ""
        for cr in canon_rows:
            if cr.get("working_dir"):
                working_dir = cr["working_dir"]
                break
        project_key = ("local:" + working_dir.replace("\\", "/")) if working_dir else ""
        alias_row = None
        if project_key:
            r = con.execute("SELECT project_key, alias, updated_at FROM project_aliases WHERE project_key=?", (project_key,)).fetchone()
            alias_row = dict(r) if r else None
    except Exception as exc:
        return _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                     reason="precheck_error:%s" % type(exc).__name__)
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass

    # ---- 写前备份（整库 online backup + 行/文件 pre-image） ----
    backup_id, backup_path, berr = _make_backup(db_path, backup_dir, keep)
    if not backup_id:
        return _fail(500, "cindy_write_failed", "保存失败：写前备份未完成（%s），未写入；请稍后重试或联系技术负责人" % berr,
                     reason=berr)
    d = _backup_dir(backup_dir)
    # R-339 小修：备份轮转提前到 _make_backup 成功后立即执行（早退路径也不再累积 bk_*.db/preimage；当前备份不删）
    try:
        _prune_backups(d, int(keep), backup_id)
    except Exception:
        pass
    pre_obj = {
        "backup_id": backup_id, "created_at": int(time.time() * 1000), "bot_id": bot_id,
        "bot_profile": cur, "version_row": nv, "active_links": active_links, "archived_links": archived_links,
        "canonical_sessions": canon_rows, "project_alias": alias_row,
        "soul": {"path": soul_path, "exists": soul_exists,
                 "bytes_b64": base64.b64encode(soul_before).decode("ascii") if soul_exists else None,
                 "sha256": hashlib.sha256(soul_before).hexdigest() if soul_exists else ""},
        "soul_new_b64": base64.b64encode(new_identity.encode("utf-8")).decode("ascii") if default_persona else None,
        "new_display_name": new_name,
    }
    pre_path = os.path.join(d, backup_id + ".preimage.json")
    try:
        with open(pre_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(pre_obj, fh, ensure_ascii=False)
    except Exception as exc:
        return _fail(500, "cindy_write_failed", "保存失败：写前快照未落盘，未写入；请稍后重试或联系技术负责人",
                     reason="preimage_failed:%s" % type(exc).__name__)

    # ---- 默认人设：事务前准备 SOUL 临时文件（失败则不进入数据库写） ----
    soul_tmp = ""
    if default_persona and prepare_soul:
        try:
            soul_tmp = soul_path + ".r336tmp." + secrets.token_hex(4)
            with open(soul_tmp, "wb") as fh:
                fh.write(new_identity.encode("utf-8"))
                fh.flush()
                os.fsync(fh.fileno())
        except Exception as exc:
            try:
                if soul_tmp and os.path.exists(soul_tmp):
                    os.remove(soul_tmp)
            except OSError:
                pass
            return _fail(500, "cindy_write_failed", "保存失败：工作区 SOUL.md 暂存写入失败，未写入；请稍后重试或联系技术负责人",
                         reason="soul_prepare_failed:%s" % type(exc).__name__, backup_id=backup_id)

    new_version = expected_version + 1
    single_now_ms = int(now_ms) if now_ms is not None else int(time.time() * 1000)

    def _tx(conx):
        r = conx.execute("SELECT * FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
        if not r:
            raise _TxAbort(_fail(404, "roster_not_found", "伙伴不存在或未同步到 Cindy 名册"))
        r = dict(r)
        if r["current_version"] != expected_version or r["display_name"] != old_name:
            raise _TxAbort(_fail(409, "roster_version_conflict", "伙伴配置已更新，请刷新后重试",
                                 hint="请刷新名册后重新确认保存",
                                 current_version=r["current_version"], current_display_name=r["display_name"]))
        others2 = conx.execute("SELECT id, display_name FROM bot_profiles WHERE id!=? AND status!='archived'", (bot_id,)).fetchall()
        if any(normalize_bot_name(o["display_name"]) == target_norm for o in others2):
            raise _TxAbort(_fail(400, "display_name_duplicate", "已有同名伙伴，请换一个名字"))
        nv2 = conx.execute("SELECT * FROM bot_profile_versions WHERE bot_id=? AND version=?", (bot_id, expected_version)).fetchone()
        if not nv2 or (nv2["identity_source"] or "") != old_identity:
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="version_changed"))
        # 1) bot_profiles（单一 now_ms；RowCount 必须 1）
        cur2 = conx.execute(
            "UPDATE bot_profiles SET display_name=?, current_version=?, updated_at=? "
            "WHERE id=? AND current_version=? AND display_name=?",
            (new_name, new_version, single_now_ms, bot_id, expected_version, old_name))
        if cur2.rowcount != 1:
            raise _TxAbort(_fail(409, "roster_version_conflict", "伙伴配置已更新，请刷新后重试",
                                 current_version=r["current_version"], current_display_name=r["display_name"]))
        # 2) 新版本行（custom 复制 identity；默认人设按公式重算；capabilities 复制）
        conx.execute(
            "INSERT INTO bot_profile_versions(id,bot_id,version,identity_source,capabilities_json,created_at) VALUES(?,?,?,?,?,?)",
            ("%s:v%d" % (bot_id, new_version), bot_id, new_version, new_identity, old_caps, single_now_ms))
        # 3) 活跃六类 links 升版本（archived 不动）
        conx.execute(
            "UPDATE bot_session_links SET profile_version=? WHERE bot_id=? AND role IN (%s) AND archived_at IS NULL"
            % ",".join("?" * len(ACTIVE_LINK_ROLES)),
            [new_version, bot_id] + list(ACTIVE_LINK_ROLES))
        # 4) canonical 会话标题/更新时间
        n_sess = conx.execute(
            "UPDATE sessions SET title=?, updated_at=? WHERE id IN (SELECT session_id FROM bot_session_links "
            "WHERE bot_id=? AND role='canonical' AND archived_at IS NULL)",
            (new_name, single_now_ms, bot_id)).rowcount
        if n_sess != len(canon_ids):
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="canonical_update_count"))
        # 5) 同连接回读四处不变量
        pb = conx.execute("SELECT display_name,current_version,updated_at FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
        if not pb or pb["display_name"] != new_name or pb["current_version"] != new_version or pb["updated_at"] != single_now_ms:
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_profile"))
        vv = conx.execute("SELECT COUNT(*) c, MAX(version) mx FROM bot_profile_versions WHERE bot_id=?", (bot_id,)).fetchone()
        lv = conx.execute("SELECT * FROM bot_profile_versions WHERE bot_id=? AND version=?", (bot_id, new_version)).fetchone()
        if (not lv or vv["c"] != new_version or vv["mx"] != new_version or lv["id"] != "%s:v%d" % (bot_id, new_version)
                or lv["created_at"] != single_now_ms or (lv["identity_source"] or "") != new_identity
                or lv["capabilities_json"] != old_caps):
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_version"))
        bad_links = conx.execute(
            "SELECT COUNT(*) FROM bot_session_links WHERE bot_id=? AND archived_at IS NULL AND profile_version!=?",
            (bot_id, new_version)).fetchone()[0]
        if bad_links != 0:
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_links"))
        canon_after = conx.execute(
            "SELECT title,updated_at FROM sessions WHERE id IN (SELECT session_id FROM bot_session_links "
            "WHERE bot_id=? AND role='canonical' AND archived_at IS NULL)", (bot_id,)).fetchall()
        if len(canon_after) != len(canon_ids) or any(ca["title"] != new_name or ca["updated_at"] != single_now_ms for ca in canon_after):
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_canonical"))
        return {"links_updated": len(active_links), "canonical_updated": n_sess}

    # ---- 执行事务（锁忙重试 1 次；失败整事务回滚） ----
    tx_info = None
    fail_res = None
    for attempt in range(2):
        conx = None
        try:
            conx = open_rw(db_path)
            conx.execute("BEGIN IMMEDIATE")
            tx_info = _tx(conx)
            conx.execute("COMMIT")
            break
        except _TxAbort as abort:
            try:
                if conx is not None:
                    conx.execute("ROLLBACK")
            except Exception:
                pass
            fail_res = abort.result
            break
        except sqlite3.OperationalError as exc:
            try:
                if conx is not None:
                    conx.execute("ROLLBACK")
            except Exception:
                pass
            low = str(exc).lower()
            if ("locked" in low or "busy" in low) and attempt == 0:
                time.sleep(_retry_delay_s() + random.random() * 0.1)
                continue
            if "locked" in low or "busy" in low:
                fail_res = _fail(503, "cindy_busy", "Cindy 正忙，请稍后重试", hint="请稍候重试（未写入任何数据）")
            else:
                fail_res = _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                                 reason="sqlite_error:%s" % type(exc).__name__)
            break
        except Exception as exc:
            try:
                if conx is not None:
                    conx.execute("ROLLBACK")
            except Exception:
                pass
            fail_res = _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                             reason="tx_error:%s" % type(exc).__name__)
            break
        finally:
            if conx is not None:
                try:
                    conx.close()
                except Exception:
                    pass
    if fail_res is not None or tx_info is None:
        try:
            if soul_tmp and os.path.exists(soul_tmp):
                os.remove(soul_tmp)
        except OSError:
            pass
        return fail_res or _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人")

    # ---- 提交后：SOUL.md 原子替换 / 别名 / 回读+完整性 / 清理 ----
    soul_written = False
    try:
        if default_persona and prepare_soul and soul_tmp:
            os.replace(soul_tmp, soul_path)
            soul_written = True
    except Exception as exc:
        # 事务已提交但文件替换失败：尽力恢复 SOUL 前值（旧文件未被替换时保持原样），返回失败并带 backup_id
        try:
            if soul_tmp and os.path.exists(soul_tmp):
                os.remove(soul_tmp)
        except OSError:
            pass
        return _fail(500, "cindy_write_failed", "保存失败：名册已写入，但工作区 SOUL.md 更新失败（数据库已提交未回滚，请按回滚手册 A 处理）；已保留备份 %s，请联系技术负责人" % backup_id,
                     reason="soul_replace_failed:%s" % type(exc).__name__, backup_id=backup_id)

    alias_action = "skipped"
    try:
        caps_obj = {}
        try:
            caps_obj = json.loads(old_caps or "{}")
        except Exception:
            caps_obj = {}
        project_mode = bool(isinstance(caps_obj, dict) and caps_obj.get("projectMode") is True)
        if project_key and project_mode:
            old_alias = (alias_row or {}).get("alias", "") if alias_row else ""
            old_alias_s = (old_alias or "").strip()
            allowed = {"", new_name, "Teammate " + new_name, old_name, "Buddy " + old_name, "Teammate " + old_name}
            if old_alias_s in allowed and old_alias_s != "Buddy " + new_name:
                alias_new = "Buddy " + new_name
                alias_ts = int(time.time() * 1000)  # 独立时钟（官方 nameBotProject）
                ca = open_rw(db_path)
                try:
                    ca.execute("BEGIN IMMEDIATE")
                    ca.execute(
                        "INSERT INTO project_aliases(project_key,alias,updated_at) VALUES(?,?,?) "
                        "ON CONFLICT(project_key) DO UPDATE SET alias=excluded.alias, updated_at=excluded.updated_at",
                        (project_key, alias_new, alias_ts))
                    ca.execute("COMMIT")
                    alias_action = "updated"
                except Exception:
                    try:
                        ca.execute("ROLLBACK")
                    except Exception:
                        pass
                    alias_action = "update_failed"
                finally:
                    ca.close()
            else:
                alias_action = "preserved_custom" if old_alias_s else "skipped_empty"
        else:
            alias_action = "skipped_no_project_mode"
    except Exception:
        alias_action = "update_failed"

    integrity = "skipped"
    fk_rows = None
    read_ok = False
    try:
        cf = open_ro(db_path)
        try:
            pr = cf.execute("SELECT display_name,current_version,updated_at FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
            vf = cf.execute("SELECT COUNT(*) c, MAX(version) mx FROM bot_profile_versions WHERE bot_id=?", (bot_id,)).fetchone()
            canon_f = cf.execute(
                "SELECT title,updated_at FROM sessions WHERE id IN (SELECT session_id FROM bot_session_links "
                "WHERE bot_id=? AND role='canonical' AND archived_at IS NULL)", (bot_id,)).fetchall()
            bad_f = cf.execute(
                "SELECT COUNT(*) FROM bot_session_links WHERE bot_id=? AND archived_at IS NULL AND profile_version!=?",
                (bot_id, new_version)).fetchone()[0]
            read_ok = bool(pr and pr["display_name"] == new_name and pr["current_version"] == new_version
                           and pr["updated_at"] == single_now_ms and vf["c"] == new_version and vf["mx"] == new_version
                           and len(canon_f) == len(canon_ids) and all(x["title"] == new_name for x in canon_f) and bad_f == 0)
            fk_rows = len(cf.execute("PRAGMA foreign_key_check").fetchall())
            if run_integrity:
                integrity = cf.execute("PRAGMA integrity_check").fetchone()[0]
            else:
                integrity = "skipped"  # 每次写不跑 integrity_check（大库耗时）；仅 foreign_key_check＋四处不变量回读
        finally:
            cf.close()
    except Exception as exc:
        integrity = "error:%s" % type(exc).__name__
    try:
        _prune_backups(d, int(keep), backup_id)
    except Exception:
        pass
    if not read_ok or fk_rows != 0 or (run_integrity and integrity != "ok"):
        return _fail(500, "cindy_write_failed",
                     "写入后校验未通过（backup %s），请刷新核查并联系技术负责人按回滚手册处理" % backup_id,
                     reason="post_readback", backup_id=backup_id)
    return {"ok": True, "code": "", "http": 200, "bot_id": bot_id, "old_display_name": old_name,
            "display_name": new_name, "old_version": expected_version, "version": new_version,
            "backup_id": backup_id, "default_persona": default_persona, "soul_written": soul_written,
            "alias": {"action": alias_action}, "links_updated": tx_info["links_updated"],
            "canonical_updated": tx_info["canonical_updated"], "integrity": integrity, "fk_rows": fk_rows,
            "elapsed_ms": int((time.time() - t0) * 1000)}


# ---------------- R-354：头像写回（F2/F4） ----------------

BOT_AVATAR_HUES = ("red", "orange", "amber", "green", "teal", "blue", "violet", "pink", "graphite")
AVATAR_MAX_BYTES = 5 * 1024 * 1024
# 写回 Cindy 头像只收 PNG 字节；jpg/webp → PNG 由调用方（server.py，Pillow）转换。
_AVATAR_EXT_ALIASES = {"png": "png"}
_AVATAR_MIME_BY_EXT = {"png": "image/png"}
_MANAGED_AVATAR_EXTS = {"png": "png", "jpg": "jpg", "jpeg": "jpg", "webp": "webp"}
_MANAGED_AVATAR_RE = re.compile(r"^cindy-media://blobs/([0-9a-f]{64})\.(png|jpg|jpeg|webp)$")
_AVATAR_COLOR_RE = re.compile(r"^[a-z]{2,16}$")
# 对齐官方 setBotProfileAvatarCore -> bots.updateProfile：自定义头像图上传不升 current_version、
# 不写版本行、不动 links/canonical/SOUL，仅写 avatar/avatar_color/updated_at + 替换 media_refs(bot-avatar)。
AVATAR_BUMP_VERSION = False
AVATAR_BUSY_TIMEOUT_MS = 2000


def sniff_avatar_mime(buf):
    """按魔数识别 PNG/JPEG/WebP；其他返回 ""。"""
    if not isinstance(buf, (bytes, bytearray)) or not buf:
        return ""
    b = bytes(buf[:16])
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if b[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    return ""


def validate_avatar_image(image_bytes, ext="png"):
    """R-354 写回头像校验（仅 PNG）：返回 (clean_ext, mime, None) 或 (None, None, {code,message})。"""
    if not isinstance(ext, str) or ext.strip().lstrip(".").lower() not in _AVATAR_EXT_ALIASES:
        return None, None, {"code": "avatar_invalid", "message": "头像写回仅支持 PNG（jpg/webp 请先转为 PNG）"}
    clean_ext = "png"
    if not isinstance(image_bytes, (bytes, bytearray)) or len(image_bytes) == 0:
        return None, None, {"code": "avatar_invalid", "message": "头像图片为空或格式无效"}
    if len(image_bytes) > AVATAR_MAX_BYTES:
        return None, None, {"code": "avatar_too_large", "message": "头像图片必须小于 5 MB"}
    if bytes(image_bytes[:8]) != b"\x89PNG\r\n\x1a\n" or sniff_avatar_mime(image_bytes) != "image/png":
        return None, None, {"code": "avatar_invalid", "message": "头像图片内容与 PNG 格式不符"}
    return clean_ext, _AVATAR_MIME_BY_EXT[clean_ext], None


def resolve_media_dir(db_path=None):
    """Cindy 媒体根目录：OFFICE_CINDY_MEDIA_DIR > <Cindy DB 所在目录>/cindy-media（与官方 userData 布局一致）。"""
    env = _env_first("OFFICE_CINDY_MEDIA_DIR")
    if env:
        return os.path.abspath(env)
    if db_path is None:
        db_path, _src = resolve_db_path()
    if not db_path:
        return ""
    return os.path.join(os.path.dirname(os.path.abspath(db_path)), "cindy-media")


def _avatar_blob_path(media_dir, hash_hex, ext):
    return os.path.join(os.path.abspath(media_dir), "blobs", hash_hex[:2], "%s.%s" % (hash_hex, ext))


def resolve_managed_avatar_path(avatar_url, db_path=None, media_dir=None):
    """解析 managed 头像串（cindy-media://blobs/<64hex>.<ext>）到本地 blob 路径（只读；非法/不存在返回 ""）。"""
    if not isinstance(avatar_url, str):
        return ""
    m = _MANAGED_AVATAR_RE.fullmatch(avatar_url.strip())
    if not m:
        return ""
    md = os.path.abspath(media_dir) if media_dir else resolve_media_dir(db_path)
    if not md:
        return ""
    ext = _MANAGED_AVATAR_EXTS.get(m.group(2), m.group(2))
    p = _avatar_blob_path(md, m.group(1), ext)
    try:
        root = os.path.abspath(os.path.join(md, "blobs"))
        if not os.path.abspath(p).startswith(root + os.sep):
            return ""
        return p if os.path.isfile(p) else ""
    except Exception:
        return ""


def read_managed_avatar(avatar_url, db_path=None, media_dir=None):
    """只读读取 managed 头像 blob（供 F3 同步复制到网页本地头像目录）；返回 {bytes,mime,ext,hash} 或 None。"""
    p = resolve_managed_avatar_path(avatar_url, db_path=db_path, media_dir=media_dir)
    if not p:
        return None
    m = _MANAGED_AVATAR_RE.fullmatch(avatar_url.strip())
    try:
        with open(p, "rb") as fh:
            raw = fh.read(AVATAR_MAX_BYTES + 1)
        if len(raw) > AVATAR_MAX_BYTES or hashlib.sha256(raw).hexdigest() != m.group(1):
            return None
        ext = _MANAGED_AVATAR_EXTS.get(m.group(2), m.group(2))
        mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}.get(ext, "application/octet-stream")
        return {"bytes": raw, "mime": mime, "ext": ext, "hash": m.group(1)}
    except Exception:
        return None


def _write_avatar_blob(media_dir, buf, hash_hex, ext):
    """原子写 blob 文件 <media_dir>/blobs/<hash[:2]>/<hash>.<ext>；已存在同 hash 同内容则复用。
    返回 (path, created:bool, err)。"""
    dest = _avatar_blob_path(media_dir, hash_hex, ext)
    try:
        if os.path.exists(dest):
            if not os.path.isfile(dest) or os.path.getsize(dest) != len(buf):
                return "", False, "blob_conflict"
            try:
                with open(dest, "rb") as fh:
                    if hashlib.sha256(fh.read()).hexdigest() != hash_hex:
                        return "", False, "blob_conflict"
            except Exception:
                return "", False, "blob_conflict"
            return dest, False, ""
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = dest + ".tmp.%s" % secrets.token_hex(4)
        try:
            with open(tmp, "wb") as fh:
                fh.write(buf)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, dest)
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            raise
        return dest, True, ""
    except Exception as exc:
        return "", False, "blob_write_failed:%s" % type(exc).__name__


def set_bot_avatar(bot_id, image_bytes, expected_version=None, *args, avatar_color=None, db_path=None,
                   backup_dir=None, keep=BACKUP_KEEP, now_ms=None, run_integrity=False, media_dir=None,
                   expected_avatar=None, ext=None):
    """R-354 头像写回：PNG 头像落 Cindy blob＋替换 media_refs(bot-avatar)＋更新 bot_profiles.avatar/avatar_color。

    最终合同签名：set_bot_avatar(bot_id, png_bytes, expected_version, avatar_color=None, …)
    （同时兼容旧 4 参调用 set_bot_avatar(bot_id, png_bytes, "png", expected_version, avatar_color=…)：第 3 位为 ext 时自动识别）。
    硬约束：
    - 只收 PNG 字节（校验 \\x89PNG\\r\\n\\x1a\\n 魔数，否则 400 avatar_invalid）；jpg/webp→PNG 由调用方转换；
      blob 路径 cindy-media/blobs/<h[:2]>/<h>.png（h=sha256(png bytes)）。
    - 并发：不做重试循环；单次 busy_timeout≤2s（AVATAR_BUSY_TIMEOUT_MS），locked/busy → 503 cindy_busy；
      事务整体回滚、备份完好、本次新 blob 删除。
    对齐官方 setBotProfileAvatarCore：强校验 expected_version（不符 409）；任何 update 写 updated_at=now_ms；
    不改 version/links/canonical/SOUL；旧 blob 文件保留；写前整库 online backup＋行 pre-image；
    写后回读不变量＋foreign_key_check（+ run_integrity 时 PRAGMA integrity_check）；校验失败→按写前备份回滚复原并删本次新 blob。
    返回成功 {ok, code:"", http:200, bot_id, avatar, avatar_color, old_avatar, old_avatar_color,
    old_version, version, changed, backup_id, blob_written, media_refs, integrity, fk_rows, updated_at, elapsed_ms}。
    """
    # 调用形式兼容（不改语义）：合同口径第 3 位是 expected_version；旧 4 参口径第 3 位是 ext（字符串）、第 4 位是 expected_version。
    if args:
        if isinstance(expected_version, str):
            if ext is None:
                ext = expected_version
            expected_version = args[0]
            if len(args) > 1 and avatar_color is None and (args[1] is None or isinstance(args[1], str)):
                avatar_color = args[1]
        else:
            if avatar_color is None and (args[0] is None or isinstance(args[0], str)):
                avatar_color = args[0]
    if ext is None:
        ext = "png"
    t0 = time.time()
    if not isinstance(bot_id, str) or not bot_id.strip():
        return _fail(404, "roster_not_found", "伙伴不存在或未同步到 Cindy 名册")
    bot_id = bot_id.strip()
    if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version <= 0:
        return _fail(400, "invalid_version", "expectedVersion 必须为正整数", "请刷新后重试")
    clean_ext, mime, verr = validate_avatar_image(image_bytes, ext)
    if verr:
        return _fail(400, verr["code"], verr["message"])
    if avatar_color is not None:
        if not isinstance(avatar_color, str) or not _AVATAR_COLOR_RE.fullmatch(avatar_color.strip().lower()):
            return _fail(400, "avatar_color_invalid", "avatarColor 需为 2–16 位小写字母")
        avatar_color = avatar_color.strip().lower()

    if db_path is None:
        db_path, _src = resolve_db_path()
    if not db_path or not os.path.isfile(db_path):
        return _fail(503, "cindy_unavailable", "Cindy 活动库暂不可用，请稍后重试或联系技术负责人")
    probe = schema_probe(db_path)
    if not probe["ok"]:
        if probe["code"] == "cindy_unavailable":
            return _fail(503, "cindy_unavailable", "Cindy 活动库暂不可用，请稍后重试或联系技术负责人", reason=probe.get("reason", ""))
        return _fail(503, "cindy_schema_mismatch", "Cindy 数据结构与预期不一致，已暂停写入，请联系技术负责人",
                     reason=probe.get("reason", ""))

    raw = bytes(image_bytes)
    hash_hex = hashlib.sha256(raw).hexdigest()
    new_url = "cindy-media://blobs/%s.%s" % (hash_hex, clean_ext)

    # ---- 预读当前行 / 版本行 / 活跃 links / canonical / media_refs ----
    try:
        con = open_ro(db_path)
    except Exception:
        return _fail(503, "cindy_unavailable", "Cindy 活动库暂不可用，请稍后重试或联系技术负责人")
    try:
        row = con.execute("SELECT * FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
        if not row:
            return _fail(404, "roster_not_found", "伙伴不存在或未同步到 Cindy 名册")
        cur = dict(row)
        if cur["current_version"] != expected_version:
            return _fail(409, "roster_version_conflict", "伙伴配置已更新，请刷新后重试",
                         hint="请刷新名册后重新确认保存",
                         current_version=cur["current_version"], current_display_name=cur["display_name"])
        if expected_avatar is not None and (cur["avatar"] or "") != str(expected_avatar):
            return _fail(409, "roster_avatar_conflict", "伙伴头像已更新，请刷新后重试",
                         hint="请刷新名册后重新上传",
                         current_version=cur["current_version"], current_display_name=cur["display_name"],
                         current_avatar=cur["avatar"] or "")
        if cur["status"] == "archived":
            return _fail(404, "roster_not_found", "伙伴不在名册中（已归档）")
        nvrow = con.execute("SELECT * FROM bot_profile_versions WHERE bot_id=? AND version=?",
                            (bot_id, cur["current_version"])).fetchone()
        if not nvrow:
            return _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="version_row_missing")
        nv = dict(nvrow)
        old_avatar = cur["avatar"] or ""
        old_color = cur["avatar_color"] or ""
        new_color = avatar_color if avatar_color is not None else old_color
        old_refs = [dict(r) for r in con.execute(
            "SELECT * FROM media_refs WHERE ref_kind='bot-avatar' AND ref_id=? ORDER BY id", (bot_id,)).fetchall()]
        refs_total = con.execute("SELECT COUNT(*) FROM media_refs").fetchone()[0]
        active_links = [dict(r) for r in con.execute(
            "SELECT id, role, profile_version, archived_at FROM bot_session_links WHERE bot_id=? AND archived_at IS NULL ORDER BY id",
            (bot_id,)).fetchall()]
        canon_rows = [dict(r) for r in con.execute(
            "SELECT id, title, updated_at FROM sessions WHERE id IN (SELECT session_id FROM bot_session_links "
            "WHERE bot_id=? AND role='canonical' AND archived_at IS NULL) ORDER BY id", (bot_id,)).fetchall()]
    except Exception as exc:
        return _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                     reason="precheck_error:%s" % type(exc).__name__)
    finally:
        try:
            con.close()
        except Exception:
            pass

    # 同一张图、同色、media_refs 已就位 → 幂等无变化，不备份不写库
    if old_avatar == new_url and new_color == old_color and len(old_refs) == 1 and old_refs[0].get("hash") == hash_hex:
        return {"ok": True, "code": "", "http": 200, "bot_id": bot_id, "avatar": new_url, "avatar_color": new_color,
                "old_avatar": old_avatar, "old_avatar_color": old_color,
                "old_version": expected_version, "version": expected_version, "changed": False,
                "backup_id": "", "blob_written": False, "media_refs": 1, "integrity": "skipped", "fk_rows": 0,
                "updated_at": cur.get("updated_at", 0), "elapsed_ms": int((time.time() - t0) * 1000)}

    # ---- 写前备份（整库 online backup） ----
    backup_id, backup_path, berr = _make_backup(db_path, backup_dir, keep)
    if not backup_id:
        return _fail(500, "cindy_write_failed", "保存失败：写前备份未完成（%s），未写入；请稍后重试或联系技术负责人" % berr,
                     reason=berr)
    d = _backup_dir(backup_dir)
    try:
        _prune_backups(d, int(keep), backup_id)
    except Exception:
        pass

    # ---- blob 落盘（已存在同 hash 同内容则复用） ----
    md = media_dir or resolve_media_dir(db_path)
    if not md:
        return _fail(500, "cindy_write_failed", "保存失败：头像存储目录不可用，未写入", reason="media_dir_unavailable",
                     backup_id=backup_id)
    blob_path, blob_created, werr = _write_avatar_blob(md, raw, hash_hex, clean_ext)
    if not blob_path:
        return _fail(500, "cindy_write_failed", "保存失败：头像文件写入失败（%s），未写入" % werr, reason=werr,
                     backup_id=backup_id)

    blob_ext_db = "." + clean_ext
    new_ref_id = str(uuid.uuid4())
    single_now_ms = int(now_ms) if now_ms is not None else int(time.time() * 1000)
    new_version = (expected_version + 1) if AVATAR_BUMP_VERSION else expected_version

    pre_obj = {
        "backup_id": backup_id, "created_at": int(time.time() * 1000), "bot_id": bot_id, "kind": "set_bot_avatar",
        "bot_profile": cur, "version_row": nv, "media_refs": old_refs, "active_links": active_links,
        "canonical_sessions": canon_rows, "old_avatar": old_avatar, "old_avatar_color": old_color,
        "new_avatar": new_url, "new_avatar_color": new_color, "new_hash": hash_hex, "new_ref_id": new_ref_id,
        "blob": {"path": blob_path, "created": bool(blob_created), "hash": hash_hex, "ext": blob_ext_db,
                 "mime": mime, "bytes": len(raw)},
        "new_version": new_version, "bump_version": bool(AVATAR_BUMP_VERSION),
    }
    pre_path = os.path.join(d, backup_id + ".preimage.json")
    try:
        with open(pre_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(pre_obj, fh, ensure_ascii=False)
    except Exception as exc:
        if blob_created:
            try:
                os.remove(blob_path)
            except OSError:
                pass
        return _fail(500, "cindy_write_failed", "保存失败：写前快照未落盘，未写入；请稍后重试或联系技术负责人",
                     reason="preimage_failed:%s" % type(exc).__name__, backup_id=backup_id)

    def _tx(conx):
        r = conx.execute("SELECT * FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
        if not r:
            raise _TxAbort(_fail(404, "roster_not_found", "伙伴不存在或未同步到 Cindy 名册"))
        r = dict(r)
        if (r["current_version"] != expected_version or (r["avatar"] or "") != old_avatar
                or (r["avatar_color"] or "") != old_color):
            raise _TxAbort(_fail(409, "roster_version_conflict", "伙伴配置已更新，请刷新后重试",
                                 hint="请刷新名册后重新确认保存",
                                 current_version=r["current_version"], current_display_name=r["display_name"]))
        nv2 = conx.execute("SELECT * FROM bot_profile_versions WHERE bot_id=? AND version=?",
                           (bot_id, expected_version)).fetchone()
        if (not nv2 or (nv2["identity_source"] or "") != (nv["identity_source"] or "")
                or (nv2["capabilities_json"] if nv2["capabilities_json"] is not None else "{}")
                != (nv["capabilities_json"] if nv["capabilities_json"] is not None else "{}")):
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                                 reason="version_changed"))
        # 1) media_blobs upsert（真实库 ext 带点，如 .png；同 hash 已存在则只刷新访问时间）
        conx.execute(
            "INSERT INTO media_blobs(hash,ext,mime_type,bytes,is_cache,created_at,last_access_at) VALUES(?,?,?,?,0,?,?) "
            "ON CONFLICT(hash) DO UPDATE SET is_cache=0, last_access_at=excluded.last_access_at",
            (hash_hex, blob_ext_db, mime, len(raw), single_now_ms, single_now_ms))
        # 2) 替换 bot-avatar media_refs（删旧插新）
        conx.execute("DELETE FROM media_refs WHERE ref_kind='bot-avatar' AND ref_id=?", (bot_id,))
        conx.execute(
            "INSERT INTO media_refs(id,hash,ref_kind,ref_id,origin_session_id,origin_kind,origin_id,created_at,label) "
            "VALUES(?,?,'bot-avatar',?,NULL,'user',NULL,?,NULL)",
            (new_ref_id, hash_hex, bot_id, single_now_ms))
        # 3) bot_profiles：avatar/avatar_color/updated_at（AVATAR_BUMP_VERSION=True 时同时升版本）
        cur2 = conx.execute(
            "UPDATE bot_profiles SET avatar=?, avatar_color=?, current_version=?, updated_at=? "
            "WHERE id=? AND current_version=? AND avatar=?",
            (new_url, new_color, new_version, single_now_ms, bot_id, expected_version, old_avatar))
        if cur2.rowcount != 1:
            raise _TxAbort(_fail(409, "roster_version_conflict", "伙伴配置已更新，请刷新后重试",
                                 current_version=r["current_version"], current_display_name=r["display_name"]))
        if AVATAR_BUMP_VERSION:
            conx.execute(
                "INSERT INTO bot_profile_versions(id,bot_id,version,identity_source,capabilities_json,created_at) VALUES(?,?,?,?,?,?)",
                ("%s:v%d" % (bot_id, new_version), bot_id, new_version, nv["identity_source"] or "",
                 nv["capabilities_json"] if nv["capabilities_json"] is not None else "{}", single_now_ms))
            conx.execute(
                "UPDATE bot_session_links SET profile_version=? WHERE bot_id=? AND role IN (%s) AND archived_at IS NULL"
                % ",".join("?" * len(ACTIVE_LINK_ROLES)),
                [new_version, bot_id] + list(ACTIVE_LINK_ROLES))
        # 4) 同连接回读不变量
        pb = conx.execute("SELECT avatar,avatar_color,current_version,updated_at FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
        if (not pb or pb["avatar"] != new_url or pb["avatar_color"] != new_color
                or pb["current_version"] != new_version or pb["updated_at"] != single_now_ms):
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_profile"))
        mrefs = conx.execute("SELECT id,hash,origin_kind,created_at FROM media_refs WHERE ref_kind='bot-avatar' AND ref_id=?", (bot_id,)).fetchall()
        if (len(mrefs) != 1 or mrefs[0]["id"] != new_ref_id or mrefs[0]["hash"] != hash_hex
                or mrefs[0]["origin_kind"] != "user" or mrefs[0]["created_at"] != single_now_ms):
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_media_refs"))
        vv = conx.execute("SELECT COUNT(*) c, MAX(version) mx FROM bot_profile_versions WHERE bot_id=?", (bot_id,)).fetchone()
        if vv["c"] != new_version or vv["mx"] != new_version:
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_versions"))
        bad_links = conx.execute(
            "SELECT COUNT(*) FROM bot_session_links WHERE bot_id=? AND archived_at IS NULL AND profile_version!=?",
            (bot_id, new_version)).fetchone()[0]
        if bad_links != 0:
            raise _TxAbort(_fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人", reason="readback_links"))
        return {"media_refs": len(mrefs)}

    tx_info = None
    fail_res = None
    # 硬约束②：不做重试循环；单次 busy_timeout≤2s；locked/busy → 503 cindy_busy（整体回滚＋删本次新 blob）
    conx = None
    try:
        conx = open_rw(db_path, timeout_ms=min(_busy_timeout_ms(), AVATAR_BUSY_TIMEOUT_MS))
        conx.execute("BEGIN IMMEDIATE")
        tx_info = _tx(conx)
        conx.execute("COMMIT")
    except _TxAbort as abort:
        try:
            if conx is not None:
                conx.execute("ROLLBACK")
        except Exception:
            pass
        fail_res = abort.result
    except sqlite3.OperationalError as exc:
        try:
            if conx is not None:
                conx.execute("ROLLBACK")
        except Exception:
            pass
        low = str(exc).lower()
        if "locked" in low or "busy" in low:
            fail_res = _fail(503, "cindy_busy", "Cindy 正忙，请稍后重试", hint="请稍候重试（未写入任何数据）",
                             backup_id=backup_id)
        else:
            fail_res = _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                             reason="sqlite_error:%s" % type(exc).__name__, backup_id=backup_id)
    except Exception as exc:
        try:
            if conx is not None:
                conx.execute("ROLLBACK")
        except Exception:
            pass
        fail_res = _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                         reason="tx_error:%s" % type(exc).__name__, backup_id=backup_id)
    finally:
        if conx is not None:
            try:
                conx.close()
            except Exception:
                pass
    if fail_res is not None or tx_info is None:
        if blob_created:
            try:
                os.remove(blob_path)
            except OSError:
                pass
        return fail_res or _fail(500, "cindy_write_failed", "保存失败，未写入（已回滚）；请稍后重试或联系技术负责人",
                                 backup_id=backup_id)

    # ---- 提交后回读＋完整性校验 ----
    integrity = "skipped"
    fk_rows = None
    read_ok = False
    try:
        cf = open_ro(db_path)
        try:
            pr = cf.execute("SELECT avatar,avatar_color,current_version,updated_at FROM bot_profiles WHERE id=?", (bot_id,)).fetchone()
            rf = [dict(x) for x in cf.execute("SELECT id,hash,origin_kind,created_at FROM media_refs WHERE ref_kind='bot-avatar' AND ref_id=?", (bot_id,)).fetchall()]
            vf = cf.execute("SELECT COUNT(*) c, MAX(version) mx FROM bot_profile_versions WHERE bot_id=?", (bot_id,)).fetchone()
            lf = [dict(x) for x in cf.execute("SELECT id,role,profile_version,archived_at FROM bot_session_links WHERE bot_id=? AND archived_at IS NULL ORDER BY id", (bot_id,)).fetchall()]
            cnf = [dict(x) for x in cf.execute(
                "SELECT id,title,updated_at FROM sessions WHERE id IN (SELECT session_id FROM bot_session_links "
                "WHERE bot_id=? AND role='canonical' AND archived_at IS NULL) ORDER BY id", (bot_id,)).fetchall()]
            rt = cf.execute("SELECT COUNT(*) FROM media_refs").fetchone()[0]
            want_links = [dict(l, profile_version=(new_version if AVATAR_BUMP_VERSION else l["profile_version"]))
                          for l in active_links]
            read_ok = bool(
                pr and pr["avatar"] == new_url and pr["avatar_color"] == new_color
                and pr["current_version"] == new_version and pr["updated_at"] == single_now_ms
                and len(rf) == 1 and rf[0]["id"] == new_ref_id and rf[0]["hash"] == hash_hex
                and rf[0]["origin_kind"] == "user" and rf[0]["created_at"] == single_now_ms
                and vf["c"] == new_version and vf["mx"] == new_version
                and lf == want_links and cnf == canon_rows
                and rt == refs_total - len(old_refs) + 1)
            fk_rows = len(cf.execute("PRAGMA foreign_key_check").fetchall())
            if run_integrity:
                integrity = cf.execute("PRAGMA integrity_check").fetchone()[0]
            else:
                integrity = "skipped"
        finally:
            cf.close()
    except Exception as exc:
        integrity = "error:%s" % type(exc).__name__
    if not read_ok or fk_rows != 0 or (run_integrity and integrity != "ok"):
        # 硬约束③：写后 integrity/fk/回读校验失败 → 按写前整库备份回滚复原＋删除本次新建 blob
        restored = False
        try:
            rr = restore_from_backup(backup_id, backup_dir=backup_dir, db_path=db_path, preimage_path=pre_path)
            restored = bool(rr.get("ok"))
        except Exception:
            restored = False
        if blob_created:
            try:
                os.remove(blob_path)
            except OSError:
                pass
        msg = ("写入后校验未通过，已按写前备份回滚复原（backup %s）；请稍后重试或联系技术负责人" % backup_id
               if restored else
               "写入后校验未通过（backup %s），回滚复原未完成，请刷新核查并联系技术负责人按回滚手册处理" % backup_id)
        out = _fail(500, "cindy_write_failed", msg, reason="post_readback", backup_id=backup_id)
        out["restored"] = restored
        return out
    return {"ok": True, "code": "", "http": 200, "bot_id": bot_id, "avatar": new_url, "avatar_color": new_color,
            "old_avatar": old_avatar, "old_avatar_color": old_color,
            "old_version": expected_version, "version": new_version, "changed": True,
            "backup_id": backup_id, "blob_written": bool(blob_created), "media_refs": tx_info["media_refs"],
            "integrity": integrity, "fk_rows": fk_rows, "updated_at": single_now_ms,
            "elapsed_ms": int((time.time() - t0) * 1000)}
