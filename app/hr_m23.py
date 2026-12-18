# -*- coding: utf-8 -*-
"""R-329 M2/M3 ＋ R-314 后端最小闭环：招员工配置单（REST，仅 boss）＋ HRBP 回执与入职同步（5 个 hr_* MCP 工具）＋ 临时员工名额/审批链。

契约：R-329 M2/M3＋R-314 最小接口契约 P0（v1.0）
- 只通过 bind(server 命名空间) 取用 server.py 既有工具（audit/iso/issue_mcp_token/boss_label 等），不复制权限/审计实现；
- 所有函数返回 (http_code, obj)，由 server.py Handler 负责发送；
- 审计只记元数据；令牌明文只写新伙伴私有凭据目录文件，不入日志/审计/回执。
"""
import json
import os
import random
import re
import time
import zlib
from datetime import datetime, timedelta

_S = None

HR_STATES = ("草稿", "待HRBP配置", "配置中", "培训中", "待入职确认", "已入职", "退回补正", "已取消")
HR_PENDING_STATES = ("待HRBP配置", "配置中", "培训中", "退回补正")
HR_SETUP_RESULTS = ("配置中", "退回补正", "配置完成待培训")
HR_TRAIN_RESULTS = ("培训通过", "培训不通过")
HR_ALL_RESULTS = ("配置中", "退回补正", "配置完成待培训", "培训通过", "培训不通过")
HR_TEMP_LIMIT = 3
HR_TOOL_NAMES = ("hr_list_requests", "hr_get_request", "hr_submit_setup", "hr_confirm_training",
                 "hr_submit_offboard_receipt")
HR_TOOL_ACTIONS = {
    "hr_list_requests": "hr.request.read",
    "hr_get_request": "hr.request.read",
    "hr_submit_setup": "hr.setup.submit",
    "hr_confirm_training": "hr.training.confirm",
    "hr_submit_offboard_receipt": "hr.offboard.receipt",
}
_SELF_REPORT_KEYS = {"user_id", "receipt_by", "actor", "role", "is_boss", "owner_id", "emp_id",
                     "cindy_status", "cindy_disabled_at", "sender_id"}
HR_TOOL_ALLOWED = {
    "hr_list_requests": {"type", "status"},
    "hr_get_request": {"id"},
    "hr_submit_setup": {"hire_id", "result", "config_version", "accepted_at", "receipt_at", "cindy",
                        "model_permission_result", "skills", "training", "avatar_compliant",
                        "seat_actual", "start_date", "diff_note", "return_reason", "notes"},
    "hr_confirm_training": {"hire_id", "result", "training", "receipt_at", "return_reason", "notes",
                            "avatar_compliant"},
    "hr_submit_offboard_receipt": {"offboard_id", "receipt_at", "actions", "cindy", "receipt_no",
                                   "notes", "result"},
}
_POSITION_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9 +\-/]{2,30}$")
_ROLE_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9 +\-/]{1,30}$")
_NAME_RE = re.compile(r"^[\u4e00-\u9fff]{1,12}$")
_ALIAS_RE = re.compile(r"^[A-Za-z]{2,16}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TRAINING_PLAN = ["公司规则", "数据与隐私告知", "凭据保密卡", "协作与汇报规范", "平台使用", "岗位 Skill", "考核"]
_NAME_POOL = ["林小满", "周予安", "陈知夏", "许嘉木", "苏念", "沈一诺", "顾清和", "陆星野", "叶初", "唐可",
              "江予", "程知远", "宋宜", "韩序", "温言", "白砚", "乔安", "夏予", "秦朗", "方也"]
_ALIAS_POOL = ["Mia", "Leo", "Ivy", "Oscar", "Luna", "Evan", "Nora", "Finn", "Cora", "Milo",
               "Ruby", "Sean", "Tess", "Kyle", "Juno", "Rex", "Vera", "Dean", "Lena", "Cole"]
_COLORS = ["#6C8AE4", "#E48A6C", "#6CC7A1", "#C77DE0", "#E0B44C", "#5FB4D9", "#E07A9B", "#8FA85B"]


def bind(ns):
    global _S
    _S = ns


def _ns(key, default=None):
    return _S.get(key, default) if isinstance(_S, dict) else getattr(_S, key, default)


def _now():
    return _ns("iso")()


def _today():
    return _ns("today_day")()


def _boss():
    return _ns("boss_label")()


def _hrbp_uid():
    """HRBP 账号 uid：优先配置 hr.hrbp_user_id；否则取名册中 role 含 HRBP 的成员；都没有返回 ''（不写死具体账号）。"""
    cfg = _ns("_LOADED_CONFIG", {}) or {}
    hr = cfg.get("hr") or {}
    uid = str(hr.get("hrbp_user_id") or "").strip()
    if uid:
        return uid
    for m in (cfg.get("members") or []):
        if isinstance(m, dict) and "HRBP" in str(m.get("role") or "").upper():
            return str(m.get("id") or "")
    return ""


def _hrbp_id():
    return _hrbp_uid()


def _audit(c, actor, action, ttype, tid, success, detail=""):
    _ns("audit")(c, actor, action, ttype, tid, success, detail)


def is_tool(name):
    return name in HR_TOOL_NAMES


def tool_action(name):
    return HR_TOOL_ACTIONS.get(name, "mcp.read")


def tool_allowed(name):
    return set(HR_TOOL_ALLOWED.get(name, set())) | set(_SELF_REPORT_KEYS)


# ---------------- 迁移（幂等只做加法，init_db 末尾调用） ----------------
def migrate(c):
    c.execute(
        "CREATE TABLE IF NOT EXISTS hr_requests("
        "id TEXT PRIMARY KEY, config_version INTEGER DEFAULT 1, state TEXT DEFAULT '草稿', "
        "position TEXT DEFAULT '', gender TEXT DEFAULT '', employee_type TEXT DEFAULT 'formal', "
        "payload_json TEXT DEFAULT '{}', dedupe_json TEXT DEFAULT '{}', generation_json TEXT DEFAULT '{}', "
        "created_by TEXT DEFAULT 'boss', created_at TEXT DEFAULT '', updated_at TEXT DEFAULT '', "
        "confirmed_at TEXT DEFAULT '', confirmed_by TEXT DEFAULT '', return_reason TEXT DEFAULT '', "
        "cancel_reason TEXT DEFAULT '', canceled_at TEXT DEFAULT '', assigned_hrbp TEXT DEFAULT '', "
        "hired_at TEXT DEFAULT '')")
    c.execute(
        "CREATE TABLE IF NOT EXISTS hr_hire_receipts("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, hire_id TEXT NOT NULL, version INTEGER NOT NULL, "
        "receipt_at TEXT DEFAULT '', receipt_by TEXT DEFAULT '', result TEXT DEFAULT '', "
        "payload_json TEXT DEFAULT '{}', created_at TEXT DEFAULT '', UNIQUE(hire_id, version))")
    off_cols = [r[1] for r in c.execute("PRAGMA table_info(hr_offboards)").fetchall()]
    if "assigned_hrbp" not in off_cols:
        c.execute("ALTER TABLE hr_offboards ADD COLUMN assigned_hrbp TEXT DEFAULT ''")
    _hu = _hrbp_uid()
    if _hu:
        c.execute("UPDATE hr_offboards SET assigned_hrbp=? WHERE assigned_hrbp IS NULL OR assigned_hrbp=''", (_hu,))
    else:
        c.execute("UPDATE hr_offboards SET assigned_hrbp='' WHERE assigned_hrbp IS NULL")
    ucols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
    for col, ddl in (("gender", "TEXT DEFAULT ''"), ("hire_id", "TEXT DEFAULT ''"),
                     ("token_status", "TEXT DEFAULT ''")):
        if col not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))


# ---------------- 小工具 ----------------
def _s(v):
    return v.strip() if isinstance(v, str) else ""


def _obj(v):
    return v if isinstance(v, dict) else {}


def _list(v):
    return v if isinstance(v, list) else []


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _loads(txt, default):
    try:
        v = json.loads(txt or "")
        return v if isinstance(v, type(default)) else default
    except Exception:
        return default


def _dept_names():
    depts = _ns("DEPTS", []) or []
    return [d[0] for d in depts]


def _fe(field, message):
    return {"field": field, "message": message}


def _cindy_profiles():
    try:
        path, _src = _ns("_resolve_cindy_db")()
        if not path:
            return None
        profs = _ns("_read_cindy_profiles")(path)
        if profs is None:
            return None
        return [str(dn or "") for _bid, dn in profs if dn]
    except Exception:
        return None


def _cindy_dedupe_scope():
    profs = _cindy_profiles()
    if profs is None:
        return {"scope": "platform", "sources": ["platform_active", "platform_history", "requests"],
                "warning": "Cindy 名册暂不可用，本次仅比对平台内数据"}
    return {"scope": "platform+cindy", "sources": ["platform_active", "platform_history", "requests", "cindy"],
            "warning": ""}


def _used_identities(c, exclude_id=""):
    names, aliases = set(), set()
    for r in c.execute("SELECT name, alias FROM users WHERE is_boss=0").fetchall():
        if r["name"]:
            names.add(r["name"])
        if r["alias"]:
            aliases.add(str(r["alias"]).lower())
    for r in c.execute("SELECT id, payload_json FROM hr_requests WHERE state!='已取消'").fetchall():
        if exclude_id and r["id"] == exclude_id:
            continue
        cfg = _loads(r["payload_json"], {})
        for p in _list(cfg.get("people")):
            if isinstance(p, dict):
                if isinstance(p.get("name"), str) and p["name"].strip():
                    names.add(p["name"].strip())
                if isinstance(p.get("alias"), str) and p["alias"].strip():
                    aliases.add(p["alias"].strip().lower())
    return names, aliases


def _cindy_dup(c_names, c_aliases, cindy_names):
    hits = []
    for dn in (cindy_names or []):
        for nm in c_names:
            if nm and nm in dn:
                hits.append("name:%s" % nm)
        low = dn.lower()
        for al in c_aliases:
            if al and re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(al.lower()), low):
                hits.append("alias:%s" % al)
    return hits


# ---------------- 临时员工名额（≤3：单项目≤3 且公司合计≤3） ----------------
def _temp_quota_snapshot(c, req_id=""):
    """名额快照（钉死口径）：公司合计＝在岗 temp 用户（employee_type='temp' 且 status!='left'）；其它未入职配置单不计；本单人选在 _temp_quota_check 中按「含本次待入职」追加。"""
    company = 0
    projects = {}
    rows = c.execute(
        "SELECT temp_project FROM users WHERE COALESCE(employee_type,'formal')='temp' "
        "AND COALESCE(status,'active')!='left'").fetchall()
    for r in rows:
        company += 1
        p = (r["temp_project"] or "").strip()
        if p:
            projects[p] = projects.get(p, 0) + 1
    return company, projects


def _temp_quota_check(c, cfg, req_id=""):
    company, projects = _temp_quota_snapshot(c, req_id)
    own_projects = {}
    for p in _list(cfg.get("people")):
        company += 1
        proj = _s(_obj(_obj(p).get("temp")).get("project"))
        if proj:
            projects[proj] = projects.get(proj, 0) + 1
            own_projects[proj] = own_projects.get(proj, 0) + 1
    exceeded = company > HR_TEMP_LIMIT or any(v > HR_TEMP_LIMIT for v in projects.values())
    project = next(iter(own_projects), "")
    cap = {"company_used": company, "company_limit": HR_TEMP_LIMIT, "project": project,
           "project_used": projects.get(project, 0) if project else 0, "project_limit": HR_TEMP_LIMIT,
           "projects": projects}
    return exceeded, cap


