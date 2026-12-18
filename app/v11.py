# -*- coding: utf-8 -*-
"""办公平台 1.1 增量后端模块（H 节 R-307、I 节 R-308、R-309 平台本机 HTTP MCP）。

由 app/server.py 导入并在同进程、同数据库、同锁内调用；不单独启动。
所有函数只通过传入的 server 模块对象（mod）使用其常量/工具函数，不反向 import。
"""
import json
import re
import sys
import uuid
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, unquote, urlparse


def _srv_mod():
    """运行期 server 模块（直接运行 server.py 时为 __main__；被导入时为 server）。"""
    return sys.modules.get("server") or sys.modules.get("__main__")


def _boss_label():
    """负责人称谓：读运行配置 bossLabel，缺省「负责人」（不写死个人称谓）。"""
    m = _srv_mod()
    try:
        if m is not None and hasattr(m, "boss_label"):
            return str(m.boss_label())
    except Exception:
        pass
    return "负责人"


def _hrbp_uid():
    """HRBP 账号 uid：优先配置 hr.hrbp_user_id；否则名册中 role 含 HRBP 的成员；否则 ''（不写死具体账号）。"""
    m = _srv_mod()
    cfg = getattr(m, "_LOADED_CONFIG", {}) if m is not None else {}
    if not isinstance(cfg, dict):
        cfg = {}
    hr = cfg.get("hr") or {}
    uid = str(hr.get("hrbp_user_id") or "").strip()
    if uid:
        return uid
    for mem in (cfg.get("members") or []):
        if isinstance(mem, dict) and "HRBP" in str(mem.get("role") or "").upper():
            return str(mem.get("id") or "")
    return ""

DEPT_ORDER = [("决策与总经办", "ZJ"), ("职能中心", "ZN"), ("创意中心", "CY"), ("技术执行团队", "JS")]
DEPT_CODE = {name: code for name, code in DEPT_ORDER}
CODE_DEPT = {code: name for name, code in DEPT_ORDER}
OKR_PERIODS = ["2026 Q4", "2027 Q1"]
OKR_STATUS = ("正常", "有风险", "延期")
PERF_GRADES = ("A", "B", "C", "D", "E", "F")
COLOR_PALETTE = ["#3a78a8", "#3f7d5a", "#b07a2a", "#6f5a9e", "#b34a5e", "#2f8ea8", "#b0492f", "#2f6f66"]
WEEK_FIELDS = (("task", "任务"), ("why", "为什么做"), ("problem", "解决什么问题"), ("result", "结果或目标"))


def _now():
    return datetime.now()


def _iso():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")


def _q(h, name, default=""):
    qs = parse_qs(urlparse(h.path).query)
    vals = qs.get(name)
    return vals[0] if vals else default


def _state(r):
    """R-329 M1 收口：users.status='left' → 旧语义 offboarded；其余 active。"""
    keys = r.keys() if hasattr(r, "keys") else []
    if "status" in keys:
        return "offboarded" if (r["status"] or "active") == "left" else "active"
    try:
        return r["state"] or "active"
    except Exception:
        return "active"


def _hired_at(r):
    keys = r.keys() if hasattr(r, "keys") else []
    if "hired_at" in keys and r["hired_at"]:
        return r["hired_at"]
    if "join_at" in keys and r["join_at"]:
        return r["join_at"]
    return ""


def _j(obj):
    return json.dumps(obj, ensure_ascii=False)


def _dept_code_of(dept):
    return DEPT_CODE.get(dept or "", "")


# ============================================================
# 迁移：只做加法（新增列 / 新表已在 SCHEMA，幂等建表/补列/种子）
# ============================================================
EXTRA_TABLES = [
    "CREATE TABLE IF NOT EXISTS dm_conversations (conv_id TEXT PRIMARY KEY, type TEXT, user_a TEXT, user_b TEXT, created_at TEXT, last_at TEXT DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS dm_reads (conv_id TEXT, user_id TEXT, last_read_id INTEGER DEFAULT 0, PRIMARY KEY(conv_id, user_id))",
    "CREATE TABLE IF NOT EXISTS weekly_reports (id TEXT PRIMARY KEY, user_id TEXT, week_start TEXT, week_end TEXT, task TEXT DEFAULT '', why TEXT DEFAULT '', problem TEXT DEFAULT '', result TEXT DEFAULT '', state TEXT DEFAULT 'draft', submitted_at TEXT DEFAULT '', updated_at TEXT DEFAULT '', UNIQUE(user_id, week_start))",
    "CREATE TABLE IF NOT EXISTS weekly_reads (report_id TEXT, reader_id TEXT, read_at TEXT, PRIMARY KEY(report_id, reader_id))",
    "CREATE TABLE IF NOT EXISTS okr_sheets (id TEXT PRIMARY KEY, user_id TEXT, period TEXT, state TEXT DEFAULT 'draft', updated_at TEXT DEFAULT '', submitted_at TEXT DEFAULT '', UNIQUE(user_id, period))",
    "CREATE TABLE IF NOT EXISTS okrs (id TEXT PRIMARY KEY, sheet_id TEXT, title TEXT, seq INTEGER)",
    "CREATE TABLE IF NOT EXISTS okr_krs (id TEXT PRIMARY KEY, okr_id TEXT, content TEXT, progress INTEGER DEFAULT 0, status TEXT DEFAULT '正常', evidence TEXT DEFAULT '', seq INTEGER)",
    "CREATE TABLE IF NOT EXISTS perf_reviews (id TEXT PRIMARY KEY, user_id TEXT, period TEXT, grade TEXT DEFAULT '', comment TEXT DEFAULT '', reviewer_id TEXT DEFAULT '', state TEXT DEFAULT 'draft', updated_at TEXT DEFAULT '', confirmed_at TEXT DEFAULT '', UNIQUE(user_id, period))",
]


def migrate(mod, c):
    """R-307/R-308 增量迁移（幂等、只做加法）：新表＋users.hired_at/dm_messages.conv_id＋默认会话行。"""
    for ddl in EXTRA_TABLES:
        c.execute(ddl)
    cols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
    for col, ddl in (("hired_at", "TEXT DEFAULT ''"),):
        if col not in cols:
            c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
    scols = [r[1] for r in c.execute("PRAGMA table_info(slots)").fetchall()]
    if "origin_slot_id" not in scols:
        c.execute("ALTER TABLE slots ADD COLUMN origin_slot_id TEXT DEFAULT ''")
    dcols = [r[1] for r in c.execute("PRAGMA table_info(dm_messages)").fetchall()]
    if "conv_id" not in dcols:
        c.execute("ALTER TABLE dm_messages ADD COLUMN conv_id TEXT DEFAULT ''")

    if c.execute("SELECT COUNT(*) FROM slots").fetchone()[0] == 0:
        ts = _iso()
        for dname, ids in mod.DEPTS:
            code = DEPT_CODE.get(dname, "")
            seq = 1
            if code == "ZJ":
                c.execute(
                    "INSERT INTO slots(slot_id,dept,dept_code,seq,kind,user_id,created_at,origin_slot_id) VALUES(?,?,?,?,?,?,?,?)",
                    ("OPC-BOSS", dname, code, 0, "boss", "boss", ts, ""),
                )
            for uid in ids:
                c.execute(
                    "INSERT INTO slots(slot_id,dept,dept_code,seq,kind,user_id,created_at,origin_slot_id) VALUES(?,?,?,?,?,?,?,?)",
                    (mod.desk_id_for(uid), dname, code, seq, "active", uid, ts, ""),
                )
                seq += 1
            for i in (1, 2):
                sid = "%s-R%d" % (code, i)
                c.execute(
                    "INSERT INTO slots(slot_id,dept,dept_code,seq,kind,user_id,created_at,origin_slot_id) VALUES(?,?,?,?,?,?,?,?)",
                    (sid, dname, code, seq, "reserved", "", ts, sid),
                )
                seq += 1

    for u in c.execute("SELECT id FROM users WHERE is_boss=0").fetchall():
        uid = u["id"]
        cid = "boss:" + uid
        if not c.execute("SELECT 1 FROM dm_conversations WHERE conv_id=?", (cid,)).fetchone():
            last = c.execute("SELECT MAX(created_at) FROM dm_messages WHERE emp_id=?", (uid,)).fetchone()[0] or ""
            c.execute(
                "INSERT INTO dm_conversations(conv_id,type,user_a,user_b,created_at,last_at) VALUES(?,?,?,?,?,?)",
                (cid, "boss", "boss", uid, _iso(), last),
            )
    c.execute("UPDATE dm_messages SET conv_id='boss:' || emp_id WHERE (conv_id IS NULL OR conv_id='') AND emp_id!=''")