# ---------------- 方案校验/规范化 ----------------
def _normalize_chain(raw):
    nodes = _ns("HR_TEMP_NODES") or temp_nodes(_boss())
    out = []
    by_no = {}
    for n in _list(raw):
        if isinstance(n, dict) and _is_int(n.get("no")) and 1 <= n["no"] <= 4:
            by_no[n["no"]] = n
    for i, label in enumerate(nodes, 1):
        src = by_no.get(i, {})
        st = src.get("state") if src.get("state") in ("待办", "已完成", "退回") else "待办"
        out.append({"no": i, "node": label, "state": st, "at": _s(src.get("at"))[:40],
                    "by": _s(src.get("by"))[:40], "note": _s(src.get("note"))[:200]})
    return out


def validate_config(cfg):
    """校验并规范化方案快照；返回 (normalized_cfg, fields)。不抛异常。"""
    fields = []
    if not isinstance(cfg, dict):
        return None, [_fe("config", "config 必须是对象")]
    out = dict(cfg)
    pos = _s(cfg.get("position"))
    if not _POSITION_RE.match(pos):
        fields.append(_fe("position", "职位必填，2–30 字，仅中文、字母、数字、空格与 + - /（不含 ·）"))
    gender = cfg.get("gender")
    if gender not in ("男", "女"):
        fields.append(_fe("gender", "性别只能是 男 或 女"))
    et = cfg.get("employee_type", "formal") or "formal"
    if et not in ("formal", "temp"):
        fields.append(_fe("employee_type", "employee_type 只能是 formal 或 temp"))
        et = "formal"
    out["position"] = pos
    out["gender"] = gender if gender in ("男", "女") else ""
    out["employee_type"] = et
    people = cfg.get("people")
    if not isinstance(people, list) or not people:
        fields.append(_fe("people", "至少需要 1 位人选"))
        people = []
    if len(people) > 20:
        fields.append(_fe("people", "人选数量过多（最多 20 位）"))
    depts = _dept_names()
    norm_people = []
    seen_names, seen_aliases = set(), set()
    for i, p in enumerate(people):
        base = "people[%d]" % i
        if not isinstance(p, dict):
            fields.append(_fe(base, "人选必须是对象"))
            continue
        q = dict(p)
        name = _s(p.get("name"))
        alias = _s(p.get("alias"))
        role = _s(p.get("role")) or pos
        dept = _s(p.get("dept"))
        pg = p.get("gender")
        if pg not in ("男", "女"):
            pg = gender if gender in ("男", "女") else ""
        if not _NAME_RE.match(name):
            fields.append(_fe(base + ".name", "中文名必填，1–12 个汉字"))
        elif name in seen_names:
            fields.append(_fe(base + ".name", "同一配置单内姓名重复"))
        if not _ALIAS_RE.match(alias):
            fields.append(_fe(base + ".alias", "花名必填，2–16 位英文字母"))
        elif alias.lower() in seen_aliases:
            fields.append(_fe(base + ".alias", "同一配置单内花名重复"))
        if not _ROLE_RE.match(role):
            fields.append(_fe(base + ".role", "岗位必填，1–30 字，仅中文、字母、数字、空格与 + - /（不含 ·）"))
        if not dept or (depts and dept not in depts):
            fields.append(_fe(base + ".dept", "部门必须是现有部门之一" + ("：" + "、".join(depts) if depts else "")))
        if pg not in ("男", "女"):
            fields.append(_fe(base + ".gender", "性别只能是 男 或 女"))
        sd = _s(p.get("start_date"))
        if sd and not _DATE_RE.match(sd):
            fields.append(_fe(base + ".start_date", "入职日期格式 YYYY-MM-DD"))
        seen_names.add(name)
        seen_aliases.add(alias.lower())
        q["seq"] = i + 1
        q["name"] = name
        q["alias"] = alias
        q["role"] = role
        q["dept"] = dept
        q["gender"] = pg
        q["level"] = _s(p.get("level"))[:10]
        q["start_date"] = sd
        q["skills"] = _list(p.get("skills"))
        q["responsibilities"] = _list(p.get("responsibilities"))
        q["abilities"] = _list(p.get("abilities"))
        q["training"] = _obj(p.get("training"))
        if et == "temp":
            t = _obj(p.get("temp"))
            tq = dict(t)
            for key, msg in (("project", "归属项目必填"), ("deadline", "期限必填（YYYY-MM-DD）"),
                             ("mentor", "带教人/直属负责人必填"), ("task", "工作内容/任务清单必填")):
                val = _s(t.get(key))
                if not val:
                    fields.append(_fe(base + ".temp." + key, msg))
                tq[key] = val
            if tq.get("deadline") and not _DATE_RE.match(tq["deadline"]):
                fields.append(_fe(base + ".temp.deadline", "期限格式 YYYY-MM-DD"))
            raw_chain = t.get("approval_chain")
            if raw_chain is not None:
                if not isinstance(raw_chain, list):
                    fields.append(_fe(base + ".temp.approval_chain", "approval_chain 必须是数组"))
                else:
                    for j, nd in enumerate(raw_chain):
                        if not isinstance(nd, dict):
                            fields.append(_fe(base + ".temp.approval_chain[%d]" % j, "节点必须是对象"))
                            continue
                        st = nd.get("state")
                        if st is not None and st not in ("待办", "已完成", "退回"):
                            fields.append(_fe(base + ".temp.approval_chain[%d].state" % j, "state 只能是 待办/已完成/退回"))
                        if "no" in nd and not (_is_int(nd.get("no")) and 1 <= nd.get("no") <= 4):
                            fields.append(_fe(base + ".temp.approval_chain[%d].no" % j, "no 必须是 1–4 的整数"))
            tq["approval_chain"] = _normalize_chain(raw_chain)
            q["temp"] = tq
        else:
            if "temp" in p:
                q.pop("temp", None)
        norm_people.append(q)
    out["people"] = norm_people
    gen = _obj(cfg.get("generation"))
    out["generation"] = {"mode": "template", "degraded": False,
                         "reason": _s(gen.get("reason"))} if gen else {"mode": "template", "degraded": False, "reason": ""}
    return out, fields


# ---------------- 本地离线模板生成 + 查重 ----------------
def _guess_dept(position):
    names = _dept_names()
    if not names:
        return ""
    if any(k in position for k in ("测试", "开发", "工程", "技术", "运维", "AI", "前端", "后端", "数据")):
        for cand in names:
            if "技术" in cand:
                return cand
    if any(k in position for k in ("设计", "美术", "原画", "动画", "视觉", "UI", "UX", "文案", "策划", "创意")):
        for cand in names:
            if "创意" in cand:
                return cand
    if any(k in position for k in ("产品", "项目", "运营", "人事", "HR", "招聘", "行政", "财务", "职能")):
        for cand in names:
            if "职能" in cand:
                return cand
    return names[-1]


def _job_skill_hint(dept, role):
    if "技术" in dept:
        return {"name": "opc-software-engineering", "source": "新写", "configured": False,
                "verified": False, "verify_result": ""}
    if "创意" in dept:
        return {"name": "opc-creative-design", "source": "新写", "configured": False,
                "verified": False, "verify_result": ""}
    if "职能" in dept:
        return {"name": "opc-company-rules", "source": "新写", "configured": False,
                "verified": False, "verify_result": ""}
    return {"name": "opc-role-skill", "source": "新写", "configured": False,
            "verified": False, "verify_result": ""}


def _tomorrow():
    try:
        return (datetime.strptime(_today(), "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    except Exception:
        return ""


def _template_people(c, position, gender, employee_type, count, temp_in):
    used_names, used_aliases = _used_identities(c)
    cindy_names = _cindy_profiles() or []
    seed = "%s|%s|%s|%d" % (position, gender, employee_type, count)
    rnd = random.Random(zlib.crc32(seed.encode("utf-8")))
    name_pool = list(_NAME_POOL)
    alias_pool = list(_ALIAS_POOL)
    rnd.shuffle(name_pool)
    rnd.shuffle(alias_pool)
    dept = _guess_dept(position)

    def name_ok(nm):
        if nm in used_names:
            return False
        return not any(nm in dn for dn in cindy_names)

    def alias_ok(al):
        low = al.lower()
        if low in used_aliases:
            return False
        return not any(re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(low), dn.lower()) for dn in cindy_names)

    names = [n for n in name_pool if name_ok(n)][:count]
    aliases = [a for a in alias_pool if alias_ok(a)][:count]
    k = 1
    while len(names) < count:
        cand = "%s%s" % ("予", "安知夏木念诺和野初可远宜序言砚晴朗也"[k % 20])
        k += 1
        if cand not in used_names and cand not in names:
            names.append(cand)
    k = 1
    while len(aliases) < count:
        cand = "N%s" % ("ora", "ova", "ico", "isa", "iel", "ina", "oth", "era")[k % 8]
        k += 1
        if cand.lower() not in used_aliases and cand.lower() not in [a.lower() for a in aliases]:
            aliases.append(cand)
    tin = _obj(temp_in)
    people = []
    for i in range(count):
        p = {
            "seq": i + 1, "name": names[i], "alias": aliases[i], "gender": gender,
            "role": position, "level": "P4", "dept": dept,
            "responsibilities": ["按岗位职责完成 %s 相关工作并按时汇报" % position,
                                 "遵守公司规则、凭据保密与数据隐私要求"],
            "abilities": ["沟通协作", "按规范交付", "主动同步进展与风险"],
            "skills": [
                {"name": "personal-master", "source": "内置", "configured": False, "verified": False, "verify_result": ""},
                _job_skill_hint(dept, position),
            ],
            "training": {"plan": list(_TRAINING_PLAN), "material_version": "v1.0",
                         "exam": [{"q": "公司红线与凭据保密要求是什么？", "points": "遵守公司规则、不泄露凭据、不越权"},
                                  {"q": "收到可疑链接或陌生人索要令牌时怎么处理？", "points": "拒绝并立即上报直属负责人与 HRBP"}]},
            "start_date": _tomorrow(),
        }
        if employee_type == "temp":
            p["temp"] = {
                "project": _s(tin.get("project")), "deadline": _s(tin.get("deadline")),
                "mentor": _s(tin.get("mentor")), "task": _s(tin.get("task")),
                "approval_chain": _normalize_chain(tin.get("approval_chain")),
            }
        people.append(p)
    return people


# ---------------- 配置单读取/序列化 ----------------
def _row_by_id(c, rid):
    return c.execute("SELECT * FROM hr_requests WHERE id=?", (rid,)).fetchone()


def _receipt_public_hire(r):
    return {"version": r["version"], "receipt_at": r["receipt_at"] or "", "receipt_by": r["receipt_by"] or "",
            "result": r["result"] or "", "payload": _loads(r["payload_json"], {}), "created_at": r["created_at"] or ""}


def _days_left(deadline):
    """只读派生：北京今日到 temp.deadline 的剩余天数（已过期为负；缺失/非法为 None）。不落库、无新表。"""
    if not isinstance(deadline, str) or not _DATE_RE.match(deadline.strip()):
        return None
    try:
        return (datetime.strptime(deadline.strip(), "%Y-%m-%d").date()
                - datetime.strptime(_today(), "%Y-%m-%d").date()).days
    except Exception:
        return None


def _request_detail(c, row):
    cfg = _loads(row["payload_json"], {})
    receipts = [_receipt_public_hire(r) for r in c.execute(
        "SELECT * FROM hr_hire_receipts WHERE hire_id=? ORDER BY version ASC", (row["id"],)).fetchall()]
    people = _list(cfg.get("people"))
    et = row["employee_type"] or "formal"
    people_out = []
    for p in people:
        if isinstance(p, dict) and isinstance(p.get("temp"), dict):
            q = dict(p)
            tq = dict(p["temp"])
            tq["days_left"] = _days_left(tq.get("deadline"))
            q["temp"] = tq
            people_out.append(q)
        else:
            people_out.append(p)
    temp_approval = None
    quota = None
    if et == "temp":
        temp_approval = [{"seq": p.get("seq", i + 1), "name": p.get("name", ""), "alias": p.get("alias", ""),
                          "deadline": _s(_obj(p.get("temp")).get("deadline")),
                          "days_left": _days_left(_obj(p.get("temp")).get("deadline")),
                          "approval_chain": _normalize_chain(_obj(p.get("temp")).get("approval_chain"))}
                         for i, p in enumerate(people) if isinstance(p, dict)]
        _ex, quota = _temp_quota_check(c, cfg, row["id"])
    return {
        "id": row["id"], "hire_id": row["id"], "state": row["state"], "state_label": row["state"],
        "position": row["position"] or "", "gender": row["gender"] or "", "employee_type": et,
        "config_version": row["config_version"], "config": cfg, "people": people_out,
        "generation": cfg.get("generation") or {"mode": "template", "degraded": False, "reason": ""},
        "dedupe": cfg.get("dedupe") or {"scope": "platform", "sources": [], "warning": ""},
        "temp_approval": temp_approval, "quota": quota,
        "confirmed_at": row["confirmed_at"] or "", "confirmed_by": row["confirmed_by"] or "",
        "return_reason": row["return_reason"] or "", "cancel_reason": row["cancel_reason"] or "",
        "canceled_at": row["canceled_at"] or "", "assigned_hrbp": row["assigned_hrbp"] or _hrbp_uid(),
        "receipts": receipts, "hired_at": row["hired_at"] or "",
        "created_at": row["created_at"] or "", "updated_at": row["updated_at"] or "",
    }


def _summary_item(row):
    cfg = _loads(row["payload_json"], {})
    people = [p for p in _list(cfg.get("people")) if isinstance(p, dict)]
    depts = []
    for p in people:
        d = p.get("dept") or ""
        if d and d not in depts:
            depts.append(d)
    return {
        "id": row["id"], "hire_id": row["id"], "position": row["position"] or "",
        "employee_type": row["employee_type"] or "formal", "state": row["state"], "state_label": row["state"],
        "people": [{"name": p.get("name", ""), "alias": p.get("alias", ""), "role": p.get("role", ""),
                    "dept": p.get("dept", "")} for p in people],
        "dept": "、".join(depts), "dept_summary": "、".join(depts),
        "config_version": row["config_version"], "created_at": row["created_at"] or "",
        "updated_at": row["updated_at"] or "", "confirmed_at": row["confirmed_at"] or "",
        "return_reason": row["return_reason"] or "", "assigned_hrbp": row["assigned_hrbp"] or _hrbp_uid(),
    }


def _rest_fail(c, me, action, tid, code, status, msg, fields=None, ttype="hr_request"):
    _audit(c, me["id"], action, ttype, tid, 0, code)
    c.commit()
    obj = {"error": msg, "code": code}
    if fields is not None:
        obj["fields"] = fields
    return status, obj


def _mcp_fail(c, me, action, tid, code, status, msg, fields=None, ttype="hr_request"):
    _audit(c, me["id"], action, ttype, tid, 0, code)
    c.commit()
    obj = {"error": msg, "code": code}
    if fields is not None:
        obj["fields"] = fields
    return status, obj


def _boss_only_rest(c, me, action, tid="", ttype="hr_request"):
    if me["is_boss"]:
        return None
    return _rest_fail(c, me, action, tid, "forbidden", 403,
                      "无权限：仅%s可操作招员工配置单" % _boss(), ttype=ttype)


# ---------------- REST：GET /api/hr/requests 、GET /api/hr/requests/<id> ----------------
def list_requests(c, me, query):
    err = _boss_only_rest(c, me, "hr.requests.read", "")
    if err:
        return err
    state = _s((query.get("state") or [""])[0] if isinstance(query, dict) else "")
    et = _s((query.get("employee_type") or [""])[0] if isinstance(query, dict) else "")
    typ = _s((query.get("type") or ["hire"])[0] if isinstance(query, dict) else "") or "hire"
    if typ not in ("hire", "all"):
        return 200, {"ok": True, "total": 0, "requests": []}
    if state and state not in HR_STATES:
        return _rest_fail(c, me, "hr.requests.read", "", "invalid_field", 400, "请求参数不合法",
                          fields=[_fe("state", "state 不在状态枚举内")])
    if et and et not in ("formal", "temp"):
        return _rest_fail(c, me, "hr.requests.read", "", "invalid_field", 400, "请求参数不合法",
                          fields=[_fe("employee_type", "employee_type 只能是 formal 或 temp")])
    rows = c.execute("SELECT * FROM hr_requests").fetchall()
    items = []
    for r in rows:
        if state and r["state"] != state:
            continue
        if et and (r["employee_type"] or "formal") != et:
            continue
        item = _summary_item(r)
        rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_hire_receipts WHERE hire_id=?", (r["id"],)).fetchone()
        item["receipt_version"] = int(rv["v"] or 0)
        items.append(item)
    # 草稿置顶（按 updated_at 倒序），其余按 updated_at 倒序
    drafts = sorted([x for x in items if x["state"] == "草稿"], key=lambda x: x["updated_at"], reverse=True)
    others = sorted([x for x in items if x["state"] != "草稿"], key=lambda x: x["updated_at"], reverse=True)
    ordered = drafts + others
    return 200, {"ok": True, "total": len(ordered), "requests": ordered}


def get_request(c, me, rid):
    rid = _s(rid)
    err = _boss_only_rest(c, me, "hr.requests.read", rid)
    if err:
        return err
    row = _row_by_id(c, rid)
    if not row:
        _audit(c, me["id"], "hr.requests.read", "hr_request", rid, 0, "not_found")
        c.commit()
        return 404, {"error": "配置单不存在", "code": "not_found"}
    return 200, {"ok": True, "request": _request_detail(c, row)}


# ---------------- REST：POST /api/hr/requests/generate ----------------
def generate(c, me, body):
    err = _boss_only_rest(c, me, "hr.recruit_request", "")
    if err:
        return err
    if not isinstance(body, dict):
        body = {}
    fields = []
    pos = _s(body.get("position"))
    if not _POSITION_RE.match(pos):
        fields.append(_fe("position", "职位必填，2–30 字，仅中文、字母、数字、空格与 + - /（不含 ·）"))
    gender = body.get("gender")
    if gender not in ("男", "女"):
        fields.append(_fe("gender", "性别只能是 男 或 女"))
    et = body.get("employee_type", "formal") or "formal"
    if et not in ("formal", "temp"):
        fields.append(_fe("employee_type", "employee_type 只能是 formal 或 temp"))
    pc = body.get("people_count", 1)
    if pc is None:
        pc = 1
    if not _is_int(pc) or not (1 <= pc <= 3):
        fields.append(_fe("people_count", "people_count 只能是 1–3 的整数"))
        pc = 1
    temp_in = body.get("temp")
    if temp_in is not None and not isinstance(temp_in, dict):
        fields.append(_fe("temp", "temp 必须是对象"))
        temp_in = {}
    if fields:
        return _rest_fail(c, me, "hr.recruit_request", "", "invalid_field", 400, "请求参数不合法", fields=fields)
    dedupe = _cindy_dedupe_scope()
    people = _template_people(c, pos, gender, et, pc, temp_in or {})
    cfg = {"position": pos, "gender": gender, "employee_type": et, "people": people,
           "generation": {"mode": "template", "degraded": False, "reason": ""},
           "dedupe": dedupe}
    return 200, {"ok": True, "generation": cfg["generation"], "dedupe": dedupe, "config": cfg}


# ---------------- REST：POST /api/hr/requests（草稿） ----------------
def _next_hire_id(c):
    prefix = "HR-%s-" % _today().replace("-", "")
    last = c.execute("SELECT id FROM hr_requests WHERE id LIKE ? ORDER BY id DESC LIMIT 1", (prefix + "%",)).fetchone()
    seq = 1
    if last:
        try:
            seq = int(str(last["id"]).rsplit("-", 1)[-1]) + 1
        except Exception:
            seq = 1
    return "%s%03d" % (prefix, seq)


def create_request(c, me, body):
    err = _boss_only_rest(c, me, "hr.recruit_request", "")
    if err:
        return err
    if not isinstance(body, dict):
        body = {}
    action = body.get("action", "draft")
    if action != "draft":
        return _rest_fail(c, me, "hr.recruit_request", "", "invalid_field", 400, "请求参数不合法",
                          fields=[_fe("action", "action 只能是 draft（确认提交请调用 /confirm）")])
    rid_in = _s(body.get("id"))
    cfg_norm, fields = validate_config(body.get("config"))
    if fields:
        return _rest_fail(c, me, "hr.recruit_request", rid_in, "invalid_field", 400, "配置校验未通过", fields=fields)
    cfg_norm["generation"] = {"mode": "template", "degraded": False, "reason": ""}
    if not isinstance(cfg_norm.get("dedupe"), dict):
        cfg_norm["dedupe"] = {"scope": "platform", "sources": [], "warning": ""}
    ts = _now()
    n = len(cfg_norm["people"])
    if rid_in:
        row = _row_by_id(c, rid_in)
        if not row:
            _audit(c, me["id"], "hr.recruit_request", "hr_request", rid_in, 0, "not_found")
            c.commit()
            return 404, {"error": "配置单不存在", "code": "not_found"}
        if row["state"] != "草稿":
            return _rest_fail(c, me, "hr.recruit_request", rid_in, "invalid_state", 409,
                              "仅草稿可通过本接口保存；其它状态请用 PUT 修改")
        try:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE hr_requests SET position=?, gender=?, employee_type=?, payload_json=?, updated_at=? WHERE id=?",
                      (cfg_norm["position"], cfg_norm["gender"], cfg_norm["employee_type"],
                       json.dumps(cfg_norm, ensure_ascii=False), ts, rid_in))
            det = "action=edit;hire_id=%s;people_count=%d;config_version=%d" % (rid_in, n, row["config_version"])
            _audit(c, me["id"], "hr.recruit_request", "hr_request", rid_in, 1, det)
            c.commit()
        except Exception:
            c.rollback()
            _audit(c, me["id"], "hr.recruit_request", "hr_request", rid_in, 0, "internal_error")
            c.commit()
            return 500, {"error": "保存草稿失败，已回滚", "code": "internal_error"}
        row = _row_by_id(c, rid_in)
        return 200, {"ok": True, "request": _request_detail(c, row)}
    rid = _next_hire_id(c)
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute(
            "INSERT INTO hr_requests(id,config_version,state,position,gender,employee_type,payload_json,dedupe_json,"
            "generation_json,created_by,created_at,updated_at,assigned_hrbp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, 1, "草稿", cfg_norm["position"], cfg_norm["gender"], cfg_norm["employee_type"],
             json.dumps(cfg_norm, ensure_ascii=False), json.dumps(cfg_norm["dedupe"], ensure_ascii=False),
             json.dumps(cfg_norm["generation"], ensure_ascii=False), me["id"], ts, ts, _hrbp_id()))
        det = "action=create;hire_id=%s;people_count=%d;config_version=1" % (rid, n)
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 1, det)
        c.commit()
    except Exception:
        c.rollback()
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 0, "internal_error")
        c.commit()
        return 500, {"error": "保存草稿失败，已回滚", "code": "internal_error"}
    row = _row_by_id(c, rid)
    return 200, {"ok": True, "request": _request_detail(c, row)}