# ============================================================
# 通用查询函数
# ============================================================
def _people_slots_rows(c, partners_only=True, active_only=True):
    where = "u.is_boss=0" if partners_only else "1=1"
    cond = "COALESCE(u.status,'active')!='left'" if active_only else "1=1"
    sql = (
        "SELECT u.*, s.slot_id AS slot_id, s.seq AS slot_seq, s.dept_code AS slot_dept_code "
        "FROM users u LEFT JOIN slots s ON s.user_id=u.id AND s.kind IN ('active','boss') "
        "WHERE %s AND %s ORDER BY CASE COALESCE(s.dept_code,'') WHEN 'ZJ' THEN 0 WHEN 'ZN' THEN 1 "
        "WHEN 'CY' THEN 2 WHEN 'JS' THEN 3 ELSE 9 END, COALESCE(s.seq,99), u.rowid" % (where, cond)
    )
    return c.execute(sql).fetchall()


def user_ext(r):
    rk = r.keys()
    return {
        "id": r["id"], "name": r["name"], "alias": r["alias"], "role": r["role"],
        "dept": r["dept"], "dept_code": _dept_code_of(r["dept"]), "color": r["color"],
        "is_boss": bool(r["is_boss"]), "state": _state(r),
    }


def _active_partners(c):
    return _people_slots_rows(c, partners_only=True, active_only=True)


def _slots_all(c):
    rows = c.execute("SELECT * FROM slots").fetchall()
    order = {code: i for i, (_, code) in enumerate(DEPT_ORDER)}
    rows = sorted(rows, key=lambda r: (order.get(r["dept_code"], 9), r["seq"] or 0, r["slot_id"]))
    return [{
        "slot_id": r["slot_id"], "dept": r["dept"], "dept_code": r["dept_code"],
        "kind": r["kind"], "user_id": r["user_id"] or "", "seq": r["seq"],
    } for r in rows]


def _seat_counts(c):
    rows = c.execute("SELECT kind FROM slots").fetchall()
    kinds = [r["kind"] for r in rows]
    partners = c.execute("SELECT COUNT(*) FROM users WHERE is_boss=0 AND COALESCE(status,'active')!='left'").fetchone()[0]
    return {
        "active_total": kinds.count("active") + kinds.count("boss"),
        "partners": partners,
        "reserved": kinds.count("reserved"),
        "slots_total": len(kinds),
    }


def office_extras(mod, c):
    sl = _slots_all(c)
    sc = _seat_counts(c)
    return {"slots": sl, "reserved_count": sc["reserved"], "seat_counts": sc}


def office_desks(mod, c):
    rows = _active_partners(c)
    by_dept = {}
    for r in rows:
        by_dept.setdefault(r["dept"], []).append(r)
    desks = []
    for dname, code in DEPT_ORDER:
        items = []
        for u in by_dept.get(dname, []):
            st = c.execute("SELECT * FROM status WHERE user_id=?", (u["id"],)).fetchone()
            items.append({"user": mod.user_public(u), "status": mod.status_info(st)})
        desks.append({"dept": dname, "items": items})
    return desks


def _next_r_number(c, dept_code):
    mx = 0
    pat = re.compile(r"^" + re.escape(dept_code) + r"-R(\d+)$")
    for r in c.execute("SELECT slot_id, origin_slot_id FROM slots WHERE dept_code=?", (dept_code,)).fetchall():
        for val in (r["slot_id"], r["origin_slot_id"]):
            m = pat.match(val or "")
            if m:
                mx = max(mx, int(m.group(1)))
    return mx + 1


# ============================================================
# /api/people
# ============================================================
def people_get(h, mod):
    with mod.LOCK:
        c = mod.conn()
        try:
            rows = _people_slots_rows(c, partners_only=False, active_only=True)
            people = [{
                "id": r["id"], "name": r["name"], "alias": r["alias"], "role": r["role"],
                "dept": r["dept"], "dept_code": _dept_code_of(r["dept"]), "color": r["color"],
                "is_boss": bool(r["is_boss"]), "state": _state(r),
            } for r in rows]
            return h._send_json(200, {"people": people})
        finally:
            c.close()


# ============================================================
# R-307 工位与人员
# ============================================================
def _dept_summary(c, dname, code):
    slots = c.execute("SELECT * FROM slots WHERE dept_code=? ORDER BY seq, slot_id", (code,)).fetchall()
    active_total = sum(1 for s in slots if s["kind"] in ("active", "boss"))
    partners = sum(1 for s in slots if s["kind"] == "active")
    reserved = sum(1 for s in slots if s["kind"] == "reserved")
    reserved_slots = []
    for s in slots:
        if not (s["origin_slot_id"] or ""):
            continue
        if s["kind"] == "reserved":
            reserved_slots.append({"slot_id": s["slot_id"], "user_id": "", "state": "reserved",
                                   "origin_slot_id": s["origin_slot_id"] or s["slot_id"]})
        elif s["kind"] == "active":
            reserved_slots.append({"slot_id": s["slot_id"], "user_id": s["user_id"] or "", "state": "occupied",
                                   "origin_slot_id": s["origin_slot_id"]})
    return {
        "dept": dname, "dept_code": code, "active": active_total, "partners": partners,
        "reserved": reserved, "capacity": active_total + reserved,
        "includes_boss": code == "ZJ", "reserved_slots": reserved_slots,
    }


def _governor_only(mod, h, c, me, action, target_type="roster", target_id=""):
    if not mod.is_governor(me):
        mod.audit(c, me["id"], action, target_type, target_id, 0, "forbidden")
        c.commit()
        h._send_json(403, {"error": "无权限：仅治理员可管理人员与工位"})
        return False
    return True


def roster_summary(mod, h, c, me):
    if not _governor_only(mod, h, c, me, "roster.read", "roster"):
        return True
    include_off = _q(h, "include_offboarded", "") in ("1", "true", "yes")
    depts = [_dept_summary(c, dname, code) for dname, code in DEPT_ORDER]
    active = []
    for r in _active_partners(c):
        item = user_ext(r)
        item["slot_id"] = r["slot_id"] or ""
        item["hired_at"] = _hired_at(r)
        item["is_boss"] = False
        active.append(item)
    offboarded = []
    if include_off:
        off_rows = {}
        try:
            for o in c.execute("SELECT employee_id, actor, left_at FROM hr_offboards ORDER BY created_at ASC, id ASC").fetchall():
                off_rows[o["employee_id"]] = o
        except Exception:
            off_rows = {}
        for u in c.execute(
            "SELECT * FROM users WHERE is_boss=0 AND status='left' ORDER BY left_at DESC, rowid"
        ).fetchall():
            item = user_ext(u)
            o = off_rows.get(u["id"])
            item["offboarded_at"] = ((o["left_at"] if o else "") or (u["left_at"] if "left_at" in u.keys() else "") or "")
            item["offboarded_by"] = ((o["actor"] if o else "") or "")
            offboarded.append(item)
    return h._send_json(200, {
        "depts": depts, "active": active, "offboarded": offboarded,
        "totals": _seat_counts(c),
    })


def roster_events(mod, h, c, me):
    if not _governor_only(mod, h, c, me, "roster.read", "roster"):
        return True
    um = mod.users_map(c)
    rows = c.execute(
        "SELECT * FROM audit_log WHERE action IN ('roster.hire','roster.offboard','roster.slot_add') "
        "AND success=1 ORDER BY id DESC LIMIT 200"
    ).fetchall()
    events = []
    for r in rows:
        detail = {}
        try:
            obj = json.loads(r["detail"] or "{}")
            if isinstance(obj, dict):
                detail = obj
        except Exception:
            detail = {}
        action = r["action"]
        target_id = r["target_id"] or ""
        if action == "roster.hire":
            tu = um.get(target_id)
            target_name = tu["name"] if tu else ""
            target_id = target_id
        elif action == "roster.offboard":
            tu = um.get(target_id)
            target_name = tu["name"] if tu else ""
        else:
            target_id = detail.get("dept_code") or target_id
            target_name = detail.get("dept") or ""
        actor = um.get(r["actor"])
        events.append({
            "at": r["ts"], "actor_id": r["actor"], "actor_name": actor["name"] if actor else r["actor"],
            "action": action, "target_id": target_id, "target_name": target_name,
            "dept": detail.get("dept", ""), "slot_id": detail.get("slot_id", ""), "result": "成功",
        })
    return h._send_json(200, {"events": events})


def roster_hire(mod, h, c, me, body):
    """R-329 M1 §2.1 收口：新增员工归负责人端「人事」/招员工（M2/M3）；旧治理写入口一律 403＋拒绝审计。"""
    tid = str((body or {}).get("alias", "") or "")[:32]
    mod.audit(c, me["id"], "roster.hire", "user", tid, 0, "forbidden")
    c.commit()
    return h._send_json(403, {"error": "人事变动请到" + _boss_label() + "端「人事」页面办理", "code": "forbidden"})


def roster_offboard(mod, h, c, me, body):
    """R-329 M1 §2.1 收口：办理离职仅在负责人端「人事」（/api/hr/*）；旧治理写入口一律 403＋拒绝审计。"""
    tid = str((body or {}).get("user_id", "") or "")[:32]
    mod.audit(c, me["id"], "roster.offboard", "user", tid, 0, "forbidden")
    c.commit()
    return h._send_json(403, {"error": "人事变动请到" + _boss_label() + "端「人事」页面办理", "code": "forbidden"})