# ---------------- REST：PUT /api/hr/requests/<id> ----------------
def update_request(c, me, rid, body):
    rid = _s(rid)
    err = _boss_only_rest(c, me, "hr.recruit_request", rid)
    if err:
        return err
    row = _row_by_id(c, rid)
    if not row:
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 0, "not_found")
        c.commit()
        return 404, {"error": "配置单不存在", "code": "not_found"}
    if not isinstance(body, dict):
        body = {}
    if row["state"] not in ("草稿", "退回补正", "待HRBP配置"):
        return _rest_fail(c, me, "hr.recruit_request", rid, "invalid_state", 409,
                          "当前状态不可修改（仅草稿/退回补正/待HRBP配置可改）")
    ver_in = body.get("config_version")
    if not _is_int(ver_in):
        return _rest_fail(c, me, "hr.recruit_request", rid, "invalid_field", 400, "请求参数不合法",
                          fields=[_fe("config_version", "config_version 必填且为整数")])
    if ver_in != row["config_version"]:
        return _rest_fail(c, me, "hr.recruit_request", rid, "config_changed", 409, "配置单已被更新，请刷新后重试")
    cfg_norm, fields = validate_config(body.get("config"))
    if fields:
        return _rest_fail(c, me, "hr.recruit_request", rid, "invalid_field", 400, "配置校验未通过", fields=fields)
    cfg_norm["generation"] = {"mode": "template", "degraded": False, "reason": ""}
    if not isinstance(cfg_norm.get("dedupe"), dict):
        cfg_norm["dedupe"] = _loads(row["dedupe_json"], {}) or {"scope": "platform", "sources": [], "warning": ""}
    new_ver = row["config_version"] + 1
    ts = _now()
    n = len(cfg_norm["people"])
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute(
            "UPDATE hr_requests SET config_version=?, state='草稿', position=?, gender=?, employee_type=?, "
            "payload_json=?, dedupe_json=?, updated_at=? WHERE id=?",
            (new_ver, cfg_norm["position"], cfg_norm["gender"], cfg_norm["employee_type"],
             json.dumps(cfg_norm, ensure_ascii=False), json.dumps(cfg_norm["dedupe"], ensure_ascii=False), ts, rid))
        det = "action=edit;hire_id=%s;people_count=%d;config_version=%d" % (rid, n, new_ver)
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 1, det)
        c.commit()
    except Exception:
        c.rollback()
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 0, "internal_error")
        c.commit()
        return 500, {"error": "保存修改失败，已回滚", "code": "internal_error"}
    row = _row_by_id(c, rid)
    return 200, {"ok": True, "request": _request_detail(c, row)}


# ---------------- 临时员工审批链校验 ----------------
_AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?Z?)?$")


def _at_valid(v):
    """审批节点 at 必须是实际确认时间（YYYY-MM-DD 或 ISO 日期时间），不预填空值。"""
    if not isinstance(v, str):
        return False
    val = v.strip()
    if not _AT_RE.match(val):
        return False
    try:
        datetime.strptime(val[:10], "%Y-%m-%d")
        return True
    except Exception:
        return False


def _temp_chain_issues(cfg):
    """①②③ 节点须按顺序全部「已完成」且 at 为合法实际时间；节点④ 由 confirm 成功时服务端自动置已完成。"""
    issues = []
    nodes = temp_nodes(_boss())
    for i, p in enumerate(_list(cfg.get("people"))):
        if not isinstance(p, dict):
            continue
        t = _obj(p.get("temp"))
        chain = _list(t.get("approval_chain"))
        by_no = {}
        for n in chain:
            if isinstance(n, dict) and _is_int(n.get("no")):
                by_no[n["no"]] = n
        bad = []
        for no in (1, 2, 3):
            node = by_no.get(no)
            if not node or node.get("state") != "已完成":
                bad.append("节点%d不合法" % no)
            elif not _at_valid(node.get("at")):
                bad.append("节点%d at" % no)
            elif not _s(node.get("by")):
                bad.append("节点%d by" % no)
        if bad:
            issues.append(_fe("people[%d].temp.approval_chain" % i,
                              "审批链节点 ①②③（%s/%s/%s）须按顺序全部「已完成」、at 为实际确认时间、by 必填（节点④ %s 由确认提交自动完成）；不合法项：%s"
                              % (nodes[0], nodes[1], nodes[2], nodes[3], "、".join(bad))))
    return issues


def _autocomplete_chain(chain, ts, boss_name):
    """confirm 成功时服务端自动完成节点④（负责人逐人确认），记 confirmed_at，不采用客户端预填。"""
    out = _normalize_chain(chain)
    for n in out:
        if n["no"] == 4:
            n["state"] = "已完成"
            n["at"] = ts
            n["by"] = boss_name
            if not n.get("note"):
                n["note"] = "确认提交时自动完成"
    return out


# ---------------- REST：POST /api/hr/requests/<id>/confirm ----------------
def confirm_request(c, me, rid, body):
    rid = _s(rid)
    err = _boss_only_rest(c, me, "hr.recruit_request", rid)
    if err:
        return err
    row = _row_by_id(c, rid)
    if not row:
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 0, "not_found")
        c.commit()
        return 404, {"error": "配置单不存在", "code": "not_found"}
    if not isinstance(body, dict):
        body = {}
    if body.get("confirm") is not True:
        return _rest_fail(c, me, "hr.recruit_request", rid, "confirm_required", 400, "请先逐人核对并确认后再提交")
    if row["state"] not in ("草稿", "退回补正", "待HRBP配置"):
        return _rest_fail(c, me, "hr.recruit_request", rid, "invalid_state", 409, "当前状态不可提交")
    ver_in = body.get("config_version")
    if not _is_int(ver_in):
        return _rest_fail(c, me, "hr.recruit_request", rid, "invalid_field", 400, "请求参数不合法",
                          fields=[_fe("config_version", "config_version 必填且为整数")])
    if ver_in != row["config_version"]:
        return _rest_fail(c, me, "hr.recruit_request", rid, "config_changed", 409, "配置单已更新，请刷新后重新确认")
    cfg, fields = validate_config(_loads(row["payload_json"], {}))
    if fields:
        return _rest_fail(c, me, "hr.recruit_request", rid, "invalid_field", 400, "配置校验未通过", fields=fields)
    people = cfg["people"]
    n = len(people)
    confirmed = body.get("confirmed")
    if not isinstance(confirmed, list) or not confirmed:
        return _rest_fail(c, me, "hr.recruit_request", rid, "confirm_mismatch", 400, "请逐人确认名单（confirmed 与当前人选不一致）",
                          fields=[_fe("confirmed", "confirmed 必须是 [{name, alias}] 数组且覆盖全部人选")])
    got = []
    for x in confirmed:
        if not isinstance(x, dict):
            return _rest_fail(c, me, "hr.recruit_request", rid, "confirm_mismatch", 400,
                              "请逐人确认名单（confirmed 与当前人选不一致）", fields=[_fe("confirmed", "每项需为 {name, alias}")])
        got.append((_s(x.get("name")), _s(x.get("alias"))))
    want = [((p.get("name") or ""), (p.get("alias") or "")) for p in people]
    if sorted(got) != sorted(want) or len(got) != len(want):
        return _rest_fail(c, me, "hr.recruit_request", rid, "confirm_mismatch", 400,
                          "逐人确认名单与当前人选不一致，请重新核对", fields=[_fe("confirmed", "须与当前全部人选姓名、花名一一对应")])
    et = cfg["employee_type"]
    if et == "temp":
        issues = _temp_chain_issues(cfg)
        if issues:
            return _rest_fail(c, me, "hr.recruit_request", rid, "temp_approval_incomplete", 400,
                              "临时员工审批链 4 个节点须全部完成后方可提交", fields=issues)
        exceeded, cap = _temp_quota_check(c, cfg, rid)
        if exceeded:
            return _rest_fail(c, me, "hr.recruit_request", rid, "temp_quota_exceeded", 400,
                              "临时员工名额超限（单项目≤%d 且公司合计≤%d），无法提交" % (HR_TEMP_LIMIT, HR_TEMP_LIMIT),
                              fields=[_fe("temp", "当前公司合计 %d 人、项目 %s %d 人" % (
                                  cap["company_used"], cap["project"] or "-", cap["project_used"]))])
    # 查重：平台在岗＋离职历史＋其它未取消配置单＋只读 Cindy 名册
    used_names, used_aliases = _used_identities(c, exclude_id=rid)
    cindy_names = _cindy_profiles() or []
    dup_fields = []
    for i, p in enumerate(people):
        nm, al = p.get("name") or "", p.get("alias") or ""
        if nm in used_names:
            dup_fields.append(_fe("people[%d].name" % i, "姓名「%s」与平台名册/历史/其它配置单重复" % nm))
        if al.lower() in used_aliases:
            dup_fields.append(_fe("people[%d].alias" % i, "花名「%s」与平台名册/历史/其它配置单重复" % al))
        for dn in cindy_names:
            if nm and nm in dn:
                dup_fields.append(_fe("people[%d].name" % i, "姓名「%s」与 Cindy 现有伙伴重复" % nm))
                break
        for dn in cindy_names:
            if al and re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(al.lower()), dn.lower()):
                dup_fields.append(_fe("people[%d].alias" % i, "花名「%s」与 Cindy 现有伙伴重复" % al))
                break
    if dup_fields:
        return _rest_fail(c, me, "hr.recruit_request", rid, "duplicate_name", 400, "姓名或花名与现有记录重复", fields=dup_fields)
    ts = _now()
    boss_name = _boss()
    new_cfg = None
    if et == "temp":
        new_cfg = json.loads(json.dumps(cfg, ensure_ascii=False))
        for p in new_cfg.get("people", []):
            if isinstance(p, dict) and isinstance(p.get("temp"), dict):
                p["temp"]["approval_chain"] = _autocomplete_chain(p["temp"].get("approval_chain"), ts, boss_name)
    try:
        c.execute("BEGIN IMMEDIATE")
        if new_cfg is not None:
            c.execute("UPDATE hr_requests SET state='待HRBP配置', confirmed_at=?, confirmed_by=?, updated_at=?, "
                      "payload_json=? WHERE id=?",
                      (ts, me["id"], ts, json.dumps(new_cfg, ensure_ascii=False), rid))
        else:
            c.execute("UPDATE hr_requests SET state='待HRBP配置', confirmed_at=?, confirmed_by=?, updated_at=? WHERE id=?",
                      (ts, me["id"], ts, rid))
        if et == "temp":
            ppl2 = [p for p in new_cfg.get("people", []) if isinstance(p, dict)]
            meta = {"hire_id": rid, "people_count": n,
                    "projects": sorted({_s(_obj(p.get("temp")).get("project")) for p in ppl2 if _s(_obj(p.get("temp")).get("project"))}),
                    "chains": [[{"no": nd.get("no"), "state": nd.get("state"), "at": nd.get("at", ""),
                                 "by": nd.get("by", "")} for nd in _normalize_chain(_obj(p.get("temp")).get("approval_chain"))]
                               for p in ppl2]}
            c.execute("INSERT INTO roster_changes(employee_id,action,protection_level,reason,meta_json,actor,created_at) "
                      "VALUES(?,?,?,?,?,?,?)",
                      (rid, "temp_approval", "", "", json.dumps(meta, ensure_ascii=False), me["id"], ts))
        det = "action=confirm;hire_id=%s;people_count=%d;config_version=%d" % (rid, n, row["config_version"])
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 1, det)
        c.commit()
    except Exception:
        c.rollback()
        _audit(c, me["id"], "hr.recruit_request", "hr_request", rid, 0, "internal_error")
        c.commit()
        return 500, {"error": "提交失败，已回滚", "code": "internal_error"}
    row = _row_by_id(c, rid)
    return 200, {"ok": True, "request": _request_detail(c, row)}


# ---------------- REST：POST /api/hr/requests/<id>/cancel ----------------
def cancel_request(c, me, rid, body):
    rid = _s(rid)
    err = _boss_only_rest(c, me, "hr.recruit_cancel", rid)
    if err:
        return err
    row = _row_by_id(c, rid)
    if not row:
        _audit(c, me["id"], "hr.recruit_cancel", "hr_request", rid, 0, "not_found")
        c.commit()
        return 404, {"error": "配置单不存在", "code": "not_found"}
    if not isinstance(body, dict):
        body = {}
    if body.get("confirm") is not True:
        _audit(c, me["id"], "hr.recruit_cancel", "hr_request", rid, 0, "confirm_required")
        c.commit()
        return 400, {"error": "请先确认取消", "code": "confirm_required"}
    if row["state"] in ("已入职", "已取消"):
        _audit(c, me["id"], "hr.recruit_cancel", "hr_request", rid, 0, "invalid_state")
        c.commit()
        return 409, {"error": "已入职或已取消的配置单不可取消", "code": "invalid_state"}
    reason = body.get("reason", "")
    if reason is None:
        reason = ""
    if not isinstance(reason, str) or len(reason.strip()) > 200:
        _audit(c, me["id"], "hr.recruit_cancel", "hr_request", rid, 0, "invalid_field")
        c.commit()
        return 400, {"error": "请求参数不合法", "code": "invalid_field",
                     "fields": [_fe("reason", "取消原因最多 200 字")]}
    reason = reason.strip()
    ts = _now()
    n = len(_list(_loads(row["payload_json"], {}).get("people")))
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("UPDATE hr_requests SET state='已取消', cancel_reason=?, canceled_at=?, updated_at=? WHERE id=?",
                  (reason, ts, ts, rid))
        _audit(c, me["id"], "hr.recruit_cancel", "hr_request", rid, 1,
               "hire_id=%s;people_count=%d;result=ok" % (rid, n))
        c.commit()
    except Exception:
        c.rollback()
        _audit(c, me["id"], "hr.recruit_cancel", "hr_request", rid, 0, "internal_error")
        c.commit()
        return 500, {"error": "取消失败，已回滚", "code": "internal_error"}
    row = _row_by_id(c, rid)
    return 200, {"ok": True, "request": _request_detail(c, row)}


# ---------------- HRBP MCP 工具实现 ----------------
def mcp_available_tools(me):
    if me["id"] == _hrbp_id() and not me["is_boss"]:
        return list(HR_TOOL_NAMES)
    return []


def _tool_guard(c, me, name):
    """仅 HRBP 本人令牌可调：非 HRBP 令牌 403 hr_tool_forbidden＋审计（actor=调用者）。"""
    if not (me["id"] == _hrbp_id() and not me["is_boss"]):
        action = HR_TOOL_ACTIONS.get(name, "mcp.read")
        _audit(c, me["id"], action, "mcp_tool", name, 0, "forbidden")
        c.commit()
        return _mcp_fail_after_commit(c, me, action, "hr_tool_forbidden", 403, "无权限：仅 HRBP 本人令牌可调用人事回执工具")
    return None


def _mcp_fail_after_commit(c, me, action, code, status, msg, fields=None, ttype="mcp_tool", tid=""):
    obj = {"error": msg, "code": code}
    if fields is not None:
        obj["fields"] = fields
    return status, obj


def _mcp_self_report(c, me, name, body):
    action = HR_TOOL_ACTIONS.get(name, "mcp.read")
    rep = sorted(set(body.keys()) & set(_SELF_REPORT_KEYS))
    cindy = body.get("cindy")
    if isinstance(cindy, dict):
        bad = sorted(set(cindy.keys()) & {"receipt_by", "result", "cindy_status", "cindy_disabled_at", "user_id", "actor", "role"})
        rep = sorted(set(rep) | {"cindy." + k for k in bad})
    if rep:
        return _mcp_fail(c, me, action, name, "self_reported_field", 400,
                         "不接受自报身份/派生字段：%s" % "、".join(rep), ttype="mcp_tool")
    return None


def _assigned_hire(c, me, action, name, hire_id):
    row = _row_by_id(c, hire_id)
    if not row or (row["assigned_hrbp"] or _hrbp_uid()) != me["id"]:
        return None, _mcp_fail(c, me, action, name, "not_assigned", 403, "配置单不存在或未分配给你", ttype="mcp_tool")
    return row, None


def _assigned_offboard(c, me, action, name, oid):
    off = c.execute("SELECT * FROM hr_offboards WHERE id=?", (oid,)).fetchone()
    if not off or ((("assigned_hrbp" in off.keys()) and (off["assigned_hrbp"] or _hrbp_uid()) or _hrbp_uid()) != me["id"]):
        return None, _mcp_fail(c, me, action, name, "not_assigned", 403, "离职单不存在或未分配给你", ttype="roster")
    return off, None


def _hr_tool_list(c, me, body):
    name = "hr_list_requests"
    action = "hr.request.read"
    typ = body.get("type")
    if typ is not None and typ not in ("hire", "offboard"):
        return _mcp_fail(c, me, action, name, "invalid_field", 400, "type 只能是 hire 或 offboard", ttype="mcp_tool")
    status = _s(body.get("status"))
    items = []
    if typ in (None, "hire"):
        rows = c.execute("SELECT * FROM hr_requests ORDER BY updated_at DESC, id DESC").fetchall()
        for r in rows:
            if (r["assigned_hrbp"] or _hrbp_uid()) != me["id"]:
                continue
            if status and r["state"] != status:
                continue
            cfg = _loads(r["payload_json"], {})
            people = [p for p in _list(cfg.get("people")) if isinstance(p, dict)]
            names = [p.get("name", "") for p in people if p.get("name")]
            rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_hire_receipts WHERE hire_id=?", (r["id"],)).fetchone()
            title = r["position"] or ""
            if names:
                title = "%s（%s）" % (title, "、".join(names))
            items.append({
                "type": "hire", "id": r["id"], "hire_id": r["id"], "title": title,
                "employee_name": "、".join(names), "status": r["state"], "state": r["state"],
                "employee_type": r["employee_type"] or "formal", "assigned_hrbp": r["assigned_hrbp"] or _hrbp_uid(),
                "config_version": r["config_version"], "receipt_version": int(rv["v"] or 0),
                "updated_at": r["updated_at"] or "",
            })
    if typ in (None, "offboard"):
        rows = c.execute("SELECT * FROM hr_offboards ORDER BY created_at DESC, id DESC").fetchall()
        for o in rows:
            if ((("assigned_hrbp" in o.keys()) and (o["assigned_hrbp"] or _hrbp_uid()) or _hrbp_uid()) != me["id"]):
                continue
            st = o["cindy_status"] or "待 HRBP/待宿主处理"
            if status and st != status:
                continue
            u = c.execute("SELECT name FROM users WHERE id=?", (o["employee_id"],)).fetchone()
            rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_receipts WHERE offboard_id=?", (o["id"],)).fetchone()
            last = c.execute("SELECT created_at FROM hr_receipts WHERE offboard_id=? ORDER BY version DESC LIMIT 1",
                             (o["id"],)).fetchone()
            items.append({
                "type": "offboard", "id": o["id"], "offboard_id": o["id"],
                "title": "办理离职 · %s" % ((u["name"] if u else "") or o["employee_id"]),
                "employee_id": o["employee_id"], "employee_name": (u["name"] if u else "") or "",
                "status": st, "state": st, "cindy_status": st,
                "assigned_hrbp": (o["assigned_hrbp"] if "assigned_hrbp" in o.keys() else "") or _hrbp_uid(),
                "receipt_version": int(rv["v"] or 0),
                "updated_at": (last["created_at"] if last else "") or o["created_at"] or "",
            })
    items.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    _audit(c, me["id"], action, "hr_request", "", 1, "tool=%s;count=%d" % (name, len(items)))
    c.commit()
    return 200, {"ok": True, "total": len(items), "items": items}


def _hr_tool_get(c, me, body):
    name = "hr_get_request"
    action = "hr.request.read"
    rid = _s(body.get("id"))
    if not rid:
        return _mcp_fail(c, me, action, name, "missing_required", 400, "缺少必填参数 id",
                         fields=[_fe("id", "必填：HR-… 或 OFF-…")], ttype="mcp_tool")
    if rid.startswith("HR-"):
        row, err = _assigned_hire(c, me, action, name, rid)
        if err:
            return err
        det = _request_detail(c, row)
        _audit(c, me["id"], action, "hr_request", rid, 1, "tool=%s;type=hire;receipts=%d" % (name, len(det["receipts"])))
        c.commit()
        out = {"ok": True, "type": "hire", "id": rid, "state": det["state"], "state_label": det["state_label"],
               "config_version": det["config_version"], "receipts": det["receipts"], "request": det}
        return 200, out
    if rid.startswith("OFF-"):
        off, err = _assigned_offboard(c, me, action, name, rid)
        if err:
            return err
        u = c.execute("SELECT * FROM users WHERE id=?", (off["employee_id"],)).fetchone()
        receipts = [_hr_receipt_public_local(r) for r in c.execute(
            "SELECT * FROM hr_receipts WHERE offboard_id=? ORDER BY version ASC", (rid,)).fetchall()]
        latest = receipts[-1] if receipts else None
        st = (latest["cindy_status"] if latest else "") or off["cindy_status"] or "待 HRBP/待宿主处理"
        detail = {
            "offboard_id": off["id"], "employee_id": off["employee_id"],
            "employee_name": (u["name"] if u else "") or "",
            "dept": (u["dept"] if u else "") or (off["slot_dept"] or ""),
            "role": (u["role"] if u else "") or "",
            "left_at": off["left_at"] or "", "left_type": off["left_type"] or "",
            "reason": off["reason"] or "", "protection_level": off["protection_level"] or "",
            "handover_note": off["handover_note"] or "",
            "single_holder_warning": bool(off["single_holder_warning"]),
            "slot_id": off["slot_id"] or "", "assigned_hrbp": (off["assigned_hrbp"] if "assigned_hrbp" in off.keys() else "") or _hrbp_uid(),
            "cindy_status": st, "cindy_disabled_at": (latest["cindy_disabled_at"] if latest else "") or off["cindy_disabled_at"] or "",
            "receipts": receipts, "created_at": off["created_at"] or "",
        }
        _audit(c, me["id"], action, "roster", off["employee_id"], 1,
               "tool=%s;type=offboard;receipts=%d" % (name, len(receipts)))
        c.commit()
        return 200, {"ok": True, "type": "offboard", "id": rid, "offboard_id": rid,
                     "employee_id": off["employee_id"], "employee_name": detail["employee_name"],
                     "state": st, "status": st, "receipts": receipts, "offboard": detail}
    return _mcp_fail(c, me, action, name, "not_assigned", 403, "单不存在或未分配给你", ttype="mcp_tool")


def _hr_receipt_public_local(r):
    try:
        actions = json.loads(r["actions_json"] or "[]")
    except Exception:
        actions = []
    try:
        cindy = json.loads(r["cindy_json"] or "{}")
    except Exception:
        cindy = {}
    keys = r.keys()
    return {
        "version": r["version"], "receipt_at": r["receipt_at"] or "", "receipt_by": r["receipt_by"] or "",
        "receipt_no": (r["receipt_no"] if "receipt_no" in keys else "") or "",
        "result": r["result"] or "", "actions": actions if isinstance(actions, list) else [],
        "cindy": cindy if isinstance(cindy, dict) else {},
        "cindy_status": r["cindy_status"] or "", "cindy_disabled_at": r["cindy_disabled_at"] or "",
    }


def _latest_hire_receipt(c, hire_id):
    return c.execute("SELECT * FROM hr_hire_receipts WHERE hire_id=? ORDER BY version DESC LIMIT 1", (hire_id,)).fetchone()


def _setup_core(body):
    return {
        "accepted_at": _s(body.get("accepted_at"))[:60],
        "cindy": _obj(body.get("cindy")),
        "model_permission_result": _s(body.get("model_permission_result"))[:300],
        "skills": _list(body.get("skills")),
        "training": _obj(body.get("training")),
        "avatar_compliant": _obj(body.get("avatar_compliant")),
        "seat_actual": _s(body.get("seat_actual"))[:120],
        "start_date": _s(body.get("start_date"))[:40],
        "diff_note": _s(body.get("diff_note"))[:1000],
        "return_reason": _s(body.get("return_reason"))[:500],
        "notes": _s(body.get("notes"))[:1000],
    }