def roster_slots(mod, h, c, me, body):
    """R-329 M1 §2.1 收口：旧治理写接口不再开放（增加预留位归负责人端/M2-M3 入职配置）；一律 403＋拒绝审计。"""
    mod.audit(c, me["id"], "roster.slot_add", "dept", str((body or {}).get("dept_code", "") or "")[:16], 0, "forbidden")
    c.commit()
    return h._send_json(403, {"error": "人事变动请到" + _boss_label() + "端「人事」页面办理", "code": "forbidden"})

# ============================================================
# R-308 / I1 私聊
# ============================================================
def _parse_conv(cid):
    if not isinstance(cid, str):
        return None
    if cid.startswith("boss:"):
        emp = cid[5:]
        if not emp or emp == "boss" or "/" in emp:
            return None
        return ("boss", ["boss", emp])
    if cid.startswith("peer:"):
        rest = cid[5:]
        parts = rest.split("~")
        if len(parts) != 2 or not parts[0] or not parts[1] or parts[0] == parts[1] or "boss" in parts:
            return None
        return ("peer", [parts[0], parts[1]])
    return None


def _conv_peer(a, b):
    if a > b:
        a, b = b, a
    return "peer:%s~%s" % (a, b)


def _ensure_boss_conv(c, emp):
    cid = "boss:" + emp
    if not c.execute("SELECT 1 FROM dm_conversations WHERE conv_id=?", (cid,)).fetchone():
        c.execute(
            "INSERT INTO dm_conversations(conv_id,type,user_a,user_b,created_at,last_at) VALUES(?,?,?,?,?,?)",
            (cid, "boss", "boss", emp, _iso(), ""),
        )
    return cid


def _ensure_peer_conv(c, a, b):
    if a > b:
        a, b = b, a
    cid = "peer:%s~%s" % (a, b)
    if not c.execute("SELECT 1 FROM dm_conversations WHERE conv_id=?", (cid,)).fetchone():
        c.execute(
            "INSERT INTO dm_conversations(conv_id,type,user_a,user_b,created_at,last_at) VALUES(?,?,?,?,?,?)",
            (cid, "peer", a, b, _iso(), ""),
        )
    return cid


def _user_obj(r):
    if not r:
        return None
    return {
        "id": r["id"], "name": r["name"], "alias": r["alias"], "role": r["role"],
        "dept": r["dept"], "color": r["color"], "state": _state(r), "is_boss": bool(r["is_boss"]),
    }


def _participants(c, pids):
    um = mod_placeholder_um = {r["id"]: r for r in c.execute("SELECT * FROM users").fetchall()}
    out = []
    for pid in pids:
        r = um.get(pid)
        if r:
            out.append(_user_obj(r))
        elif pid == "boss":
            out.append({"id": "boss", "name": _boss_label(), "alias": "", "role": "老板", "dept": "—",
                        "color": "#1d2521", "state": "active", "is_boss": True})
        else:
            out.append({"id": pid, "name": pid, "alias": "", "role": "", "dept": "", "color": "#9aa3a0",
                        "state": "offboarded", "is_boss": False})
    return out


def _conv_unread(c, cid, uid):
    if cid.startswith("boss:"):
        emp = cid[5:]
        if uid == "boss":
            return c.execute(
                "SELECT COUNT(*) FROM dm_messages WHERE emp_id=? AND sender_id!='boss' AND read_by_boss=0", (emp,)
            ).fetchone()[0]
        return c.execute(
            "SELECT COUNT(*) FROM dm_messages WHERE emp_id=? AND sender_id='boss' AND read_by_emp=0", (emp,)
        ).fetchone()[0]
    lr = c.execute("SELECT last_read_id FROM dm_reads WHERE conv_id=? AND user_id=?", (cid, uid)).fetchone()
    last = lr["last_read_id"] if lr else 0
    return c.execute(
        "SELECT COUNT(*) FROM dm_messages WHERE conv_id=? AND id>? AND sender_id!=?", (cid, last, uid)
    ).fetchone()[0]


def peer_unread(c, uid):
    total = 0
    for r in c.execute(
        "SELECT conv_id FROM dm_conversations WHERE type='peer' AND (user_a=? OR user_b=?)", (uid, uid)
    ).fetchall():
        total += _conv_unread(c, r["conv_id"], uid)
    return total


def _msg_public(r, ctype, cid):
    if ctype == "boss":
        emp = cid[5:]
        if r["sender_id"] == "boss":
            frm, to = "boss", emp
        else:
            frm, to = emp, "boss"
    else:
        frm, to = r["sender_id"], r["emp_id"]
    # R-324a BX02：dm 消息回执补只读字段 read_by_boss/read_by_emp（与旧 /api/pm/<emp> 对齐；additive）
    return {"id": r["id"], "conv_id": cid, "from": frm, "to": to, "text": r["content"], "at": r["created_at"],
            "read_by_boss": bool(r["read_by_boss"]), "read_by_emp": bool(r["read_by_emp"])}


def _conv_messages(c, ctype, cid):
    if ctype == "boss":
        emp = cid[5:]
        rows = c.execute("SELECT * FROM dm_messages WHERE emp_id=? ORDER BY id ASC", (emp,)).fetchall()
    else:
        rows = c.execute("SELECT * FROM dm_messages WHERE conv_id=? ORDER BY id ASC", (cid,)).fetchall()
    return [_msg_public(r, ctype, cid) for r in rows]