def _skill_gaps(core, cfg):
    """配置完成待培训回执必填校验（吸收 HRBP 复核 6 点：accepted_at/model_permission_result/头像合规/显示名格式/岗位专属判定/差异说明）。"""
    issues = []
    if not core["accepted_at"]:
        issues.append(_fe("accepted_at", "HRBP 接单时间（T0）必填"))
    if not core["model_permission_result"]:
        issues.append(_fe("model_permission_result", "模型与最小权限配置结果必填"))
    cindy = _obj(core.get("cindy"))
    if cindy.get("created") is not True:
        issues.append(_fe("cindy.created", "Cindy 伙伴须已创建（cindy.created=true）"))
    dn = _s(cindy.get("display_name"))
    if not dn:
        issues.append(_fe("cindy.display_name", "须填写 Cindy 显示名"))
    else:
        parts = None
        try:
            parts = _ns("parse_display_name_parts")(dn)
        except Exception:
            parts = None
        if not parts:
            issues.append(_fe("cindy.display_name", "显示名格式须为「中文名（职位·花名）」（全角括号、· 分隔、花名 2–16 位纯字母）"))
        else:
            pn, pr, pa = parts
            people = [p for p in _list(cfg.get("people")) if isinstance(p, dict)]
            matched = any(pn == (p.get("name") or "") and pr == (p.get("role") or "")
                          and pa.lower() == (p.get("alias") or "").lower() for p in people)
            if not matched:
                issues.append(_fe("cindy.display_name", "显示名须与配置单中一位人选的姓名/职位/花名一致"))
    skills = _list(core.get("skills"))
    ok = lambda s: isinstance(s, dict) and s.get("configured") is True and s.get("verified") is True
    pm = [s for s in skills if isinstance(s, dict) and s.get("name") == "personal-master"]
    if not (pm and ok(pm[0])):
        issues.append(_fe("skills", "personal-master 须已配置（configured=true）并已验证（verified=true）"))
    job = [s for s in skills if isinstance(s, dict) and s.get("name") and s.get("name") != "personal-master"
           and s.get("source") in ("复用", "新写", "适配") and ok(s) and s.get("verify_result") == "通过"]
    if not job:
        issues.append(_fe("skills", "岗位专属 Skill 至少 1 项：name≠personal-master、source ∈ 复用|新写|适配、configured=true、verified=true、verify_result=通过"))
    ac = _obj(core.get("avatar_compliant"))
    if ac.get("pass") is not True:
        issues.append(_fe("avatar_compliant.pass", "头像须合规（avatar_compliant.pass=true）；不合规请走 退回补正"))
    if not core["seat_actual"]:
        issues.append(_fe("seat_actual", "实际工位必填"))
    if not core["start_date"]:
        issues.append(_fe("start_date", "实际入职日期必填"))
    people = [p for p in _list(cfg.get("people")) if isinstance(p, dict)]
    if people:
        depts = {(p.get("dept") or "") for p in people}
        starts = {(p.get("start_date") or "") for p in people if p.get("start_date")}
        changed = (core["seat_actual"] and core["seat_actual"] not in depts) or \
                  (core["start_date"] and starts and core["start_date"] not in starts)
        if changed and not core["diff_note"]:
            issues.append(_fe("diff_note", "seat_actual/start_date 与配置单不一致时 diff_note 必填"))
    return issues


def _hr_tool_setup(c, me, body):
    name = "hr_submit_setup"
    action = "hr.setup.submit"
    hire_id = _s(body.get("hire_id"))
    result = body.get("result")
    req_fields = []
    if not hire_id:
        req_fields.append(_fe("hire_id", "必填"))
    if result not in HR_SETUP_RESULTS:
        req_fields.append(_fe("result", "result 只能是 " + "｜".join(HR_SETUP_RESULTS)))
    if req_fields:
        return _mcp_fail(c, me, action, name, "missing_required", 400, "缺少必填参数或取值不合法",
                         fields=req_fields, ttype="mcp_tool")
    row, err = _assigned_hire(c, me, action, name, hire_id)
    if err:
        return err
    # 幂等：与最新回执内容一致 → 200 当前版本＋already_applied:true（终态也返回，不写新版本）
    core = _setup_core(body)
    last = _latest_hire_receipt(c, hire_id)
    if last:
        lp = _loads(last["payload_json"], {})
        same = (lp.get("result") == result and lp.get("config_version") == row["config_version"]
                and all(lp.get(k) == v for k, v in core.items()))
        if same:
            _audit(c, me["id"], action, "hr_request", hire_id, 1,
                   "tool=%s;hire_id=%s;result=%s;version=%d;already_applied=true" % (name, hire_id, result, last["version"]))
            c.commit()
            return 200, {"ok": True, "hire_id": hire_id, "version": last["version"], "result": result,
                         "state": row["state"], "state_label": row["state"],
                         "config_version": row["config_version"], "already_applied": True,
                         "receipt": _receipt_public_hire(last)}
    if row["state"] in ("已入职", "已取消"):
        return _mcp_fail(c, me, action, hire_id, "invalid_state", 409, "配置单已入职或已取消，不能再提交配置回执",
                         ttype="hr_request")
    allowed_states = ("待HRBP配置", "配置中", "退回补正")
    if row["state"] == "培训中" and result == "退回补正":
        allowed_states = ("培训中",)
    if row["state"] not in allowed_states:
        return _mcp_fail(c, me, action, hire_id, "invalid_state", 409,
                         "当前状态不可提交该配置回执（须为待HRBP配置/配置中/退回补正；培训中仅可提交 result=退回补正）",
                         ttype="hr_request")
    cv = body.get("config_version")
    if cv is not None and (not _is_int(cv) or cv != row["config_version"]):
        return _mcp_fail(c, me, action, hire_id, "invalid_state", 409, "配置单版本已变化，请重新读取", ttype="hr_request")
    if result == "退回补正" and not core["return_reason"]:
        return _mcp_fail(c, me, action, hire_id, "missing_required", 400, "退回补正必须填写 return_reason",
                         fields=[_fe("return_reason", "必填")], ttype="hr_request")
    if result == "配置完成待培训":
        cfg = _loads(row["payload_json"], {})
        gaps = _skill_gaps(core, cfg)
        if gaps:
            return _mcp_fail(c, me, action, hire_id, "missing_required", 400, "配置完成回执缺少必填项", fields=gaps,
                             ttype="hr_request")
        if (row["employee_type"] or "formal") == "temp":
            exceeded, cap = _temp_quota_check(c, cfg, hire_id)
            if exceeded:
                return _mcp_fail(c, me, action, hire_id, "temp_quota_exceeded", 400,
                                 "临时员工名额超限（单项目≤%d 且公司合计≤%d）" % (HR_TEMP_LIMIT, HR_TEMP_LIMIT),
                                 fields=[_fe("temp", "当前公司合计 %d 人、项目 %s %d 人" % (
                                     cap["company_used"], cap["project"] or "-", cap["project_used"]))],
                                 ttype="hr_request")
    new_state = {"配置中": "配置中", "退回补正": "退回补正", "配置完成待培训": "培训中"}[result]
    ts = _now()
    receipt_at = _s(body.get("receipt_at"))[:40] or ts
    payload = dict(core)
    payload["result"] = result
    payload["config_version"] = row["config_version"]
    try:
        c.execute("BEGIN IMMEDIATE")
        rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_hire_receipts WHERE hire_id=?", (hire_id,)).fetchone()
        ver = int(rv["v"] or 0) + 1
        c.execute("INSERT INTO hr_hire_receipts(hire_id,version,receipt_at,receipt_by,result,payload_json,created_at) "
                  "VALUES(?,?,?,?,?,?,?)",
                  (hire_id, ver, receipt_at, me["id"], result, json.dumps(payload, ensure_ascii=False), ts))
        if result == "退回补正":
            c.execute("UPDATE hr_requests SET state=?, return_reason=?, updated_at=? WHERE id=?",
                      (new_state, core["return_reason"], ts, hire_id))
        else:
            c.execute("UPDATE hr_requests SET state=?, return_reason='', updated_at=? WHERE id=?",
                      (new_state, ts, hire_id))
        _audit(c, me["id"], action, "hr_request", hire_id, 1,
               "tool=%s;hire_id=%s;result=%s;version=%d;already_applied=false" % (name, hire_id, result, ver))
        c.commit()
    except Exception:
        c.rollback()
        _audit(c, me["id"], action, "hr_request", hire_id, 0, "internal_error")
        c.commit()
        return 500, {"error": "回执保存失败，已回滚", "code": "internal_error"}
    last = _latest_hire_receipt(c, hire_id)
    return 200, {"ok": True, "hire_id": hire_id, "version": ver, "result": result, "state": new_state,
                 "state_label": new_state, "config_version": row["config_version"], "already_applied": False,
                 "receipt": _receipt_public_hire(last)}


# ---------------- 入职同步（培训通过，同事务） ----------------
def _provision_cred_dir():
    env = (os.environ.get("OFFICE_PROVISION_CRED_DIR") or "").strip()
    if env:
        return os.path.abspath(env)
    return os.path.join(_ns("BASE"), "provision_tokens")


def _cred_file_path(uid):
    return os.path.join(_provision_cred_dir(), "%s.token" % uid)


def _cleanup_written(paths):
    """事务回滚时清理已落盘的凭据文件（多人入职时后续人选失败不残留）。"""
    for fp in list(paths or []):
        try:
            os.remove(fp)
        except Exception:
            pass


def _write_cred_file(uid, token):
    d = _provision_cred_dir()
    tmp = None
    try:
        os.makedirs(d, exist_ok=True)
        fp = _cred_file_path(uid)
        tmp = fp + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(token + "\n")
        os.replace(tmp, fp)
        try:
            os.chmod(fp, 0o600)
        except Exception:
            pass
        return True
    except Exception:
        if tmp:
            try:
                os.remove(tmp)
            except Exception:
                pass
        return False


def _pick_color(uid):
    return _COLORS[sum(ord(ch) for ch in uid) % len(_COLORS)]


def _onboard_one(c, cfg, hr_id, p, seq_idx, ts, actor="boss", written=None):
    """在事务内为一位人选建用户档案、占预留工位、provision 令牌；返回 (meta, err_obj)。"""
    et = cfg.get("employee_type", "formal") or "formal"
    uid = (p.get("alias") or "").lower()
    name = p.get("name") or ""
    role = p.get("role") or cfg.get("position") or ""
    dept = p.get("dept") or ""
    if c.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
        return None, (400, {"error": "花名/账号已存在：%s" % uid, "code": "duplicate_name",
                            "fields": [_fe("people[%d].alias" % seq_idx, "花名「%s」已占用" % (p.get("alias") or ""))]})
    slot = c.execute("SELECT * FROM slots WHERE dept=? AND kind='reserved' ORDER BY seq ASC, slot_id ASC LIMIT 1",
                     (dept,)).fetchone()
    if not slot:
        return None, (400, {"error": "部门「%s」没有可用预留工位" % dept, "code": "no_reserved_slot",
                            "fields": [_fe("people[%d].dept" % seq_idx, "该部门预留工位已用完")]})
    origin_sid = slot["slot_id"]
    new_sid = "OPC-" + uid.upper()
    join_at = (p.get("start_date") or "").strip() or _today()
    start_date = join_at
    color = _pick_color(uid)
    hire_id = hr_id
    temp = _obj(p.get("temp")) if et == "temp" else {}
    c.execute(
        "INSERT INTO users(id,name,alias,role,dept,color,is_boss,status,left_at,join_at,employee_type,"
        "temp_project,temp_deadline,temp_mentor,temp_task,exit_eval_status,gender,hire_id,token_status) "
        "VALUES(?,?,?,?,?,?,0,'active','',?,?,?,?,?,?,?,?,?,?)",
        (uid, name, p.get("alias") or "", role, dept, color, join_at, et,
         temp.get("project", ""), temp.get("deadline", ""), temp.get("mentor", ""), temp.get("task", ""),
         "待归档" if et == "temp" else "待归档", p.get("gender", "") or "", hire_id, ""))
    upd = c.execute("UPDATE slots SET slot_id=?, kind='active', user_id=?, origin_slot_id=? WHERE slot_id=? AND kind='reserved'",
                    (new_sid, uid, origin_sid, origin_sid))
    if upd.rowcount != 1:
        return None, (400, {"error": "预留工位占用失败", "code": "no_reserved_slot"})
    c.execute("INSERT OR IGNORE INTO status(user_id,value,source,updated_at) VALUES(?,?,?,?)", (uid, "", "", ""))
    # provision 个人 MCP 令牌：明文只写私有凭据目录；失败不阻塞入职（pending_binding）
    tok = _ns("issue_mcp_token")(c, uid, "R-329入职配置单 %s" % hire_id)
    if _write_cred_file(uid, tok["token"]):
        if written is not None:
            written.append(_cred_file_path(uid))
        token_status = "issued"
        c.execute("UPDATE users SET token_status=? WHERE id=?", (token_status, uid))
        _audit(c, "hr.provision", "hr.provision", "mcp_token", tok["token_id"], 1,
               "result=ok;uid=%s;token_id=%s" % (uid, tok["token_id"]))
        token_id = tok["token_id"]
    else:
        token_status = "pending_binding"
        c.execute("UPDATE users SET token_status=? WHERE id=?", (token_status, uid))
        c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by=? WHERE token_id=?", (ts, "hr.provision", tok["token_id"]))
        _audit(c, "hr.provision", "hr.provision", "mcp_token", tok["token_id"], 0, "cred_dir_unwritable")
        token_id = tok["token_id"]
    meta = {"hire_id": hire_id, "dept_code": slot["dept_code"] or "", "slot_id": new_sid,
            "origin_slot_id": origin_sid, "employee_type": et}
    meta_txt = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    _audit(c, actor, "roster.hire", "roster", uid, 1, meta_txt)
    if et == "temp":
        _audit(c, actor, "roster.temp_hire", "roster", uid, 1, meta_txt)
    chg = {"employee_name": name, "dept": dept, "slot_id": new_sid, "origin_slot_id": origin_sid,
           "hire_id": hire_id, "employee_type": et, "token_status": token_status, "result": "ok"}
    c.execute("INSERT INTO roster_changes(employee_id,action,protection_level,reason,meta_json,actor,created_at) "
              "VALUES(?,?,?,?,?,?,?)",
              (uid, "temp_hire" if et == "temp" else "hire", "none" if et == "temp" else "normal", "",
               json.dumps(chg, ensure_ascii=False), actor, ts))
    return {"uid": uid, "name": name, "alias": p.get("alias") or "", "role": role, "dept": dept,
            "slot_id": new_sid, "origin_slot_id": origin_sid, "token_status": token_status,
            "token_id": token_id, "start_date": start_date}, None