def dm_conversations_list(mod, h, c, me):
    if me["is_boss"]:
        mod.audit(c, me["id"], "dm.read", "dm", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：" + _boss_label() + "请使用收件箱员工间私聊接口"})
    um = mod.users_map(c)
    items = []
    # 负责人置顶
    cid_b = "boss:" + me["id"]
    lb = c.execute("SELECT * FROM dm_messages WHERE emp_id=? ORDER BY id DESC LIMIT 1", (me["id"],)).fetchone()
    items.append({
        "conv_id": cid_b, "type": "boss", "participants": _participants(c, ["boss", me["id"]]),
        "last_text": lb["content"] if lb else "", "last_at": lb["created_at"] if lb else "",
        "unread": _conv_unread(c, cid_b, me["id"]), "has_messages": bool(lb), "readonly": False,
    })
    # 全部在岗同事（含无历史会话）+ 已离职但有历史消息的同事
    peers = []
    order_idx = 0
    active_rows = _active_partners(c)
    for u in active_rows:
        order_idx += 1
        if u["id"] == me["id"]:
            continue
        cid = _conv_peer(me["id"], u["id"])
        last = c.execute("SELECT * FROM dm_messages WHERE conv_id=? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        a, b = sorted([me["id"], u["id"]])
        peers.append({
            "conv_id": cid, "type": "peer", "participants": _participants(c, [a, b]),
            "last_text": last["content"] if last else "", "last_at": last["created_at"] if last else "",
            "unread": _conv_unread(c, cid, me["id"]), "has_messages": bool(last), "readonly": False,
            "_ord": order_idx,
        })
    for cv in c.execute(
        "SELECT * FROM dm_conversations WHERE type='peer' AND (user_a=? OR user_b=?)", (me["id"], me["id"])
    ).fetchall():
        other = cv["user_b"] if cv["user_a"] == me["id"] else cv["user_a"]
        ou = um.get(other)
        if not ou or _state(ou) != "offboarded":
            continue
        last = c.execute("SELECT * FROM dm_messages WHERE conv_id=? ORDER BY id DESC LIMIT 1", (cv["conv_id"],)).fetchone()
        if not last:
            continue
        a, b = sorted([me["id"], other])
        peers.append({
            "conv_id": cv["conv_id"], "type": "peer", "participants": _participants(c, [a, b]),
            "last_text": last["content"], "last_at": last["created_at"],
            "unread": 0, "has_messages": True, "readonly": True, "_ord": 999 + order_idx,
        })
    peers.sort(key=lambda x: (0 if x["unread"] > 0 else 1, 0 if not x["readonly"] else 1,
                              mod._neg_ts(x["last_at"]), x["_ord"]))
    for p in peers:
        p.pop("_ord", None)
    items.extend(peers)
    return h._send_json(200, {"conversations": items})


def dm_messages_get(mod, h, c, me, cid):
    info = _parse_conv(cid)
    if not info:
        return h._send_json(404, {"error": "会话不存在"})
    ctype, pids = info
    if me["id"] not in pids:
        mod.audit(c, me["id"], "dm.read", "dm", cid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权访问该会话"})
    um = mod.users_map(c)
    if ctype == "peer":
        if pids[0] not in um or pids[1] not in um:
            return h._send_json(404, {"error": "会话不存在"})
    else:
        if pids[1] not in um:
            return h._send_json(404, {"error": "会话不存在"})
    parts = _participants(c, pids)
    readonly = any(p.get("state") == "offboarded" for p in parts)
    msgs = _conv_messages(c, ctype, cid)
    return h._send_json(200, {"conv_id": cid, "type": ctype, "participants": parts,
                              "messages": msgs, "readonly": readonly})


def dm_send(mod, h, c, me, body):
    to = str(body.get("to", "")).strip()
    text = str(body.get("text", "")).strip()
    if not to:
        return h._send_json(400, {"error": "请选择接收人"})
    if not text:
        return h._send_json(400, {"error": "请先写点内容"})
    if len(text) > mod.MAX_TEXT:
        return h._send_json(400, {"error": "内容过长（不超过 %d 字）" % mod.MAX_TEXT})
    if to == me["id"]:
        return h._send_json(400, {"error": "不能给自己发消息"})
    um = mod.users_map(c)
    target = um.get(to)
    if not target:
        return h._send_json(400, {"error": "接收人不存在"})
    if _state(target) != "active":
        return h._send_json(400, {"error": "该同事已离职，无法发送消息"})
    ts = _iso()
    if me["is_boss"] or to == "boss":
        if me["is_boss"]:
            if to == "boss" or target["is_boss"]:
                return h._send_json(400, {"error": "不能给自己发消息"})
            emp, sender, rb, re_ = to, "boss", 1, 0
        else:
            emp, sender, rb, re_ = me["id"], me["id"], 0, 1
        cid = _ensure_boss_conv(c, emp)
        cur = c.execute(
            "INSERT INTO dm_messages(emp_id,sender_id,content,created_at,read_by_boss,read_by_emp,conv_id) "
            "VALUES(?,?,?,?,?,?,?)", (emp, sender, text, ts, rb, re_, cid),
        )
        frm, tto = ("boss", emp) if sender == "boss" else (emp, "boss")
    else:
        a, b = sorted([me["id"], to])
        cid = _ensure_peer_conv(c, a, b)
        cur = c.execute(
            "INSERT INTO dm_messages(emp_id,sender_id,content,created_at,read_by_boss,read_by_emp,conv_id) "
            "VALUES(?,?,?,?,?,?,?)", (to, me["id"], text, ts, 0, 0, cid),
        )
        frm, tto = me["id"], to
        rb, re_ = 0, 0
    c.execute("UPDATE dm_conversations SET last_at=? WHERE conv_id=?", (ts, cid))
    mod.audit(c, me["id"], "dm.send", "dm", cid, 1, _j({"conv_id": cid, "to": to, "len": len(text), "result": "ok"}))
    c.commit()
    msg = {"id": cur.lastrowid, "conv_id": cid, "from": frm, "to": tto, "text": text, "at": ts,
           "read_by_boss": bool(rb), "read_by_emp": bool(re_)}
    return h._send_json(200, {"ok": True, "message": msg})


def dm_read(mod, h, c, me, cid):
    info = _parse_conv(cid)
    if not info:
        return h._send_json(404, {"error": "会话不存在"})
    ctype, pids = info
    if me["id"] not in pids:
        mod.audit(c, me["id"], "dm.read", "dm", cid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权访问该会话"})
    if ctype == "boss":
        emp = pids[1]
        cid = _ensure_boss_conv(c, emp)
        if me["is_boss"]:
            c.execute("UPDATE dm_messages SET read_by_boss=1 WHERE emp_id=? AND sender_id!='boss' AND read_by_boss=0", (emp,))
        else:
            c.execute("UPDATE dm_messages SET read_by_emp=1 WHERE emp_id=? AND sender_id='boss' AND read_by_emp=0", (emp,))
    else:
        cid = _ensure_peer_conv(c, pids[0], pids[1])
        mx = c.execute("SELECT COALESCE(MAX(id),0) FROM dm_messages WHERE conv_id=?", (cid,)).fetchone()[0]
        c.execute(
            "INSERT INTO dm_reads(conv_id,user_id,last_read_id) VALUES(?,?,?) "
            "ON CONFLICT(conv_id,user_id) DO UPDATE SET last_read_id=excluded.last_read_id",
            (cid, me["id"], mx),
        )
    mod.audit(c, me["id"], "dm.read", "dm", cid, 1, _j({"conv_id": cid, "result": "ok"}))
    c.commit()
    return h._send_json(200, {"ok": True, "conv_id": cid, "unread": 0})


def _conv_brief(c, row):
    cid = row["conv_id"]
    info = _parse_conv(cid)
    if not info:
        return None
    ctype, pids = info
    last = c.execute("SELECT * FROM dm_messages WHERE conv_id=? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
    n = c.execute("SELECT COUNT(*) FROM dm_messages WHERE conv_id=?", (cid,)).fetchone()[0]
    return {
        "conv_id": cid, "type": ctype, "participants": _participants(c, pids),
        "last_text": last["content"] if last else "", "last_at": last["created_at"] if last else "",
        "message_count": n, "readonly": True,
    }


def boss_dm_peer_list(mod, h, c, me):
    if not me["is_boss"]:
        mod.audit(c, me["id"], "dm.read", "dm", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "可查看员工间私聊"})
    items = []
    for cv in c.execute("SELECT * FROM dm_conversations WHERE type='peer' ORDER BY last_at DESC, created_at DESC").fetchall():
        item = _conv_brief(c, cv)
        if item and item["message_count"] > 0:
            items.append(item)
    return h._send_json(200, {"conversations": items})


def boss_dm_peer_messages(mod, h, c, me, cid):
    if not me["is_boss"]:
        mod.audit(c, me["id"], "dm.read", "dm", cid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "可查看员工间私聊"})
    info = _parse_conv(cid)
    if not info or info[0] != "peer":
        return h._send_json(404, {"error": "会话不存在"})
    if not c.execute("SELECT 1 FROM dm_conversations WHERE conv_id=? AND type='peer'", (cid,)).fetchone():
        return h._send_json(404, {"error": "会话不存在"})
    return h._send_json(200, {
        "conv_id": cid, "type": "peer", "participants": _participants(c, info[1]),
        "messages": _conv_messages(c, "peer", cid), "readonly": True,
    })


def gov_dm_list(mod, h, c, me):
    if not mod.is_governor(me):
        mod.audit(c, me["id"], "governance.view_dm", "dm", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅群聊治理负责人可查看"})
    user_filter = _q(h, "user", "").strip()
    items = []
    for cv in c.execute("SELECT * FROM dm_conversations ORDER BY last_at DESC, created_at DESC").fetchall():
        item = _conv_brief(c, cv)
        if not item or item["message_count"] <= 0:
            continue
        if user_filter and user_filter not in [p["id"] for p in item["participants"]]:
            continue
        items.append(item)
    mod.audit(c, me["id"], "governance.view_dm", "dm", user_filter, 1, _j({"user": user_filter, "result": "ok"}))
    c.commit()
    return h._send_json(200, {"conversations": items, "filter": {"user": user_filter}})


def gov_dm_messages(mod, h, c, me, cid):
    if not mod.is_governor(me):
        mod.audit(c, me["id"], "governance.view_dm", "dm", cid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅群聊治理负责人可查看"})
    info = _parse_conv(cid)
    if not info:
        return h._send_json(404, {"error": "会话不存在"})
    ctype, pids = info
    if not c.execute("SELECT 1 FROM dm_conversations WHERE conv_id=?", (cid,)).fetchone():
        return h._send_json(404, {"error": "会话不存在"})
    mod.audit(c, me["id"], "governance.view_dm", "dm", cid, 1, _j({"conv_id": cid, "result": "ok"}))
    c.commit()
    return h._send_json(200, {
        "conv_id": cid, "type": ctype, "participants": _participants(c, pids),
        "messages": _conv_messages(c, ctype, cid), "readonly": True,
    })


# ============================================================
# R-308 / I3 周报
# ============================================================
def _monday(d):
    return d - timedelta(days=d.weekday())


def _week_bounds(ws):
    ws = (ws or "").strip()
    if not ws:
        d = _monday(_now().date())
    else:
        try:
            d = datetime.strptime(ws, "%Y-%m-%d").date()
        except ValueError:
            return None
        d = _monday(d)
    return d.isoformat(), (d + timedelta(days=6)).isoformat()


def _cur_week_start():
    return _monday(_now().date()).isoformat()


def _wr_public(r):
    return {
        "id": r["id"], "user_id": r["user_id"], "week_start": r["week_start"], "week_end": r["week_end"],
        "task": r["task"] or "", "why": r["why"] or "", "problem": r["problem"] or "",
        "result": r["result"] or "", "state": r["state"], "submitted_at": r["submitted_at"] or "",
        "updated_at": r["updated_at"] or "",
    }


def weekly_me(mod, h, c, me):
    if me["is_boss"]:
        return h._send_json(403, {"error": _boss_label() + "不填写周报"})
    bounds = _week_bounds(_q(h, "week_start", ""))
    if not bounds:
        return h._send_json(400, {"error": "周次格式应为 YYYY-MM-DD"})
    start, end = bounds
    row = c.execute("SELECT * FROM weekly_reports WHERE user_id=? AND week_start=?", (me["id"], start)).fetchone()
    hist = c.execute("SELECT * FROM weekly_reports WHERE user_id=? ORDER BY week_start DESC", (me["id"],)).fetchall()
    resp = {
        "week_start": start, "week_end": end, "current_week_start": _cur_week_start(),
        "id": row["id"] if row else "", "state": row["state"] if row else "draft",
        "submitted_at": (row["submitted_at"] or "") if row else "",
        "updated_at": (row["updated_at"] or "") if row else "",
        "task": (row["task"] or "") if row else "", "why": (row["why"] or "") if row else "",
        "problem": (row["problem"] or "") if row else "", "result": (row["result"] or "") if row else "",
        "history": [_wr_public(x) for x in hist],
    }
    return h._send_json(200, resp)


def weekly_draft(mod, h, c, me, body):
    if me["is_boss"]:
        mod.audit(c, me["id"], "weekly.draft", "weekly", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": _boss_label() + "不填写周报"})
    bounds = _week_bounds(str(body.get("week_start", "")))
    if not bounds:
        return h._send_json(400, {"error": "周次格式应为 YYYY-MM-DD"})
    start, end = bounds
    vals = {}
    for key, label in WEEK_FIELDS:
        val = body.get(key, "")
        if val is None:
            val = ""
        if not isinstance(val, str):
            return h._send_json(400, {"error": "%s 必须是文本" % label})
        val = val.strip()
        if len(val) > 500:
            return h._send_json(400, {"error": "%s过长（不超过 500 字）" % label})
        vals[key] = val
    row = c.execute("SELECT * FROM weekly_reports WHERE user_id=? AND week_start=?", (me["id"], start)).fetchone()
    if row and row["state"] == "submitted":
        return h._send_json(400, {"error": "本周周报已提交，不能修改"})
    ts = _iso()
    if row:
        rid = row["id"]
        c.execute(
            "UPDATE weekly_reports SET task=?, why=?, problem=?, result=?, updated_at=? WHERE id=?",
            (vals["task"], vals["why"], vals["problem"], vals["result"], ts, rid),
        )
    else:
        rid = "wk_" + uuid.uuid4().hex[:10]
        c.execute(
            "INSERT INTO weekly_reports(id,user_id,week_start,week_end,task,why,problem,result,state,submitted_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (rid, me["id"], start, end, vals["task"], vals["why"], vals["problem"], vals["result"], "draft", "", ts),
        )
    mod.audit(c, me["id"], "weekly.draft", "weekly", rid, 1, _j({"week_start": start, "result": "ok"}))
    c.commit()
    fresh = c.execute("SELECT * FROM weekly_reports WHERE id=?", (rid,)).fetchone()
    return h._send_json(200, {"ok": True, "report": _wr_public(fresh)})


def weekly_submit(mod, h, c, me, body):
    if me["is_boss"]:
        mod.audit(c, me["id"], "weekly.submit", "weekly", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": _boss_label() + "不填写周报"})
    if body.get("confirm") is not True:
        return h._send_json(400, {"error": "请确认提交周报"})
    bounds = _week_bounds(str(body.get("week_start", "")))
    if not bounds:
        return h._send_json(400, {"error": "周次格式应为 YYYY-MM-DD"})
    start, end = bounds
    row = c.execute("SELECT * FROM weekly_reports WHERE user_id=? AND week_start=?", (me["id"], start)).fetchone()
    if not row:
        return h._send_json(400, {"error": "请先保存周报草稿"})
    if row["state"] == "submitted":
        return h._send_json(400, {"error": "本周周报已提交，不能重复提交"})
    for key, label in WEEK_FIELDS:
        val = (row[key] or "").strip()
        if not val:
            return h._send_json(400, {"error": "请填写完整的四项内容：%s" % label})
        if len(val) > 500:
            return h._send_json(400, {"error": "%s过长（不超过 500 字）" % label})
    ts = _iso()
    c.execute("UPDATE weekly_reports SET state='submitted', submitted_at=?, updated_at=? WHERE id=?", (ts, ts, row["id"]))
    mod.audit(c, me["id"], "weekly.submit", "weekly", row["id"], 1, _j({"week_start": start, "result": "ok"}))
    c.commit()
    fresh = c.execute("SELECT * FROM weekly_reports WHERE id=?", (row["id"],)).fetchone()
    return h._send_json(200, {"ok": True, "report": _wr_public(fresh)})


def _is_team_viewer(me):
    return bool(me["is_boss"]) or me["id"] == _hrbp_uid()


PERF_GOVERNOR_TARGETS = ("wenning", "yunshu")


def _perf_can_write(mod, me, uid):
    if _is_team_viewer(me):
        return True
    return bool(mod.is_governor(me)) and uid in PERF_GOVERNOR_TARGETS


def weekly_team(mod, h, c, me):
    if not _is_team_viewer(me):
        mod.audit(c, me["id"], "weekly.read", "weekly", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可查看团队周报"})
    bounds = _week_bounds(_q(h, "week_start", ""))
    if not bounds:
        return h._send_json(400, {"error": "周次格式应为 YYYY-MM-DD"})
    start, end = bounds
    emps = _active_partners(c)
    items = []
    submitted = 0
    idx = 0
    for u in emps:
        idx += 1
        row = c.execute("SELECT * FROM weekly_reports WHERE user_id=? AND week_start=?", (u["id"], start)).fetchone()
        rep = None
        read = False
        read_at = ""
        if row and row["state"] == "submitted":
            submitted += 1
            rep = {
                "id": row["id"], "state": "submitted", "submitted_at": row["submitted_at"] or "",
                "updated_at": row["updated_at"] or "", "task": row["task"] or "", "why": row["why"] or "",
                "problem": row["problem"] or "", "result": row["result"] or "",
            }
            rd = c.execute("SELECT * FROM weekly_reads WHERE report_id=? AND reader_id=?",
                           (row["id"], me["id"])).fetchone()
            if rd:
                read = True
                read_at = rd["read_at"] or ""
        items.append({
            "user": {"id": u["id"], "name": u["name"], "alias": u["alias"], "role": u["role"],
                     "dept": u["dept"], "state": _state(u)},
            "report": rep, "read": read, "read_at": read_at,
            "_ord": idx,
        })
    items.sort(key=lambda x: (0, x["_ord"]) if x["report"] is None else (1, mod._neg_ts(x["report"]["submitted_at"])))
    for it in items:
        it.pop("_ord", None)
    total = len(emps)
    unsub = total - submitted
    return h._send_json(200, {
        "week_start": start, "week_end": end, "submitted": submitted, "total": total, "unsubmitted": unsub,
        "summary": {"submitted": submitted, "total": total, "unsubmitted": unsub,
                    "text": "已提交 %d / %d · 未提交 %d" % (submitted, total, unsub)},
        "items": items,
    })


def weekly_read(mod, h, c, me, rid):
    if not _is_team_viewer(me):
        mod.audit(c, me["id"], "weekly.read", "weekly", rid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可查看团队周报"})
    row = c.execute("SELECT * FROM weekly_reports WHERE id=?", (rid,)).fetchone()
    if not row:
        return h._send_json(404, {"error": "周报不存在"})
    ts = _iso()
    c.execute(
        "INSERT INTO weekly_reads(report_id,reader_id,read_at) VALUES(?,?,?) "
        "ON CONFLICT(report_id,reader_id) DO UPDATE SET read_at=excluded.read_at",
        (rid, me["id"], ts),
    )
    mod.audit(c, me["id"], "weekly.read", "weekly", rid, 1, _j({"result": "ok"}))
    c.commit()
    return h._send_json(200, {"ok": True, "read": True, "read_at": ts})


def weekly_user(mod, h, c, me, uid):
    target = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (uid,)).fetchone()
    if not target:
        return h._send_json(404, {"error": "员工不存在"})
    if not (mod.is_governor(me) or me["id"] == uid or me["is_boss"] or me["id"] == _hrbp_uid()):
        mod.audit(c, me["id"], "weekly.read", "weekly", uid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权查看他人周报"})
    rows = c.execute("SELECT * FROM weekly_reports WHERE user_id=? ORDER BY week_start DESC", (uid,)).fetchall()
    return h._send_json(200, {
        "user": user_ext(target),
        "reports": [_wr_public(r) for r in rows],
    })


# ============================================================
# R-308 / I4 OKR
# ============================================================
def _okr_sheet_obj(c, sheet):
    objs = c.execute("SELECT * FROM okrs WHERE sheet_id=? ORDER BY seq, rowid", (sheet["id"],)).fetchall()
    objectives = []
    all_prog = []
    for o in objs:
        krs = c.execute("SELECT * FROM okr_krs WHERE okr_id=? ORDER BY seq, rowid", (o["id"],)).fetchall()
        klist = []
        for k in krs:
            prog = int(k["progress"] or 0)
            all_prog.append(prog)
            klist.append({
                "id": k["id"], "content": k["content"], "progress": prog, "status": k["status"],
                "evidence": k["evidence"] or "", "seq": k["seq"],
            })
        objectives.append({"id": o["id"], "title": o["title"], "seq": o["seq"], "krs": klist})
    overall = 0
    if all_prog:
        overall = int(sum(all_prog) / float(len(all_prog)) + 0.5)
    return {
        "id": sheet["id"], "user_id": sheet["user_id"], "period": sheet["period"], "state": sheet["state"],
        "updated_at": sheet["updated_at"] or "", "submitted_at": sheet["submitted_at"] or "",
        "progress": overall, "objectives": objectives,
    }


def _okr_validate(objectives):
    if not isinstance(objectives, list) or not (1 <= len(objectives) <= 3):
        return None, "OKR 需包含 1–3 个目标 O"
    clean = []
    for o in objectives:
        if not isinstance(o, dict):
            return None, "目标格式不合法"
        title = str(o.get("title", "") or "").strip()
        if not (1 <= len(title) <= 100):
            return None, "目标标题需为 1–100 字"
        krs = o.get("krs")
        if not isinstance(krs, list) or not (1 <= len(krs) <= 4):
            return None, "每个目标需包含 1–4 条 KR"
        kclean = []
        for k in krs:
            if not isinstance(k, dict):
                return None, "KR 格式不合法"
            content = str(k.get("content", "") or "").strip()
            if not (1 <= len(content) <= 150):
                return None, "KR 内容需为 1–150 字"
            prog = k.get("progress", 0)
            if isinstance(prog, bool) or not isinstance(prog, int) or not (0 <= prog <= 100):
                return None, "KR 进度需为 0–100 的整数"
            status = str(k.get("status", "正常") or "正常").strip()
            if status not in OKR_STATUS:
                return None, "KR 状态需为 正常、有风险 或 延期"
            ev = k.get("evidence", "")
            if ev is None:
                ev = ""
            if not isinstance(ev, str):
                return None, "KR 证据说明需为文本"
            ev = ev.strip()
            if len(ev) > 200:
                return None, "KR 证据说明不超过 200 字"
            kclean.append({"content": content, "progress": prog, "status": status, "evidence": ev})
        clean.append({"title": title, "krs": kclean})
    return clean, None


def okr_me(mod, h, c, me):
    if me["is_boss"]:
        return h._send_json(403, {"error": _boss_label() + "不填写 OKR"})
    period = _q(h, "period", "").strip() or OKR_PERIODS[0]
    if period not in OKR_PERIODS:
        return h._send_json(400, {"error": "周期不合法"})
    sheet = c.execute("SELECT * FROM okr_sheets WHERE user_id=? AND period=?", (me["id"], period)).fetchone()
    return h._send_json(200, {
        "period": period, "periods": OKR_PERIODS,
        "sheet": _okr_sheet_obj(c, sheet) if sheet else None,
    })


def okr_draft(mod, h, c, me, body):
    if me["is_boss"]:
        mod.audit(c, me["id"], "okr.draft", "okr", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": _boss_label() + "不填写 OKR"})
    period = str(body.get("period", "") or OKR_PERIODS[0]).strip()
    if period not in OKR_PERIODS:
        return h._send_json(400, {"error": "周期不合法"})
    clean, err = _okr_validate(body.get("objectives"))
    if err:
        return h._send_json(400, {"error": err})
    sheet = c.execute("SELECT * FROM okr_sheets WHERE user_id=? AND period=?", (me["id"], period)).fetchone()
    if sheet and sheet["state"] == "submitted":
        return h._send_json(400, {"error": "OKR 已提交，目标与 KR 文案已锁定，只能更新进度"})
    ts = _iso()
    if not sheet:
        sid = "okr_" + uuid.uuid4().hex[:10]
        c.execute(
            "INSERT INTO okr_sheets(id,user_id,period,state,updated_at,submitted_at) VALUES(?,?,?,?,?,?)",
            (sid, me["id"], period, "draft", ts, ""),
        )
    else:
        sid = sheet["id"]
        old_o = [r["id"] for r in c.execute("SELECT id FROM okrs WHERE sheet_id=?", (sid,)).fetchall()]
        for oid in old_o:
            c.execute("DELETE FROM okr_krs WHERE okr_id=?", (oid,))
        c.execute("DELETE FROM okrs WHERE sheet_id=?", (sid,))
        c.execute("UPDATE okr_sheets SET state='draft', updated_at=? WHERE id=?", (ts, sid))
    for oi, o in enumerate(clean, 1):
        oid = "o" + uuid.uuid4().hex[:10]
        c.execute("INSERT INTO okrs(id,sheet_id,title,seq) VALUES(?,?,?,?)", (oid, sid, o["title"], oi))
        for ki, k in enumerate(o["krs"], 1):
            kid = "k" + uuid.uuid4().hex[:10]
            c.execute(
                "INSERT INTO okr_krs(id,okr_id,content,progress,status,evidence,seq) VALUES(?,?,?,?,?,?,?)",
                (kid, oid, k["content"], k["progress"], k["status"], k["evidence"], ki),
            )
    mod.audit(c, me["id"], "okr.draft", "okr", sid, 1, _j({"period": period, "result": "ok"}))
    c.commit()
    fresh = c.execute("SELECT * FROM okr_sheets WHERE id=?", (sid,)).fetchone()
    return h._send_json(200, {"ok": True, "sheet": _okr_sheet_obj(c, fresh)})


def okr_submit(mod, h, c, me, body):
    if me["is_boss"]:
        mod.audit(c, me["id"], "okr.submit", "okr", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": _boss_label() + "不填写 OKR"})
    if body.get("confirm") is not True:
        return h._send_json(400, {"error": "请确认提交 OKR"})
    period = str(body.get("period", "") or OKR_PERIODS[0]).strip()
    if period not in OKR_PERIODS:
        return h._send_json(400, {"error": "周期不合法"})
    sheet = c.execute("SELECT * FROM okr_sheets WHERE user_id=? AND period=?", (me["id"], period)).fetchone()
    if not sheet:
        return h._send_json(400, {"error": "请先保存 OKR 草稿"})
    if sheet["state"] == "submitted":
        return h._send_json(400, {"error": "OKR 已提交，不能重复提交"})
    obj = _okr_sheet_obj(c, sheet)
    if not obj["objectives"] or any(not o["krs"] for o in obj["objectives"]):
        return h._send_json(400, {"error": "请先完善 OKR（至少 1 个目标、每个目标至少 1 条 KR）"})
    ts = _iso()
    c.execute("UPDATE okr_sheets SET state='submitted', submitted_at=?, updated_at=? WHERE id=?", (ts, ts, sheet["id"]))
    mod.audit(c, me["id"], "okr.submit", "okr", sheet["id"], 1, _j({"period": period, "result": "ok"}))
    c.commit()
    fresh = c.execute("SELECT * FROM okr_sheets WHERE id=?", (sheet["id"],)).fetchone()
    return h._send_json(200, {"ok": True, "sheet": _okr_sheet_obj(c, fresh)})


def okr_progress(mod, h, c, me, body):
    if me["is_boss"]:
        mod.audit(c, me["id"], "okr.update", "okr", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": _boss_label() + "不填写 OKR"})
    period = str(body.get("period", "") or OKR_PERIODS[0]).strip()
    if period not in OKR_PERIODS:
        return h._send_json(400, {"error": "周期不合法"})
    sheet = c.execute("SELECT * FROM okr_sheets WHERE user_id=? AND period=?", (me["id"], period)).fetchone()
    if not sheet:
        return h._send_json(400, {"error": "请先提交 OKR 后才能更新进度"})
    if sheet["state"] != "submitted":
        return h._send_json(400, {"error": "请先提交 OKR 后才能更新进度"})
    cur = _okr_sheet_obj(c, sheet)
    provided_o = body.get("objectives")
    if not isinstance(provided_o, list):
        return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
    cur_map = {o["id"]: {k["id"]: k for k in o["krs"]} for o in cur["objectives"]}
    seen_o = {}
    for o in provided_o:
        if not isinstance(o, dict):
            return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
        oid = str(o.get("id", ""))
        if oid not in cur_map or oid in seen_o:
            return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
        krs = o.get("krs")
        if not isinstance(krs, list):
            return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
        seen_k = {}
        for k in krs:
            if not isinstance(k, dict):
                return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
            kid = str(k.get("id", ""))
            if kid not in cur_map[oid] or kid in seen_k:
                return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
            prog = k.get("progress")
            if isinstance(prog, bool) or not isinstance(prog, int) or not (0 <= prog <= 100):
                return h._send_json(400, {"error": "KR 进度需为 0–100 的整数"})
            status = str(k.get("status", "") or "").strip()
            if status not in OKR_STATUS:
                return h._send_json(400, {"error": "KR 状态需为 正常、有风险 或 延期"})
            ev = k.get("evidence", "")
            if ev is None:
                ev = ""
            if not isinstance(ev, str):
                return h._send_json(400, {"error": "KR 证据说明需为文本"})
            ev = ev.strip()
            if len(ev) > 200:
                return h._send_json(400, {"error": "KR 证据说明不超过 200 字"})
            seen_k[kid] = {"progress": prog, "status": status, "evidence": ev}
        if set(seen_k.keys()) != set(cur_map[oid].keys()):
            return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
        seen_o[oid] = seen_k
    if set(seen_o.keys()) != set(cur_map.keys()):
        return h._send_json(400, {"error": "提交后不可新增、删除或修改目标与 KR 文案"})
    for oid, krs in seen_o.items():
        for kid, v in krs.items():
            c.execute("UPDATE okr_krs SET progress=?, status=?, evidence=? WHERE id=? AND okr_id=?",
                      (v["progress"], v["status"], v["evidence"], kid, oid))
    ts = _iso()
    c.execute("UPDATE okr_sheets SET updated_at=? WHERE id=?", (ts, sheet["id"]))
    mod.audit(c, me["id"], "okr.update", "okr", sheet["id"], 1, _j({"period": period, "result": "ok"}))
    c.commit()
    fresh = c.execute("SELECT * FROM okr_sheets WHERE id=?", (sheet["id"],)).fetchone()
    return h._send_json(200, {"ok": True, "sheet": _okr_sheet_obj(c, fresh)})


def _okr_team_payload(mod, c, period, user_filter=""):
    if user_filter:
        rows = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (user_filter,)).fetchall()
    else:
        rows = _active_partners(c)
    items = []
    submitted = 0
    idx = 0
    for u in rows:
        idx += 1
        sheet = c.execute("SELECT * FROM okr_sheets WHERE user_id=? AND period=?", (u["id"], period)).fetchone()
        sobj = None
        is_sub = False
        if sheet and sheet["state"] == "submitted":
            is_sub = True
            submitted += 1
            sobj = _okr_sheet_obj(c, sheet)
        items.append({
            "user": {"id": u["id"], "name": u["name"], "alias": u["alias"], "role": u["role"],
                     "dept": u["dept"], "state": _state(u)},
            "submitted": is_sub, "sheet": sobj, "_ord": idx,
        })
    items.sort(key=lambda x: (0, x["_ord"]) if not x["submitted"] else (1, mod._neg_ts(x["sheet"]["submitted_at"])))
    for it in items:
        it.pop("_ord", None)
    total = len(rows)
    unsub = total - submitted
    return {
        "period": period, "periods": OKR_PERIODS, "submitted": submitted, "total": total,
        "unsubmitted": unsub,
        "summary": {"submitted": submitted, "total": total, "unsubmitted": unsub,
                    "text": "已提交 %d / %d · 未提交 %d" % (submitted, total, unsub)},
        "items": items,
    }


def okr_team(mod, h, c, me):
    if not _is_team_viewer(me):
        mod.audit(c, me["id"], "okr.read", "okr", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可查看团队 OKR"})
    period = _q(h, "period", "").strip() or OKR_PERIODS[0]
    if period not in OKR_PERIODS:
        return h._send_json(400, {"error": "周期不合法"})
    return h._send_json(200, _okr_team_payload(mod, c, period))


def gov_okr(mod, h, c, me):
    if not mod.is_governor(me):
        mod.audit(c, me["id"], "governance.read", "governance", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅群聊治理负责人可查看"})
    period = _q(h, "period", "").strip() or OKR_PERIODS[0]
    if period not in OKR_PERIODS:
        return h._send_json(400, {"error": "周期不合法"})
    user_filter = _q(h, "user", "").strip()
    if user_filter:
        u = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (user_filter,)).fetchone()
        if not u:
            return h._send_json(404, {"error": "员工不存在"})
    return h._send_json(200, _okr_team_payload(mod, c, period, user_filter))


# ============================================================
# R-308 / I5 绩效
# ============================================================
def _perf_periods(c):
    today = _now().date()
    y, m = today.year, today.month
    ps = []
    for _ in range(3):
        ps.append("%04d-%02d" % (y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    for r in c.execute("SELECT DISTINCT period FROM perf_reviews WHERE period!=''").fetchall():
        if r[0] and r[0] not in ps:
            ps.append(r[0])
    ps.sort(reverse=True)
    return ps


def _perf_period_ok(period):
    return bool(re.fullmatch(r"\d{4}-\d{2}", period or ""))


def _perf_review_public(c, row, um=None):
    if um is None:
        um = mod_users_map_placeholder = {r["id"]: r for r in c.execute("SELECT * FROM users").fetchall()}
    rev = um.get(row["reviewer_id"]) if row["reviewer_id"] else None
    return {
        "period": row["period"], "state": row["state"], "grade": row["grade"] or "",
        "comment": row["comment"] or "", "reviewer_id": row["reviewer_id"] or "",
        "reviewer_name": rev["name"] if rev else "", "updated_at": row["updated_at"] or "",
        "confirmed_at": row["confirmed_at"] or "",
    }


def _perf_team_payload(c, period, user_filter=""):
    um = mod_users_map_placeholder = {r["id"]: r for r in c.execute("SELECT * FROM users").fetchall()}
    if user_filter:
        rows = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (user_filter,)).fetchall()
    else:
        rows = _active_partners(c)
    items = []
    for u in rows:
        r = c.execute("SELECT * FROM perf_reviews WHERE user_id=? AND period=?", (u["id"], period)).fetchone()
        rev = um.get(r["reviewer_id"]) if (r and r["reviewer_id"]) else None
        items.append({
            "user": {"id": u["id"], "name": u["name"], "alias": u["alias"], "role": u["role"],
                     "dept": u["dept"], "state": _state(u)},
            "state": r["state"] if r else "none", "grade": (r["grade"] or "") if r else "",
            "reviewer_name": rev["name"] if rev else "",
            "confirmed_at": (r["confirmed_at"] or "") if r else "",
            "updated_at": (r["updated_at"] or "") if r else "",
        })
    return {"period": period, "periods": _perf_periods(c), "items": items}


def perf_team(mod, h, c, me):
    if not _is_team_viewer(me):
        mod.audit(c, me["id"], "perf.read", "perf", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可查看团队绩效"})
    periods = _perf_periods(c)
    period = _q(h, "period", "").strip() or periods[0]
    if not _perf_period_ok(period):
        return h._send_json(400, {"error": "周期格式应为 YYYY-MM"})
    return h._send_json(200, _perf_team_payload(c, period))


def perf_team_detail(mod, h, c, me, uid):
    if not _is_team_viewer(me):
        mod.audit(c, me["id"], "perf.read", "perf", uid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可查看团队绩效"})
    target = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (uid,)).fetchone()
    if not target:
        return h._send_json(404, {"error": "员工不存在"})
    periods = _perf_periods(c)
    period = _q(h, "period", "").strip() or periods[0]
    if not _perf_period_ok(period):
        return h._send_json(400, {"error": "周期格式应为 YYYY-MM"})
    r = c.execute("SELECT * FROM perf_reviews WHERE user_id=? AND period=?", (uid, period)).fetchone()
    resp = {"user": user_ext(target), "period": period, "state": r["state"] if r else "none",
            "grade": (r["grade"] or "") if r else "", "comment": (r["comment"] or "") if r else "",
            "reviewer_id": (r["reviewer_id"] or "") if r else "",
            "reviewer_name": "", "updated_at": (r["updated_at"] or "") if r else "",
            "confirmed_at": (r["confirmed_at"] or "") if r else ""}
    if r and r["reviewer_id"]:
        rev = c.execute("SELECT name FROM users WHERE id=?", (r["reviewer_id"],)).fetchone()
        resp["reviewer_name"] = rev["name"] if rev else ""
    return h._send_json(200, resp)


def perf_draft(mod, h, c, me, body):
    uid = str(body.get("user_id", "")).strip()
    if not _perf_can_write(mod, me, uid):
        mod.audit(c, me["id"], "perf.draft", "perf", uid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可填写绩效评价"})
    period = str(body.get("period", "")).strip() or _perf_periods(c)[0]
    grade = str(body.get("grade", "")).strip().upper()
    comment = body.get("comment", "")
    if comment is None:
        comment = ""
    if not isinstance(comment, str):
        return h._send_json(400, {"error": "评语必须是文本"})
    comment = comment.strip()
    target = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (uid,)).fetchone()
    if not target:
        return h._send_json(404, {"error": "员工不存在"})
    if _state(target) != "active":
        return h._send_json(400, {"error": "员工已离职，不能评价"})
    if not _perf_period_ok(period):
        return h._send_json(400, {"error": "周期格式应为 YYYY-MM"})
    if grade not in PERF_GRADES:
        return h._send_json(400, {"error": "等级需为 A–F"})
    if not (1 <= len(comment) <= 500):
        return h._send_json(400, {"error": "评语需为 1–500 字"})
    row = c.execute("SELECT * FROM perf_reviews WHERE user_id=? AND period=?", (uid, period)).fetchone()
    if row and row["state"] == "confirmed":
        return h._send_json(400, {"error": "已确认的月评不可修改"})
    ts = _iso()
    if row:
        rid = row["id"]
        c.execute(
            "UPDATE perf_reviews SET grade=?, comment=?, reviewer_id=?, state='draft', updated_at=? WHERE id=?",
            (grade, comment, me["id"], ts, rid),
        )
    else:
        rid = "pf_" + uuid.uuid4().hex[:10]
        c.execute(
            "INSERT INTO perf_reviews(id,user_id,period,grade,comment,reviewer_id,state,updated_at,confirmed_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (rid, uid, period, grade, comment, me["id"], "draft", ts, ""),
        )
    mod.audit(c, me["id"], "perf.draft", "perf", "%s:%s" % (uid, period), 1, _j({
        "user_id": uid, "period": period, "grade": grade, "result": "draft",
    }))
    c.commit()
    fresh = c.execute("SELECT * FROM perf_reviews WHERE id=?", (rid,)).fetchone()
    pub = _perf_review_public(c, fresh)
    pub.pop("id", None)
    return h._send_json(200, {"ok": True, "review": pub})


def perf_confirm(mod, h, c, me, body):
    uid = str(body.get("user_id", "")).strip()
    if not _perf_can_write(mod, me, uid):
        mod.audit(c, me["id"], "perf.confirm", "perf", uid, 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅" + _boss_label() + "与HRBP可确认绩效评价"})
    if body.get("confirm") is not True:
        return h._send_json(400, {"error": "请确认发布绩效评价"})
    period = str(body.get("period", "")).strip() or _perf_periods(c)[0]
    if not _perf_period_ok(period):
        return h._send_json(400, {"error": "周期格式应为 YYYY-MM"})
    row = c.execute("SELECT * FROM perf_reviews WHERE user_id=? AND period=?", (uid, period)).fetchone()
    if not row:
        return h._send_json(400, {"error": "请先保存评价草稿"})
    if row["state"] == "confirmed":
        return h._send_json(400, {"error": "已确认的月评不可修改"})
    if not row["grade"] or not (row["comment"] or "").strip():
        return h._send_json(400, {"error": "请先完整填写等级与评语"})
    ts = _iso()
    c.execute("UPDATE perf_reviews SET state='confirmed', confirmed_at=?, updated_at=? WHERE id=?", (ts, ts, row["id"]))
    mod.audit(c, me["id"], "perf.confirm", "perf", "%s:%s" % (uid, period), 1, _j({
        "user_id": uid, "period": period, "grade": row["grade"], "result": "confirmed",
    }))
    c.commit()
    fresh = c.execute("SELECT * FROM perf_reviews WHERE id=?", (row["id"],)).fetchone()
    pub = _perf_review_public(c, fresh)
    pub.pop("id", None)
    return h._send_json(200, {"ok": True, "review": pub})


def perf_me(mod, h, c, me):
    if me["is_boss"]:
        return h._send_json(403, {"error": "无权限"})
    rows = c.execute(
        "SELECT * FROM perf_reviews WHERE user_id=? AND state='confirmed' ORDER BY period DESC", (me["id"],)
    ).fetchall()
    um = mod_users_map_placeholder = {r["id"]: r for r in c.execute("SELECT * FROM users").fetchall()}
    items = []
    for r in rows:
        rev = um.get(r["reviewer_id"]) if r["reviewer_id"] else None
        items.append({
            "period": r["period"], "grade": r["grade"] or "", "comment": r["comment"] or "",
            "reviewer_name": rev["name"] if rev else "", "confirmed_at": r["confirmed_at"] or "",
        })
    return h._send_json(200, {"periods": _perf_periods(c), "items": items})


def gov_perf(mod, h, c, me):
    if not mod.is_governor(me):
        mod.audit(c, me["id"], "governance.read", "governance", "", 0, "forbidden")
        c.commit()
        return h._send_json(403, {"error": "无权限：仅群聊治理负责人可查看"})
    periods = _perf_periods(c)
    period = _q(h, "period", "").strip() or periods[0]
    if not _perf_period_ok(period):
        return h._send_json(400, {"error": "周期格式应为 YYYY-MM"})
    user_filter = _q(h, "user", "").strip()
    if user_filter:
        u = c.execute("SELECT 1 FROM users WHERE id=? AND is_boss=0", (user_filter,)).fetchone()
        if not u:
            return h._send_json(404, {"error": "员工不存在"})
    return h._send_json(200, _perf_team_payload(c, period, user_filter))


# ============================================================
# HTTP 路由分发（由 server.py Handler 调用；调用方已持锁并打开连接 c）
# ============================================================
def handle_get(h, mod, path, c, me):
    try:
        if path == "/api/roster/summary":
            roster_summary(mod, h, c, me)
            return True
        if path == "/api/roster/events":
            roster_events(mod, h, c, me)
            return True
        if path == "/api/dm/conversations":
            dm_conversations_list(mod, h, c, me)
            return True
        m = re.match(r"^/api/dm/conversations/([^/]+)/messages$", path)
        if m:
            dm_messages_get(mod, h, c, me, unquote(m.group(1)))
            return True
        if path == "/api/boss/dm/peer":
            boss_dm_peer_list(mod, h, c, me)
            return True
        m = re.match(r"^/api/boss/dm/peer/([^/]+)/messages$", path)
        if m:
            boss_dm_peer_messages(mod, h, c, me, unquote(m.group(1)))
            return True
        if path == "/api/governance/dm":
            gov_dm_list(mod, h, c, me)
            return True
        m = re.match(r"^/api/governance/dm/([^/]+)/messages$", path)
        if m:
            gov_dm_messages(mod, h, c, me, unquote(m.group(1)))
            return True
        if path == "/api/governance/okr":
            gov_okr(mod, h, c, me)
            return True
        if path == "/api/governance/perf":
            gov_perf(mod, h, c, me)
            return True
        if path == "/api/weekly/me":
            weekly_me(mod, h, c, me)
            return True
        if path == "/api/weekly/team":
            weekly_team(mod, h, c, me)
            return True
        m = re.match(r"^/api/weekly/user/([^/]+)$", path)
        if m:
            weekly_user(mod, h, c, me, unquote(m.group(1)))
            return True
        if path == "/api/okr/me":
            okr_me(mod, h, c, me)
            return True
        if path == "/api/okr/team":
            okr_team(mod, h, c, me)
            return True
        if path == "/api/perf/me":
            perf_me(mod, h, c, me)
            return True
        if path == "/api/perf/team":
            perf_team(mod, h, c, me)
            return True
        m = re.match(r"^/api/perf/team/([^/]+)$", path)
        if m:
            perf_team_detail(mod, h, c, me, unquote(m.group(1)))
            return True
        return False
    except Exception as exc:  # 兜底：不让增量接口异常拖垮连接
        try:
            h._send_json(500, {"error": "服务内部错误：%s" % str(exc)[:120]})
        except Exception:
            pass
        return True


def handle_post(h, mod, path, c, me, body):
    try:
        if path == "/api/roster/hire":
            roster_hire(mod, h, c, me, body)
            return True
        if path == "/api/roster/offboard":
            roster_offboard(mod, h, c, me, body)
            return True
        if path == "/api/roster/slots":
            roster_slots(mod, h, c, me, body)
            return True
        if path == "/api/dm/messages":
            dm_send(mod, h, c, me, body)
            return True
        m = re.match(r"^/api/dm/conversations/([^/]+)/read$", path)
        if m:
            dm_read(mod, h, c, me, unquote(m.group(1)))
            return True
        if path == "/api/weekly/submit":
            weekly_submit(mod, h, c, me, body)
            return True
        m = re.match(r"^/api/weekly/([^/]+)/read$", path)
        if m:
            weekly_read(mod, h, c, me, unquote(m.group(1)))
            return True
        if path == "/api/okr/submit":
            okr_submit(mod, h, c, me, body)
            return True
        if path == "/api/perf/confirm":
            perf_confirm(mod, h, c, me, body)
            return True
        return False
    except Exception as exc:
        try:
            h._send_json(500, {"error": "服务内部错误：%s" % str(exc)[:120]})
        except Exception:
            pass
        return True


def handle_put(h, mod, path):
    body = h._read_json()
    tok, me = h._auth()
    if not me:
        return h._deny_anon(path)
    if getattr(h, "_auth_via", "") == "token":
        return h._send_json(403, {"error": "个人令牌通道不开放该接口", "code": "forbidden"})
    if path not in ("/api/weekly/draft", "/api/okr/draft", "/api/okr/progress", "/api/perf/draft"):
        return h._send_json(404, {"error": "接口不存在"})
    with mod.LOCK:
        c = mod.conn()
        try:
            try:
                if path == "/api/weekly/draft":
                    return weekly_draft(mod, h, c, me, body)
                if path == "/api/okr/draft":
                    return okr_draft(mod, h, c, me, body)
                if path == "/api/okr/progress":
                    return okr_progress(mod, h, c, me, body)
                if path == "/api/perf/draft":
                    return perf_draft(mod, h, c, me, body)
                return h._send_json(404, {"error": "接口不存在"})
            except Exception as exc:
                return h._send_json(500, {"error": "服务内部错误：%s" % str(exc)[:120]})
        finally:
            c.close()