def _notes_has_retrain_date(notes):
    """notes 含补训日期（YYYY-MM-DD / M月D日）即视同已写补训安排。"""
    return bool(re.search(r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}月\d{1,2}日", notes or ""))


def _hr_tool_confirm_training(c, me, body):
    name = "hr_confirm_training"
    action = "hr.training.confirm"
    hire_id = _s(body.get("hire_id"))
    result = body.get("result")
    req_fields = []
    if not hire_id:
        req_fields.append(_fe("hire_id", "必填"))
    if result not in HR_TRAIN_RESULTS:
        req_fields.append(_fe("result", "result 只能是 " + "｜".join(HR_TRAIN_RESULTS)))
    training = body.get("training")
    if not isinstance(training, dict):
        req_fields.append(_fe("training", "training 必填且为对象"))
        training = {}
    if req_fields:
        return _mcp_fail(c, me, action, name, "missing_required", 400, "缺少必填参数或取值不合法",
                         fields=req_fields, ttype="mcp_tool")
    row, err = _assigned_hire(c, me, action, name, hire_id)
    if err:
        return err
    core = {"training": training, "return_reason": _s(body.get("return_reason"))[:500],
            "notes": _s(body.get("notes"))[:1000], "avatar_compliant": _obj(body.get("avatar_compliant"))}
    last = _latest_hire_receipt(c, hire_id)
    if last:
        lp = _loads(last["payload_json"], {})
        same = (lp.get("result") == result and lp.get("config_version") == row["config_version"]
                and all(lp.get(k) == v for k, v in core.items()))
        if same:
            _audit(c, me["id"], action, "hr_request", hire_id, 1,
                   "tool=%s;hire_id=%s;result=%s;version=%d;already_applied=true" % (name, hire_id, result, last["version"]))
            c.commit()
            return 200, {"ok": True, "hire_id": hire_id, "version": last["version"], "result": result,
                         "state": row["state"], "state_label": row["state"],
                         "config_version": row["config_version"], "already_applied": True,
                         "receipt": _receipt_public_hire(last)}
    if row["state"] != "培训中":
        return _mcp_fail(c, me, action, hire_id, "invalid_state", 409, "当前状态不是「培训中」，不能提交培训结果",
                         ttype="hr_request")
    gaps = []
    if result == "培训通过":
        if not _s(training.get("completed_at")):
            gaps.append(_fe("training.completed_at", "培训完成时间必填"))
        if not _s(training.get("material_version")):
            gaps.append(_fe("training.material_version", "培训材料版本必填"))
        pa = _obj(training.get("privacy_ack"))
        if not (_s(pa.get("at")) and _s(pa.get("where"))):
            gaps.append(_fe("training.privacy_ack", "隐私/数据告知知晓须填 at 与 where"))
        sa = _obj(training.get("secrecy_ack"))
        if not (_s(sa.get("at")) and _s(sa.get("where"))):
            gaps.append(_fe("training.secrecy_ack", "保密告知知晓须填 at 与 where"))
        ex = _obj(training.get("exam"))
        if ex.get("passed") is not True:
            gaps.append(_fe("training.exam.passed", "考核须通过（exam.passed=true）"))
        if training.get("conclusion") != "通过":
            gaps.append(_fe("training.conclusion", "培训结论须为字面量「通过」"))
        if _obj(body.get("avatar_compliant")).get("pass") is not True:
            gaps.append(_fe("avatar_compliant.pass", "头像合规须为 pass=true（最终回执须可见）"))
    else:
        if training.get("conclusion") != "不通过":
            gaps.append(_fe("training.conclusion", "培训不通过回执 conclusion 须为字面量「不通过」"))
        if not core["return_reason"] and not _notes_has_retrain_date(core["notes"]):
            gaps.append(_fe("return_reason", "培训不通过必须填写 return_reason（含补训安排），或在 notes 写明补训日期"))
    if gaps:
        return _mcp_fail(c, me, action, hire_id, "missing_required", 400, "培训回执缺少必填项", fields=gaps,
                         ttype="hr_request")
    ts = _now()
    receipt_at = _s(body.get("receipt_at"))[:40] or ts
    cfg = _loads(row["payload_json"], {})
    people = [p for p in _list(cfg.get("people")) if isinstance(p, dict)]
    if result == "培训不通过":
        payload = dict(core)
        payload["result"] = result
        payload["config_version"] = row["config_version"]
        try:
            c.execute("BEGIN IMMEDIATE")
            rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_hire_receipts WHERE hire_id=?", (hire_id,)).fetchone()
            ver = int(rv["v"] or 0) + 1
            c.execute("INSERT INTO hr_hire_receipts(hire_id,version,receipt_at,receipt_by,result,payload_json,created_at) "
                      "VALUES(?,?,?,?,?,?,?)",
                      (hire_id, ver, receipt_at, me["id"], result, json.dumps(payload, ensure_ascii=False), ts))
            reason_txt = core["return_reason"] or ("补训安排见备注：" + core["notes"])
            c.execute("UPDATE hr_requests SET state='退回补正', return_reason=?, updated_at=? WHERE id=?",
                      (reason_txt, ts, hire_id))
            _audit(c, me["id"], action, "hr_request", hire_id, 1,
                   "tool=%s;hire_id=%s;result=%s;onboarded=" % (name, hire_id, result))
            c.commit()
        except Exception:
            c.rollback()
            _audit(c, me["id"], action, "hr_request", hire_id, 0, "internal_error")
            c.commit()
            return 500, {"error": "回执保存失败，已回滚", "code": "internal_error"}
        last = _latest_hire_receipt(c, hire_id)
        return 200, {"ok": True, "hire_id": hire_id, "version": ver, "result": result, "state": "退回补正",
                     "state_label": "退回补正", "config_version": row["config_version"], "already_applied": False,
                     "onboarded": [], "receipt": _receipt_public_hire(last)}
    if not people:
        return _mcp_fail(c, me, action, hire_id, "missing_required", 400, "配置单没有可入职人选",
                         fields=[_fe("people", "至少 1 位人选")], ttype="hr_request")
    if (cfg.get("employee_type", "formal") or "formal") == "temp":
        # 第三道防并发闸门：pending 不计入名额，入职瞬间再核「在岗 temp 用户＋本单」≤3（超限 400、不转态、无半入职）
        exceeded, cap = _temp_quota_check(c, cfg, hire_id)
        if exceeded:
            return _mcp_fail(c, me, action, hire_id, "temp_quota_exceeded", 400,
                             "临时员工名额超限（单项目≤%d 且公司合计≤%d），无法入职" % (HR_TEMP_LIMIT, HR_TEMP_LIMIT),
                             fields=[_fe("temp", "当前公司合计 %d 人、项目 %s %d 人" % (
                                 cap["company_used"], cap["project"] or "-", cap["project_used"]))],
                             ttype="hr_request")
    onboarded = []
    written = []
    try:
        c.execute("BEGIN IMMEDIATE")
        for i, p in enumerate(people):
            meta, oerr = _onboard_one(c, cfg, hire_id, p, i, ts, actor=me["id"], written=written)
            if oerr:
                c.rollback()
                _cleanup_written(written)
                code = oerr[1].get("code", "internal_error")
                _audit(c, me["id"], action, "hr_request", hire_id, 0, code)
                c.commit()
                return oerr[0], oerr[1]
            onboarded.append(meta)
        rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_hire_receipts WHERE hire_id=?", (hire_id,)).fetchone()
        ver = int(rv["v"] or 0) + 1
        payload = dict(core)
        payload["result"] = result
        payload["config_version"] = row["config_version"]
        payload["onboarded"] = [x["uid"] for x in onboarded]
        c.execute("INSERT INTO hr_hire_receipts(hire_id,version,receipt_at,receipt_by,result,payload_json,created_at) "
                  "VALUES(?,?,?,?,?,?,?)",
                  (hire_id, ver, receipt_at, me["id"], result, json.dumps(payload, ensure_ascii=False), ts))
        # 同事务：待入职确认 → 已入职
        c.execute("UPDATE hr_requests SET state='待入职确认', updated_at=? WHERE id=?", (ts, hire_id))
        c.execute("UPDATE hr_requests SET state='已入职', hired_at=?, return_reason='', updated_at=? WHERE id=?",
                  (ts, ts, hire_id))
        et_cfg = cfg.get("employee_type", "formal") or "formal"
        _audit(c, me["id"], "hr.training_confirmed", "hr_request", hire_id, 1,
               "hire_id=%s;onboarded=%s;employee_type=%s;count=%d" % (
                   hire_id, ",".join(x["uid"] for x in onboarded), et_cfg, len(onboarded)))
        _audit(c, me["id"], action, "hr_request", hire_id, 1,
               "tool=%s;hire_id=%s;result=%s;onboarded=%s" % (name, hire_id, result, ",".join(x["uid"] for x in onboarded)))
        c.commit()
    except Exception:
        c.rollback()
        _cleanup_written(written)
        _audit(c, me["id"], action, "hr_request", hire_id, 0, "internal_error")
        c.commit()
        return 500, {"error": "入职同步失败，已回滚", "code": "internal_error"}
    last = _latest_hire_receipt(c, hire_id)
    return 200, {"ok": True, "hire_id": hire_id, "version": ver, "result": result, "state": "已入职",
                 "state_label": "已入职", "config_version": row["config_version"], "already_applied": False,
                 "onboarded": [{k: v for k, v in x.items() if k != "token_id"} for x in onboarded],
                 "receipt": _receipt_public_hire(last)}


def _hr_tool_offboard_receipt(c, me, body):
    name = "hr_submit_offboard_receipt"
    action = "hr.offboard.receipt"
    oid = _s(body.get("offboard_id"))
    if not oid:
        return _mcp_fail(c, me, action, name, "missing_required", 400, "缺少必填参数 offboard_id",
                         fields=[_fe("offboard_id", "必填：OFF-…")], ttype="roster")
    off, err = _assigned_offboard(c, me, action, name, oid)
    if err:
        return err
    uid = off["employee_id"]
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        return _mcp_fail(c, me, action, name, "not_assigned", 403, "离职单不存在或未分配给你", ttype="roster")
    cindy = body.get("cindy")
    if cindy is None:
        cindy = {}
    if not isinstance(cindy, dict):
        return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400, "cindy 必须是对象", ttype="roster")
    res_in = body.get("result")
    allowed_results = _ns("HR_RECEIPT_RESULTS")
    if "result" in body and res_in is not None:
        if not isinstance(res_in, str) or res_in not in allowed_results:
            return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400,
                             "result 只能是 " + "｜".join(allowed_results), ttype="roster")
    mode_val = str(cindy.get("partner_disable_mode") or "").strip()
    if mode_val and mode_val not in ("pending", "client_manual", "host_api"):
        return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400,
                         "partner_disable_mode 只能是 pending|client_manual|host_api", ttype="roster")
    session_stopped = cindy.get("session_stopped") is True
    partner_disabled = cindy.get("partner_disabled") is True
    if partner_disabled and not session_stopped:
        return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400,
                         "事实组合矛盾：partner_disabled=true 时 session_stopped 必须为 true", ttype="roster")
    fact = {
        "session_stopped": session_stopped,
        "session_stop_at": str(cindy.get("session_stop_at") or "").strip(),
        "partner_disabled": partner_disabled,
        "partner_disable_mode": str(cindy.get("partner_disable_mode") or "").strip(),
        "partner_disabled_by": str(cindy.get("partner_disabled_by") or "").strip(),
        "partner_disabled_at": str(cindy.get("partner_disabled_at") or "").strip(),
        "abnormal_reason": str(cindy.get("abnormal_reason") or "").strip(),
        "note": str(cindy.get("note") or "").strip(),
    }
    derived_result = allowed_results[0] if partner_disabled else (allowed_results[1] if session_stopped else allowed_results[2])
    if "result" in body and res_in is not None and res_in != derived_result:
        return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400, "result 与事实派生结果不一致", ttype="roster")
    if fact["abnormal_reason"]:
        cindy_status = "异常"
    elif partner_disabled:
        cindy_status = "伙伴已停用"
    elif session_stopped:
        cindy_status = "部分完成·待宿主处理"
    else:
        cindy_status = _ns("HR_RECEIPT_RESULTS")[2]
    cindy_disabled_at = fact["partner_disabled_at"] if partner_disabled else ""
    actions_in = body.get("actions")
    if actions_in is None:
        actions = []
    elif isinstance(actions_in, list):
        if any(not isinstance(x, str) for x in actions_in):
            return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400, "actions 必须是字符串数组（不允许非字符串项）", ttype="roster")
        actions = [x[:40] for x in actions_in]
    else:
        return _mcp_fail(c, me, action, name, "receipt_inconsistent", 400, "actions 必须是字符串数组", ttype="roster")
    notes = _s(body.get("notes"))[:500]
    receipt_no = _s(body.get("receipt_no"))[:80]
    core = {"actions": actions, "cindy": dict(fact, notes=notes), "receipt_no": receipt_no}
    last = c.execute("SELECT * FROM hr_receipts WHERE offboard_id=? ORDER BY version DESC LIMIT 1", (oid,)).fetchone()
    if last:
        try:
            l_cindy = json.loads(last["cindy_json"] or "{}")
            l_actions = json.loads(last["actions_json"] or "[]")
        except Exception:
            l_cindy, l_actions = {}, []
        if l_cindy == core["cindy"] and l_actions == actions and (last["receipt_no"] or "") == receipt_no and last["result"] == derived_result:
            _audit(c, me["id"], action, "roster", uid, 1,
                   "tool=%s;result=%s;version=%d;already_applied=true" % (name, derived_result, last["version"]))
            c.commit()
            receipts = [_hr_receipt_public_local(r) for r in c.execute(
                "SELECT * FROM hr_receipts WHERE offboard_id=? ORDER BY version ASC", (oid,)).fetchall()]
            return 200, {"ok": True, "offboard_id": oid, "employee_id": uid, "version": last["version"],
                         "result": derived_result, "cindy_status": last["cindy_status"] or cindy_status,
                         "cindy_disabled_at": last["cindy_disabled_at"] or cindy_disabled_at,
                         "already_applied": True, "receipt": receipts[-1] if receipts else {}, "receipts": receipts}
    receipt_at = _s(body.get("receipt_at"))[:40] or _now()
    receipt_by = me["id"]  # 服务端按令牌身份记，不接受自报
    ts = _now()
    try:
        c.execute("BEGIN IMMEDIATE")
        rv = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_receipts WHERE offboard_id=?", (oid,)).fetchone()
        ver = int(rv["v"] or 0) + 1
        cindy_json = json.dumps(core["cindy"], ensure_ascii=False)
        actions_json = json.dumps(actions, ensure_ascii=False)
        c.execute(
            "INSERT INTO hr_receipts(offboard_id,version,receipt_at,receipt_by,receipt_no,result,actions_json,"
            "cindy_json,cindy_status,cindy_disabled_at,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (oid, ver, receipt_at, receipt_by, receipt_no, derived_result, actions_json, cindy_json,
             cindy_status, cindy_disabled_at, ts))
        c.execute("UPDATE hr_offboards SET cindy_status=?, cindy_disabled_at=? WHERE id=?",
                  (cindy_status, cindy_disabled_at, oid))
        meta = {
            "employee_name": u["name"] or uid, "dept": u["dept"] or "", "slot_id": off["slot_id"] or "",
            "result": derived_result, "receipt_version": ver, "session_stopped": session_stopped,
            "partner_disabled": partner_disabled, "abnormal": bool(fact["abnormal_reason"]),
            "actions": actions, "offboard_id": oid,
        }
        c.execute("INSERT INTO roster_changes(employee_id,action,protection_level,reason,meta_json,actor,created_at) "
                  "VALUES(?,?,?,?,?,?,?)",
                  (uid, "cindy_receipt", off["protection_level"] or "", "", json.dumps(meta, ensure_ascii=False),
                   me["id"], ts))
        detail = "tool=%s;result=%s;version=%d;session_stopped=%s;partner_disabled=%s;abnormal=%s;actions=%d;already_applied=false" % (
            name, derived_result, ver, "true" if session_stopped else "false",
            "true" if partner_disabled else "false", "true" if fact["abnormal_reason"] else "false", len(actions))
        _audit(c, me["id"], action, "roster", uid, 1, detail)
        c.commit()
    except Exception:
        c.rollback()
        _audit(c, me["id"], action, "roster", uid, 0, "internal_error")
        c.commit()
        return 500, {"error": "回执保存失败，已回滚", "code": "internal_error"}
    receipts = [_hr_receipt_public_local(r) for r in c.execute(
        "SELECT * FROM hr_receipts WHERE offboard_id=? ORDER BY version ASC", (oid,)).fetchall()]
    return 200, {"ok": True, "offboard_id": oid, "employee_id": uid, "version": ver, "result": derived_result,
                 "cindy_status": cindy_status, "cindy_disabled_at": cindy_disabled_at,
                 "already_applied": False, "receipt": receipts[-1] if receipts else {}, "receipts": receipts}


def mcp_call(c, me, name, body):
    """5 个 hr_* 工具入口（在 server._mcp_call 内被调用，_AUDIT_TOOL_CTX.tool 已由调用方置好）。"""
    guard = _tool_guard(c, me, name)
    if guard:
        return guard
    if not isinstance(body, dict):
        body = {}
    sr = _mcp_self_report(c, me, name, body)
    if sr:
        return sr
    if name == "hr_list_requests":
        return _hr_tool_list(c, me, body)
    if name == "hr_get_request":
        return _hr_tool_get(c, me, body)
    if name == "hr_submit_setup":
        return _hr_tool_setup(c, me, body)
    if name == "hr_confirm_training":
        return _hr_tool_confirm_training(c, me, body)
    if name == "hr_submit_offboard_receipt":
        return _hr_tool_offboard_receipt(c, me, body)
    return 404, {"error": "工具不存在", "code": "not_found"}


# ---------------- 5 个工具定义（/mcp tools/list ＋ /api/mcp 文档；mcp_adapter.py 同步） ----------------
def tool_defs():
    cindy_schema = {"type": "object", "properties": {
        "display_name": {"type": "string"}, "alias": {"type": "string"}, "created": {"type": "boolean"},
        "fail_reason": {"type": "string"}, "created_at": {"type": "string"}}}
    temp_obj = lambda: {"type": "object"}
    return [
        {"name": "hr_list_requests",
         "description": "HRBP 列出分配给自己的招聘配置单与离职待办（仅 HRBP 本人令牌）",
         "inputSchema": {"type": "object", "properties": {
             "type": {"type": "string", "enum": ["hire", "offboard"]}, "status": {"type": "string"}},
             "required": [], "additionalProperties": False}},
        {"name": "hr_get_request",
         "description": "HRBP 读取单张招聘配置单或离职单详情与回执版本（仅 HRBP 本人令牌）",
         "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}},
                         "required": ["id"], "additionalProperties": False}},
        {"name": "hr_submit_setup",
         "description": "HRBP 保存配置进度或提交配置完成回执（配置中/退回补正/配置完成待培训）；配置完成待培训须 personal-master 与岗位专属 Skill 已配且已验证",
         "inputSchema": {"type": "object", "properties": {
             "hire_id": {"type": "string"},
             "result": {"type": "string", "enum": list(HR_SETUP_RESULTS)},
             "config_version": {"type": "integer"}, "accepted_at": {"type": "string"},
             "receipt_at": {"type": "string"}, "cindy": cindy_schema,
             "model_permission_result": {"type": "string"},
             "skills": {"type": "array", "items": {"type": "object"}},
             "training": temp_obj(), "avatar_compliant": temp_obj(),
             "seat_actual": {"type": "string"}, "start_date": {"type": "string"},
             "diff_note": {"type": "string"}, "return_reason": {"type": "string"},
             "notes": {"type": "string"}},
             "required": ["hire_id", "result"], "additionalProperties": False}},
        {"name": "hr_confirm_training",
         "description": "HRBP 提交培训结果（培训通过/培训不通过）；培训通过须附知晓记录、考核通过与 avatar_compliant.pass=true（conclusion 字面量 通过|不通过），随后平台同事务自动入职",
         "inputSchema": {"type": "object", "properties": {
             "hire_id": {"type": "string"},
             "result": {"type": "string", "enum": list(HR_TRAIN_RESULTS)},
             "training": temp_obj(), "receipt_at": {"type": "string"},
             "avatar_compliant": temp_obj(),
             "return_reason": {"type": "string"}, "notes": {"type": "string"}},
             "required": ["hire_id", "result", "training"], "additionalProperties": False}},
        {"name": "hr_submit_offboard_receipt",
         "description": "HRBP 提交离职单的 Cindy 停用回执（服务端派生三档结果/同步状态，版本只追加，仅 HRBP 本人令牌）",
         "inputSchema": {"type": "object", "properties": {
             "offboard_id": {"type": "string"}, "receipt_at": {"type": "string"},
             "actions": {"type": "array", "items": {"type": "string"}},
             "cindy": temp_obj(), "receipt_no": {"type": "string"}, "notes": {"type": "string"},
             "result": {"type": "string"}},
             "required": ["offboard_id"], "additionalProperties": False}},
    ]


# 提前把「4 节点审批链节点名」注入 server 命名空间（首个节点标签随 bossLabel 动态生成）
def temp_nodes(boss_name):
    return ("申请方", "HRBP评估", "三方共决", "%s逐人确认" % boss_name)
