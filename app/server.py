# -*- coding: utf-8 -*-
"""OPC 办公平台（独立默认端口 8792 / 独立 SQLite：office_prod.db）
仅本机使用（127.0.0.1）：默认按配置/Cindy 注入的名册建立组织基础（无内置名册；无配置时仅默认「负责人」），不生成演示业务种子；
演示种子仅在显式设置 OFFICE_DEMO_SEED=1 时生成（供回归测试用）。
运行：python server.py  → http://127.0.0.1:8792
环境变量（1.0 变量优先，兼容旧变量）：
    OFFICE_V10_PORT / OFFICE_V03_PORT  端口，默认 8792
    OFFICE_V10_DB   / OFFICE_V03_DB    数据文件，默认 app/office_prod.db
    OFFICE_DEMO_SEED=1                 显式开启演示种子（默认关闭：正式空库）
    OFFICE_STAFF_MODE=1                显式开启本机运维登录（允许员工/治理员等非负责人身份登录，默认关闭）
"""
import base64
import copy
import hashlib
import io
import json
import mimetypes
import os
import pathlib
import re
import secrets
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

try:
    import v11
except Exception:  # 兼容按文件路径加载 server.py（importlib 场景下 app 不在 sys.path）
    import importlib.util as _ilu
    _spec_v11 = _ilu.spec_from_file_location("v11", os.path.join(os.path.dirname(os.path.abspath(__file__)), "v11.py"))
    v11 = _ilu.module_from_spec(_spec_v11)
    _spec_v11.loader.exec_module(v11)
    sys.modules["v11"] = v11

try:
    MOD = sys.modules[__name__]
except KeyError:  # importlib 按文件加载时未注册 sys.modules：用全局命名空间代理
    class _ModProxy(object):
        def __getattr__(self, name):
            return globals()[name]
    MOD = _ModProxy()

try:
    import cindy_direct
except Exception:
    cindy_direct = None

# R-329 M2/M3＋R-314：招员工配置单与 HRBP 回执模块（bind(globals()) 在文件末尾；不可用时退化为 404/不开放）
_HERE_DIR = os.path.dirname(os.path.abspath(__file__))
if _HERE_DIR not in sys.path:
    sys.path.insert(0, _HERE_DIR)
try:
    import hr_m23
except Exception:
    hr_m23 = None

BASE = os.path.dirname(os.path.abspath(__file__))
HOST = "127.0.0.1"
OFFICE_DEMO_SEED = (os.environ.get("OFFICE_DEMO_SEED") or "").strip().lower() in ("1", "true", "yes", "on")
STAFF_MODE = (os.environ.get("OFFICE_STAFF_MODE") or "").strip().lower() in ("1", "true", "yes", "on")


def _env_first(*names):
    for name in names:
        value = (os.environ.get(name) or "").strip()
        if value:
            return value
    return ""


# ---------------- R-317 统一配置（office.config.json，schemaVersion 1） ----------------
DEFAULT_MEMBERS = []
DEFAULT_BOSS_MEMBER = {"id": "boss", "name": "负责人", "alias": "", "role": "负责人", "dept": "—", "color": "#1d2521", "is_boss": True}
DEFAULT_MEMBERS_ALL = DEFAULT_MEMBERS + [DEFAULT_BOSS_MEMBER]
DEFAULT_CONFIG = {
    "schemaVersion": 1,
    "company": {"name": "OPC", "nameEn": "", "shortName": "OPC"},
    "platform": {"title": "办公平台", "edition": "", "seal": "O", "bossLabel": "负责人"},
    "server": {"port": 8792, "statusExpireMinutes": 120},
    "departments": [],
    "members": DEFAULT_MEMBERS_ALL,
}
_CONFIG_RAW = _env_first("OFFICE_CONFIG") or os.path.join(BASE, "office.config.json")
CONFIG_PATH = os.path.abspath(_CONFIG_RAW)
CONFIG_DEFAULTS_PATH = os.path.join(BASE, "office.config.defaults.json")
CONFIG_LOCK = threading.Lock()


def _has_control_chars(text):
    for ch in text:
        if ord(ch) < 32 or ord(ch) == 127 or ch in ("\u2028", "\u2029"):
            return True
    return False


def _validate_company_name(raw):
    """公司名称校验：trim 后 2–40 字符，不含换行/控制字符与 < >。返回 (clean, code, error)。"""
    if raw is None:
        raw = ""
    if not isinstance(raw, str):
        return "", "COMPANY_NAME_INVALID", "公司名称格式不正确（需为 2–40 个字的文本）"
    if _has_control_chars(raw):
        return "", "COMPANY_NAME_INVALID", "公司名称不能包含换行或控制字符"
    name = raw.strip()
    if not name:
        return "", "COMPANY_NAME_TOO_SHORT", "公司名称不能为空（2–40 个字）"
    n = len(name)
    if n < 2:
        return "", "COMPANY_NAME_TOO_SHORT", "公司名称至少需要 2 个字（当前 %d 字）" % n
    if n > 40:
        return "", "COMPANY_NAME_TOO_LONG", "公司名称最多 40 个字（当前 %d 字）" % n
    if any(ch in name for ch in "<>"):
        return "", "COMPANY_NAME_INVALID", "公司名称不能包含 < 或 > 字符"
    return name, None, None


# ---------------- R-328 系统配置页：可编辑字段定义与校验 ----------------
EDITABLE_CONFIG_FIELDS = [
    ("company", "name"), ("company", "nameEn"), ("company", "shortName"),
    ("platform", "title"), ("platform", "edition"), ("platform", "seal"), ("platform", "bossLabel"),
]
DEFAULT_HR_HARD_ROLES = ("董事会秘书", "总经理", "HRBP", "技术负责人")
DEFAULT_HR_SECOND_ROLES = ("产品经理", "项目经理", "美术总监", "游戏制作人")
HR_HARD_FIELD = "hr.protection.hard_uids"
HR_SECOND_FIELD = "hr.protection.second_uids"


def _default_hr_protection(members):
    """安装默认保护名单：按配置名册角色推导（hard 4 角色＋second 4 角色，按角色顺序取名册首个匹配）；未命中时按名册前 4/次 4 兜底。不写死成员 uid。"""
    norm = []
    for m in (members or []):
        if isinstance(m, dict):
            norm.append({"id": m.get("id"), "role": m.get("role") or "", "is_boss": bool(m.get("is_boss"))})
        elif isinstance(m, (tuple, list)) and len(m) >= 7:
            norm.append({"id": m[0], "role": m[3] or "", "is_boss": bool(m[6])})
    partners = [m for m in norm if m.get("id") and not m.get("is_boss")]

    def _pick(roles):
        out = []
        for key in roles:
            for m in partners:
                if key in (m.get("role") or "") and m["id"] not in out:
                    out.append(m["id"])
                    break
        return out

    hard = _pick(DEFAULT_HR_HARD_ROLES)
    second = [u for u in _pick(DEFAULT_HR_SECOND_ROLES) if u not in hard]
    if not hard and not second:
        ids = [m["id"] for m in partners]
        hard, second = ids[:4], ids[4:8]
    return {"hard_uids": hard, "second_uids": second}


def _clean_uid_list(raw):
    """校验 uid 列表：必须为数组、元素为非空字符串，trim 后保序去重。返回 (clean_list, err_message)。"""
    if not isinstance(raw, list):
        return None, "必须为成员 ID 数组"
    out = []
    seen = set()
    for x in raw:
        if not isinstance(x, str):
            return None, "名单只能包含非空成员 ID"
        u = x.strip()
        if not u:
            return None, "名单只能包含非空成员 ID"
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out, None


_RE_NAMEEN = re.compile(r"^[A-Za-z0-9 &.,'\-]*$")
_RE_SHORTNAME = re.compile(r"^[0-9A-Za-z\u4e00-\u9fff]*$")
_RE_EDITION = re.compile(r"^[0-9A-Za-z\u4e00-\u9fff .·\-]{1,20}$")
_RE_SEAL = re.compile(r"^[\u4e00-\u9fffA-Za-z]$")
_RE_BOSSLABEL = re.compile(r"^[0-9A-Za-z\u4e00-\u9fff]{2,10}$")


def _field_error(field, code, message):
    return {"field": field, "code": code, "message": message}


def _validate_config_field(section, key, raw):
    """校验单个 R-328 可编辑配置字段。返回 (clean_value, err_dict_or_None)。"""
    field = "%s.%s" % (section, key)
    if raw is None or not isinstance(raw, str):
        return None, _field_error(field, "invalid_type", "请输入文本")
    if _has_control_chars(raw):
        return None, _field_error(field, "invalid_chars", "不能包含换行或控制字符")
    val = raw.strip()
    if (section, key) == ("company", "name"):
        clean, code, err = _validate_company_name(raw)
        if code == "COMPANY_NAME_TOO_SHORT":
            return None, _field_error(field, "required", "公司名称为必填项（2–40 个字）")
        if code == "COMPANY_NAME_TOO_LONG":
            return None, _field_error(field, "too_long", "公司名称最多 40 个字（当前 %d 字）" % len(val))
        if code:
            return None, _field_error(field, "invalid_chars", err)
        return clean, None
    if (section, key) == ("company", "nameEn"):
        if len(val) > 60:
            return None, _field_error(field, "too_long", "公司英文名最多 60 个字符（当前 %d）" % len(val))
        if val and len(val) < 2:
            return None, _field_error(field, "too_short", "公司英文名需为 2–60 个字符（当前 %d）" % len(val))
        if val and not _RE_NAMEEN.match(val):
            return None, _field_error(field, "invalid_format", "公司英文名只能包含英文字母、数字、空格及 & . , - ' 等常见标点")
        return val, None
    if (section, key) == ("company", "shortName"):
        if len(val) > 12:
            return None, _field_error(field, "too_long", "公司简称最多 12 个字（当前 %d 字）" % len(val))
        if val and len(val) < 2:
            return None, _field_error(field, "too_short", "公司简称需为 2–12 个字（当前 %d 字）" % len(val))
        if val and not _RE_SHORTNAME.match(val):
            return None, _field_error(field, "invalid_format", "公司简称只能包含中文、字母或数字")
        return val, None
    if (section, key) == ("platform", "title"):
        if not val:
            return None, _field_error(field, "required", "平台标题为必填项（2–20 字）")
        if len(val) < 2 or len(val) > 20:
            return None, _field_error(field, "too_short" if len(val) < 2 else "too_long", "平台标题需为 2–20 字（当前 %d 字）" % len(val))
        if any(ch in val for ch in "<>"):
            return None, _field_error(field, "invalid_chars", "平台标题不能包含 < 或 > 字符")
        return val, None
    if (section, key) == ("platform", "edition"):
        if not val:
            return "", None  # 选填：空串保存时归一为安装默认值；加载时空按默认
        if not _RE_EDITION.match(val):
            return None, _field_error(field, "invalid_format", "版本显示需为 1–20 个字符（数字、字母、中文、空格、. · -）")
        return val, None
    if (section, key) == ("platform", "seal"):
        if not val:
            return None, _field_error(field, "required", "印章字为必填项（1 个汉字或字母）")
        if not _RE_SEAL.match(val):
            return None, _field_error(field, "invalid_format", "印章字只能是 1 个汉字或字母")
        return val, None
    if (section, key) == ("platform", "bossLabel"):
        if not val:
            return None, _field_error(field, "required", "老板称谓为必填项（2–10 字）")
        if not _RE_BOSSLABEL.match(val):
            return None, _field_error(field, "invalid_format", "老板称谓需为 2–10 个字（中文、字母或数字）")
        return val, None
    return None, _field_error(field, "unknown_field", "不支持的配置字段")


def _editable_subset(cfg):
    out = {"company": {}, "platform": {}}
    for sec, key in EDITABLE_CONFIG_FIELDS:
        out[sec][key] = (cfg.get(sec) or {}).get(key, "")
    return out


# R-328 内置中性开源默认（defaults 文件缺失或字段非法时的回退；不写死本安装品牌/称谓）
NEUTRAL_INSTALL_DEFAULTS = {
    "company": {"name": "OPC", "nameEn": "", "shortName": "OPC"},
    "platform": {"title": "办公平台", "edition": "", "seal": "O", "bossLabel": "负责人"},
}


def _load_install_defaults():
    """R-328 只读安装默认值：app/office.config.defaults.json；缺失/非法字段回退内置中性开源默认。"""
    fallback = copy.deepcopy(NEUTRAL_INSTALL_DEFAULTS)
    try:
        if os.path.isfile(CONFIG_DEFAULTS_PATH):
            with open(CONFIG_DEFAULTS_PATH, "r", encoding="utf-8-sig") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                out = {"company": {}, "platform": {}}
                for sec, key in EDITABLE_CONFIG_FIELDS:
                    src = raw.get(sec) if isinstance(raw.get(sec), dict) else {}
                    v = src.get(key, fallback[sec][key])
                    clean, err = _validate_config_field(sec, key, v)
                    out[sec][key] = fallback[sec][key] if err else clean
                return out
    except Exception:
        pass
    return fallback


def _clean_text(val, max_len):
    if not isinstance(val, str):
        return None
    text = val.strip()
    if not text or len(text) > max_len or _has_control_chars(text):
        return None
    return text


_CUSTOM_ROLE_RE = re.compile(r"^r-[0-9a-f]{4}$")


def _validate_members(raw):
    if not isinstance(raw, list) or not raw:
        return None
    out = []
    seen = set()
    boss_count = 0
    for item in raw:
        if not isinstance(item, dict):
            return None
        uid = item.get("id")
        if not isinstance(uid, str) or not uid.strip():
            return None
        uid = uid.strip()
        if uid in seen:
            return None
        seen.add(uid)
        rec = {"id": uid}
        for key in ("name", "role", "dept", "color"):
            val = item.get(key)
            if not isinstance(val, str) or not val.strip() or _has_control_chars(val):
                return None
            rec[key] = val.strip()
        alias = item.get("alias", "")
        if alias is None:
            alias = ""
        if not isinstance(alias, str) or _has_control_chars(alias):
            return None
        rec["alias"] = alias.strip()
        if "perm" in item:
            pv = item.get("perm")
            if not isinstance(pv, str) or (pv.strip() not in ("partner", "hrbp", "governor") and not _CUSTOM_ROLE_RE.match(pv.strip())):
                return None
            rec["perm"] = pv.strip()
        if "active" in item:
            if not isinstance(item.get("active"), bool):
                return None
            rec["active"] = item.get("active")
        if "seat" in item:
            sv = item.get("seat", "")
            if sv is None:
                sv = ""
            if not isinstance(sv, str) or len(sv) > 20 or _has_control_chars(sv):
                return None
            rec["seat"] = sv.strip()
        if "joinedAt" in item:
            jv = item.get("joinedAt", "")
            if jv is None:
                jv = ""
            if not isinstance(jv, str) or len(jv) > 20 or _has_control_chars(jv):
                return None
            rec["joinedAt"] = jv.strip()
        if "avatar" in item:
            av = item.get("avatar", "")
            if av is None:
                av = ""
            if not isinstance(av, str) or av.strip() not in ("", "png", "jpg", "webp", "placeholder"):
                return None
            rec["avatar"] = av.strip()
        if "updatedAt" in item:
            uv = item.get("updatedAt", 0)
            if isinstance(uv, bool) or not isinstance(uv, int) or uv < 0:
                return None
            rec["updatedAt"] = uv
        for _ck in ("cindyAvatar", "cindyAvatarColor", "cindyStatus"):
            if _ck in item:
                _cv = item.get(_ck, "")
                if _cv is None:
                    _cv = ""
                if not isinstance(_cv, str) or len(_cv) > 200 or _has_control_chars(_cv):
                    return None
                rec[_ck] = _cv
        if "cindyVersion" in item:
            _cv = item.get("cindyVersion", 0)
            if isinstance(_cv, bool) or not isinstance(_cv, int) or _cv < 0:
                return None
            rec["cindyVersion"] = _cv
        is_boss = item.get("is_boss", False)
        if isinstance(is_boss, bool):
            ib = is_boss
        elif isinstance(is_boss, int) and is_boss in (0, 1):
            ib = bool(is_boss)
        else:
            return None
        rec["is_boss"] = ib
        if ib:
            if uid != "boss":
                return None
            boss_count += 1
        elif uid == "boss":
            return None
        out.append(rec)
    if boss_count != 1:
        return None
    return out


def _validate_departments(raw, member_ids):
    if not isinstance(raw, list):
        return None
    if not raw:
        return []
    out = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        members = item.get("members")
        if not isinstance(name, str) or not name.strip() or _has_control_chars(name):
            return None
        name = name.strip()
        if name in seen:
            return None
        seen.add(name)
        if not isinstance(members, list):
            return None
        mids = []
        for m in members:
            if not isinstance(m, str) or m not in member_ids or m in mids:
                return None
            mids.append(m)
        out.append({"name": name, "members": mids})
    return out


def _with_default_hr(cfg):
    """兜底配置补默认 hr.protection（安装默认 4+4 按名册非负责人成员过滤）。"""
    members = cfg.get("members", [])
    cfg["hr"] = {"protection": _default_hr_protection(members)}
    return cfg


def _load_config_file():
    """读取并逐字段合并配置（schemaVersion 1）。返回 (config, warnings, cindy_activity_db)。
    缺字段/子字段用默认值补；文件缺失或 JSON 解析失败/字段非法 → 该部分用默认值 + warning；不自动覆盖坏文件。
    """
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    extra_cindy_db = ""
    if not os.path.isfile(CONFIG_PATH):
        return _with_default_hr(cfg), ["未找到配置文件，已使用默认配置"], ""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
            raw = json.load(f)
    except Exception as exc:
        return _with_default_hr(cfg), ["配置文件格式错误，无法解析，已使用默认配置（%s）" % type(exc).__name__], ""
    if not isinstance(raw, dict):
        return _with_default_hr(cfg), ["配置文件顶层必须是 JSON 对象，已使用默认配置"], ""
    warnings = []

    def _merge_section(sec_key, field_specs):
        raw_sec = raw.get(sec_key)
        if raw_sec is None:
            return
        if not isinstance(raw_sec, dict):
            warnings.append("配置项 %s 不合法（应为对象），已使用默认值" % sec_key)
            return
        for fkey, max_len in field_specs:
            if fkey not in raw_sec:
                continue
            val = _clean_text(raw_sec.get(fkey), max_len)
            if val is None:
                warnings.append("配置项 %s.%s 不合法，已使用默认值「%s」" % (sec_key, fkey, DEFAULT_CONFIG[sec_key][fkey]))
            else:
                cfg[sec_key][fkey] = val

    # company.name 单独按 2–20 字校验
    raw_company = raw.get("company")
    if raw_company is not None and not isinstance(raw_company, dict):
        warnings.append("配置项 company 不合法（应为对象），已使用默认值")
        raw_company = None
    if isinstance(raw_company, dict):
        if "name" in raw_company:
            name, code, err = _validate_company_name(raw_company.get("name"))
            if code:
                warnings.append("配置项 company.name 不合法（%s），已使用默认值「%s」" % (err, DEFAULT_CONFIG["company"]["name"]))
            else:
                cfg["company"]["name"] = name
        for fkey in ("nameEn", "shortName"):
            if fkey not in raw_company:
                continue
            rv = raw_company.get(fkey)
            clean, err = _validate_config_field("company", fkey, rv)
            if err:
                warnings.append("配置项 company.%s 不合法，已使用默认值「%s」" % (fkey, DEFAULT_CONFIG["company"][fkey]))
            else:
                cfg["company"][fkey] = clean  # R-328：选填空串存 ""

    raw_platform = raw.get("platform")
    if raw_platform is not None and not isinstance(raw_platform, dict):
        warnings.append("配置项 platform 不合法（应为对象），已使用默认值")
    elif isinstance(raw_platform, dict):
        # R-328：与保存校验共用 _validate_config_field；非法项回退默认并告警；edition 为空按默认（不告警）
        for fkey in ("title", "edition", "seal", "bossLabel"):
            if fkey not in raw_platform:
                continue
            rv = raw_platform.get(fkey)
            if fkey == "edition" and isinstance(rv, str) and rv.strip() == "":
                continue
            clean, err = _validate_config_field("platform", fkey, rv)
            if err:
                warnings.append("配置项 platform.%s 不合法，已使用默认值「%s」" % (fkey, DEFAULT_CONFIG["platform"][fkey]))
            else:
                cfg["platform"][fkey] = clean

    raw_server = raw.get("server")
    if raw_server is not None and not isinstance(raw_server, dict):
        warnings.append("配置项 server 不合法（应为对象），已使用默认值")
    elif isinstance(raw_server, dict):
        for key, desc in (("port", "1–65535 的整数"), ("statusExpireMinutes", "正整数（分钟）")):
            if key not in raw_server:
                continue
            pv = raw_server.get(key)
            if isinstance(pv, bool):
                pv = None
            elif isinstance(pv, str) and pv.strip().isdigit():
                pv = int(pv.strip())
            hi = 65535 if key == "port" else 525600
            lo = 1
            if isinstance(pv, int) and lo <= pv <= hi:
                cfg["server"][key] = pv
            else:
                warnings.append("配置项 server.%s 不合法（应为 %s），已使用默认值 %s" % (key, desc, DEFAULT_CONFIG["server"][key]))

    # members（12 位伙伴 + 负责人 13 条，带 is_boss）/ departments（只列 12 位伙伴）
    if "members" in raw:
        members = _validate_members(raw.get("members"))
        if members:
            cfg["members"] = members
        else:
            warnings.append("配置项 members 结构不合法（需含唯一 id/name/role/dept/color/is_boss 且包含 boss），已使用默认名册")
    partner_ids = {m["id"] for m in cfg["members"] if not m.get("is_boss")}
    if "departments" in raw:
        depts = _validate_departments(raw.get("departments"), partner_ids)
        if depts is not None:
            cfg["departments"] = depts
        else:
            warnings.append("配置项 departments 结构不合法（需为部门名与成员 id 列表，成员须在 12 位伙伴 members 中），已使用默认值")
    effective_ids = {m["id"] for m in cfg["members"] if not m.get("is_boss")}
    if not all(all(m in effective_ids for m in d["members"]) for d in cfg["departments"]):
        cfg["members"] = copy.deepcopy(DEFAULT_MEMBERS_ALL)
        cfg["departments"] = copy.deepcopy(DEFAULT_CONFIG["departments"])
        warnings.append("配置项 departments 与 members 不一致（成员不在名册中），名册与部门已回退默认值")

    # R-328/CFG-10 人事保护名单（缺省：安装默认 4+4 按配置名册实际非负责人成员过滤；非法回退默认并告警）
    _partner_ids = [m["id"] for m in cfg["members"] if not m.get("is_boss")]
    _partner_set = set(_partner_ids)
    _def_prot = _default_hr_protection(cfg["members"])
    hr_cfg = {"protection": {"hard_uids": list(_def_prot["hard_uids"]), "second_uids": list(_def_prot["second_uids"])}}
    if "hr" in raw and raw.get("hr") is not None:
        raw_hr = raw.get("hr")
        if isinstance(raw_hr, dict):
            for k, v in raw_hr.items():
                if k != "protection":
                    hr_cfg[k] = copy.deepcopy(v)
            if "protection" in raw_hr:
                rp = raw_hr.get("protection")
                ok_p = False
                if isinstance(rp, dict) and "hard_uids" in rp and "second_uids" in rp:
                    h_raw, h_err = _clean_uid_list(rp.get("hard_uids"))
                    s_raw, s_err = _clean_uid_list(rp.get("second_uids"))
                    if h_err is None and s_err is None and h_raw and s_raw and not (set(h_raw) & set(s_raw)) \
                            and all(u in _partner_set for u in h_raw + s_raw):
                        hr_cfg["protection"] = {"hard_uids": h_raw, "second_uids": s_raw}
                        ok_p = True
                if not ok_p:
                    warnings.append("配置项 hr.protection 不合法，已使用默认值")
        else:
            warnings.append("配置项 hr 不合法（应为对象），已使用默认值")
    cfg["hr"] = hr_cfg
    if "schemaVersion" in raw and raw.get("schemaVersion") != 1:
        warnings.append("配置项 schemaVersion 不是受支持的 1，已按 schemaVersion 1 默认结构加载")
    cfg["schemaVersion"] = 1

    # R-322 可选：Cindy 活动库路径（仅服务端读取，不进 GET /api/config 公开配置）
    cdb = raw.get("cindy_activity_db")
    if isinstance(cdb, str) and cdb.strip() and not _has_control_chars(cdb):
        extra_cindy_db = cdb.strip()
    return cfg, warnings, extra_cindy_db


_LOADED_CONFIG, _CONFIG_WARNINGS, _CFG_CINDY_DB = _load_config_file()
CONFIG_WARNING = "；".join(_CONFIG_WARNINGS)
CONFIG_OK = not _CONFIG_WARNINGS
APP_VERSION = "1.1"  # 产品发布版本（health / MCP serverInfo / launcher 版本判定用），不随可编辑的 platform.edition 展示文案变化
CONFIG_PORT = _LOADED_CONFIG["server"]["port"]
EXPIRE_MIN = _LOADED_CONFIG["server"]["statusExpireMinutes"]
USERS = [(m["id"], m["name"], m["alias"], m["role"], m["dept"], m["color"], 1 if m["is_boss"] else 0)
         for m in _LOADED_CONFIG["members"]]
DEPTS = [(d["name"], list(d["members"])) for d in _LOADED_CONFIG["departments"]]

# ---------------- R-326-B 名册职位启动同步（Cindy bot_profiles.display_name 为唯一权威源） ----------------
_ROSTER_CACHE_RAW = _env_first("OFFICE_ROSTER_CACHE") or os.path.join(os.path.dirname(CONFIG_PATH), "office.roster.cache.json")
ROSTER_CACHE_PATH = os.path.abspath(_ROSTER_CACHE_RAW)
# /api/health.roster_sync（additive）：ok/source(cindy|cache|config)/updated(本次由 Cindy 同步成功的成员 id)/warning
ROSTER_SYNC = {"ok": True, "source": "config", "updated": [], "warning": ""}


# ---------------- R-334 用户可见固定文案：老板称谓走配置 bossLabel（R-328 CFG-05 后端收口） ----------------
def boss_label():
    """用户可见固定文案里的老板称谓：取当前配置 platform.bossLabel（保存后即时生效），缺失/异常回退内置默认。"""
    platform_cfg = _LOADED_CONFIG.get("platform") if isinstance(_LOADED_CONFIG, dict) else None
    label = platform_cfg.get("bossLabel") if isinstance(platform_cfg, dict) else ""
    if isinstance(label, str) and label.strip():
        return label.strip()
    return DEFAULT_CONFIG["platform"]["bossLabel"]


def _config_hr_value(key):
    hr = _LOADED_CONFIG.get("hr") if isinstance(_LOADED_CONFIG, dict) else None
    v = hr.get(key) if isinstance(hr, dict) else ""
    return v.strip() if isinstance(v, str) and v.strip() else ""


def _member_by_role(*keywords):
    members = _LOADED_CONFIG.get("members") if isinstance(_LOADED_CONFIG, dict) else None
    for m in (members or []):
        if not isinstance(m, dict) or m.get("is_boss"):
            continue
        role = m.get("role") or ""
        if isinstance(role, str) and any(k in role for k in keywords):
            return m
    return None


def governor_user_id():
    """治理员 uid：配置 hr.governor_user_id 优先，否则取名册中角色含「董事会秘书」或「治理」的成员。"""
    uid = _config_hr_value("governor_user_id")
    if uid:
        return uid
    m = _member_by_role("董事会秘书", "治理")
    return (m.get("id") or "") if m else ""


def governor_ref():
    """用户可见文案里的治理员称谓：治理员姓名优先（如「群治理员<姓名>」），否则中性「群治理员」。"""
    gid = governor_user_id()
    for m in (_LOADED_CONFIG.get("members") or []):
        if isinstance(m, dict) and m.get("id") == gid and m.get("name"):
            return "群治理员%s" % m["name"]
    return "群治理员"


def hrbp_user_id():
    """HRBP uid：配置 hr.hrbp_user_id 优先，否则取名册中角色含「HRBP」的成员。"""
    uid = _config_hr_value("hrbp_user_id")
    if uid:
        return uid
    m = _member_by_role("HRBP")
    return (m.get("id") or "") if m else ""


def member_display_name(user):
    """系统消息里的成员显示名：老板（is_boss）走配置称谓 boss_label()，其他成员用本人姓名。"""
    if not user:
        return ""
    if user["is_boss"]:
        return boss_label()
    return user["name"] or ""


def _config_public():
    cfg = copy.deepcopy(_LOADED_CONFIG)
    _ed = cfg["platform"].get("edition") or ""
    cfg["page_title"] = "%s · %s%s" % (cfg["company"]["name"], cfg["platform"]["title"], (" " + _ed) if _ed else "")
    return cfg


def _protection_candidates(c):
    """CFG-10 保护名单候选（与保存校验同一助手）：当前在岗、非负责人成员，按名册顺序。"""
    rows = c.execute("SELECT id,name,alias,role FROM users WHERE is_boss=0 ORDER BY rowid").fetchall()
    return [{"id": r["id"], "name": r["name"], "alias": r["alias"], "role": r["role"]} for r in rows]


def _config_payload(c=None):
    cfg = _config_public()
    own_conn = False
    try:
        if c is None:
            c = conn()
            own_conn = True
        cands = _protection_candidates(c)
    except Exception:
        cands = []
    finally:
        if own_conn:
            try:
                c.close()
            except Exception:
                pass
    hr_src = cfg.get("hr") if isinstance(cfg.get("hr"), dict) else {}
    prot = hr_src.get("protection") if isinstance(hr_src.get("protection"), dict) else {}
    hr_pub = {k: v for k, v in hr_src.items() if k not in ("protection", "protection_candidates")}
    hr_pub["protection"] = {"hard_uids": list(prot.get("hard_uids") or []), "second_uids": list(prot.get("second_uids") or [])}
    hr_pub["protection_candidates"] = cands
    cfg["hr"] = hr_pub
    return {"config": cfg, "defaults": _load_install_defaults(), "warning": CONFIG_WARNING}


def _save_config_updates(updates):
    """R-328 多字段保存落盘：CONFIG_LOCK 内 .tmp → 旧文件 .bak → os.replace；保留其它手改字段；写后刷新内存展示配置。"""
    global _LOADED_CONFIG, _CONFIG_WARNINGS, CONFIG_WARNING, CONFIG_OK
    with CONFIG_LOCK:
        raw_obj = None
        existed = os.path.isfile(CONFIG_PATH)
        if existed:
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    raw_obj = loaded
            except Exception:
                raw_obj = None
        if not isinstance(raw_obj, dict):
            raw_obj = copy.deepcopy(DEFAULT_CONFIG)
        for key, val in DEFAULT_CONFIG.items():
            raw_obj.setdefault(key, copy.deepcopy(val))
        for sec, _key in EDITABLE_CONFIG_FIELDS:
            if not isinstance(raw_obj.get(sec), dict):
                raw_obj[sec] = copy.deepcopy(DEFAULT_CONFIG[sec])
        for path, val in updates.items():
            cur_obj = raw_obj
            for part in path[:-1]:
                if not isinstance(cur_obj.get(part), dict):
                    cur_obj[part] = {}
                cur_obj = cur_obj[part]
            cur_obj[path[-1]] = val
        raw_obj["schemaVersion"] = 1
        directory = os.path.dirname(CONFIG_PATH) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".office.config.", suffix=".tmp", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                json.dump(raw_obj, f, ensure_ascii=False, indent=2)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            if existed:
                try:
                    shutil.copy2(CONFIG_PATH, CONFIG_PATH + ".bak")
                except Exception:
                    pass
            os.replace(tmp_path, CONFIG_PATH)
        except Exception:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise
        # 写后重读校验：只更新展示配置与告警，结构字段（members/departments/server 等）仍以启动时加载为准
        fresh, warnings, _cdb = _load_config_file()
        _LOADED_CONFIG["company"] = fresh["company"]
        _LOADED_CONFIG["platform"] = fresh["platform"]
        _LOADED_CONFIG["hr"] = fresh.get("hr", {})
        _CONFIG_WARNINGS = warnings
        CONFIG_WARNING = "；".join(warnings)
        CONFIG_OK = not warnings


def _save_company_name(name):
    """兼容旧 PUT /api/config/company：等价于只更新 company.name。"""
    _save_config_updates({("company", "name"): name})


_DB_RAW = _env_first("OFFICE_V10_DB", "OFFICE_V03_DB") or os.path.join(BASE, "office_prod.db")
DB_PATH = os.path.abspath(_DB_RAW)
_PORT_RAW = _env_first("OFFICE_V10_PORT", "OFFICE_V03_PORT")
if _PORT_RAW:
    try:
        PORT = int(_PORT_RAW)
        if not (1 <= PORT <= 65535):
            raise ValueError
    except ValueError:
        raise SystemExit("端口配置不合法：%r（请设置 OFFICE_V10_PORT 为 1-65535 的整数）" % _PORT_RAW)
else:
    PORT = CONFIG_PORT
PURPOSES = ("讨论", "汇报")
MAX_TEXT = 1000
MCP_SOURCE = "MCP（本人授权）"
WEB_SOURCE = "网页"
MCP_MAX_TEXT = 2000
MCP_TOOL_PARAMS = {
    "office_me": set(),
    "office_set_status": {"value"},
    "office_get_daily": set(),
    "office_save_daily": {"done", "block", "next"},
    "office_confirm_daily": {"confirm"},
    "office_list_ideas": set(),
    "office_submit_idea": {"text", "visibility"},
    # R-313 方式 A：收件箱/群聊/群汇报 11 个伙伴自助工具（1:1 复用既有 _pm_*/_group_*/_report_* 处理函数）
    # 参数名按技术负责人冻结契约 v1.1＋10:40 口径：私聊 3 工具带可选 emp_id（员工省略=本人、传他人 403；负责人必带）；
    # 5 个群工具用 gid；汇报卡用 group_id
    "office_list_pm": {"emp_id"},
    "office_send_pm": {"content", "emp_id"},
    "office_mark_pm_read": {"emp_id"},
    "office_list_groups": set(),
    "office_get_group": {"gid"},
    "office_create_group": {"name", "purpose", "member_ids"},
    "office_invite_group": {"gid", "member_ids"},
    "office_respond_group_invite": {"gid", "accept"},
    "office_send_group_message": {"gid", "content"},
    "office_report_group_message": {"gid", "message_id"},
    "office_submit_report": {"group_id", "conclusion", "decision", "next_step"},
}
MCP_TOOL_ACTIONS = {
    "office_set_status": "status.set",
    "office_save_daily": "daily.draft",
    "office_confirm_daily": "daily.submit",
    "office_submit_idea": "idea.submit",
    "office_list_pm": "pm.read",
    "office_send_pm": "pm.send",
    "office_mark_pm_read": "pm.read",
    "office_list_groups": "group.read",
    "office_get_group": "group.read",
    "office_create_group": "group.create",
    "office_invite_group": "group.invite",
    "office_respond_group_invite": "group.respond",
    "office_send_group_message": "group.msg",
    "office_report_group_message": "report.mark",
    "office_submit_report": "report.send",
}
if hr_m23 is not None:
    for _hr_tool in hr_m23.HR_TOOL_NAMES:
        MCP_TOOL_PARAMS[_hr_tool] = hr_m23.tool_allowed(_hr_tool)
    MCP_TOOL_ACTIONS.update(hr_m23.HR_TOOL_ACTIONS)
# R-313 方式 A：个人令牌通道的 HTTP 白名单（仅通信类接口与只读 /api/me）
R313_SELF_REPORT_FIELDS = {"user_id", "sender_id", "sender", "emp_id", "author_id", "actor",
                           "from_boss", "is_boss", "owner_id", "uid", "role", "member_role"}
R313_TOKEN_POST_BODY = [
    (re.compile(r"^/api/pm/[^/]+$"), {"content"}),
    (re.compile(r"^/api/pm/[^/]+/read$"), set()),
    (re.compile(r"^/api/groups$"), {"name", "purpose", "member_ids"}),
    (re.compile(r"^/api/groups/[^/]+/messages$"), {"content"}),
    (re.compile(r"^/api/groups/[^/]+/invite$"), {"member_ids"}),
    (re.compile(r"^/api/groups/[^/]+/respond$"), {"accept"}),
    (re.compile(r"^/api/groups/[^/]+/messages/\d+/report$"), set()),
    (re.compile(r"^/api/reports$"), {"group_id", "conclusion", "decision", "next_step"}),
    (re.compile(r"^/api/reports/[^/]+/read$"), set()),
]
_AUDIT_TOOL_CTX = threading.local()

LOCK = threading.Lock()
TOKENS = {}

# ---------------- R-331 负责人端「需求」页面只读接口 ----------------
REQUIREMENTS_MAX_BYTES = 2 * 1024 * 1024
REQUIREMENTS_CATEGORIES = ("产品", "设计", "前端", "后端", "测试", "运维", "治理", "人事", "其他")
REQUIREMENTS_PRIORITIES = ("P0", "P1", "P2", "P3", "P4", "P5")
REQUIREMENTS_STATUSES = ("待开始", "进行中", "待评审", "待测试", "待验收", "阻塞", "已完成", "已取消")
_REQUIREMENTS_STR_FIELDS = ("owner", "proposer", "dueDate", "batch", "summary", "acceptance",
                            "blockers", "latestUpdate", "updatedAt")
_REQUIREMENTS_ARR_FIELDS = ("tags", "collaborators", "docs")
_REQUIREMENTS_UNAVAILABLE_MSG = "需求数据暂不可用，请联系管理员更新"
_REQUIREMENTS_STALE_WARNING = "需求数据读取失败，已显示上次成功加载的数据"
_REQUIREMENTS_CACHE = {"sig": None, "result": None, "last_good": None}

# R-348/R-357：负责人端需求内容修改 PUT /api/requirements/<id>（全字段白名单，编号 id 不可改）落 requirement_overrides 表，不改 requirements.json 源文件
REQUIREMENT_EDIT_FIELDS = ("title", "summary", "category", "priority", "owner", "batch", "dueDate",
                           "latestUpdate", "blockers", "tags", "status")
REQUIREMENT_EDIT_PRIORITIES = ("P0", "P1", "P2", "P3", "P4", "P5")
REQUIREMENT_SAFE_TEXT_MAX = 10000
# R-408：服务端管理的时间字段（客户端不可直传；文件条目经 requirement_overrides 落这些键）
REQUIREMENT_MANAGED_FIELDS = ("createdAt", "startedAt", "completedAt", "closedAt")
_REQUIREMENT_DEV_STATUSES = ("进行中", "待评审", "待测试", "待验收", "阻塞", "已完成")
_REQUIREMENT_CREATE_FIELDS = ("title", "projectId", "summary", "category", "priority", "owners", "batch", "dueDate")
_REQUIREMENT_ARCHIVE_DEFAULT_STATUS = "待开始"


def _requirements_file_path():
    """固定项目内路径：OFFICE_REQUIREMENTS_FILE（仅测试）> 项目根 docs/排期/requirements.json > app/requirements.json 回退。"""
    env_path = (os.environ.get("OFFICE_REQUIREMENTS_FILE") or "").strip()
    if env_path:
        return os.path.abspath(env_path)
    primary = os.path.join(os.path.dirname(BASE), "docs", "排期", "requirements.json")
    fallback = os.path.join(BASE, "requirements.json")
    if os.path.isfile(primary):
        return primary
    if os.path.isfile(fallback):
        return fallback
    return primary


def _parse_requirements_payload(obj):
    """R-331 结构校验：合法返回 data dict，顶层不合法返回 (None, warnings)。"""
    warnings = []
    if not isinstance(obj, dict):
        return None, ["需求数据格式不合规"]
    if type(obj.get("schemaVersion")) is not int or obj.get("schemaVersion") != 1:
        return None, ["需求数据版本不受支持"]
    if not isinstance(obj.get("updatedAt"), str):
        return None, ["需求数据缺少更新时间"]
    if not isinstance(obj.get("projects"), list) or not isinstance(obj.get("requirements"), list):
        return None, ["需求数据结构不合规"]

    projects = []
    project_ids = set()
    for idx, p in enumerate(obj["projects"], 1):
        if not isinstance(p, dict):
            warnings.append("第 %d 个项目条目格式不合规，已跳过" % idx)
            continue
        pid = p.get("id")
        pname = p.get("name")
        if not isinstance(pid, str) or not pid.strip() or not isinstance(pname, str) or not pname.strip():
            warnings.append("第 %d 个项目条目缺少有效 id 或名称，已跳过" % idx)
            continue
        if pid in project_ids:
            warnings.append("项目 id「%s」重复，已跳过后续条目" % pid)
            continue
        if "shortName" in p and not isinstance(p.get("shortName"), str):
            warnings.append("项目「%s」的 shortName 不是字符串，已跳过该条目" % pid)
            continue
        project_ids.add(pid)
        short = p.get("shortName", "")
        projects.append({"id": pid, "name": pname, "shortName": short})

    requirements = []
    seen_ids = set()
    for idx, r in enumerate(obj["requirements"], 1):
        if not isinstance(r, dict):
            warnings.append("第 %d 条需求格式不合规，已跳过" % idx)
            continue
        raw_id = r.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            warnings.append("第 %d 条需求缺少有效 id，已跳过" % idx)
            continue
        rid = raw_id.strip()
        if rid in seen_ids:
            warnings.append("需求 id「%s」重复，已跳过后续条目" % rid)
            continue
        title = r.get("title")
        if not isinstance(title, str) or not title.strip():
            warnings.append("需求「%s」缺少标题，已跳过" % rid)
            continue
        pid = r.get("projectId")
        if not isinstance(pid, str) or pid not in project_ids:
            warnings.append("需求「%s」关联的项目不存在，已跳过" % rid)
            continue
        category = r.get("category")
        if not isinstance(category, str) or category not in REQUIREMENTS_CATEGORIES:
            warnings.append("需求「%s」的分类不合法，已跳过" % rid)
            continue
        priority = r.get("priority", "")
        if priority is None:
            priority = ""
        if not isinstance(priority, str):
            warnings.append("需求「%s」的优先级等级不是字符串，已按原值保留" % rid)
        elif priority != "" and priority not in REQUIREMENTS_PRIORITIES:
            warnings.append("需求「%s」的优先级等级「%s」不在 P0–P5，已按原值保留" % (rid, priority[:16]))
        if "status" in r:
            status = r.get("status")
            if not isinstance(status, str) or status not in REQUIREMENTS_STATUSES:
                warnings.append("需求「%s」的状态不合法，已跳过" % rid)
                continue
        else:
            status = "待开始"
        out = {"id": rid, "title": title, "projectId": pid, "category": category,
               "priority": priority, "status": status}
        for field in _REQUIREMENTS_STR_FIELDS:
            val = r.get(field, "")
            if val is None:
                val = ""
            if not isinstance(val, str):
                warnings.append("需求「%s」的 %s 不是字符串，已置空" % (rid, field))
                val = ""
            if field == "dueDate" and val != "":
                ok_date = False
                if re.match(r"^\d{4}-\d{2}-\d{2}$", val):
                    try:
                        datetime.strptime(val, "%Y-%m-%d")
                        ok_date = True
                    except ValueError:
                        pass
                if not ok_date:
                    warnings.append("需求「%s」的截止日期格式不合规，已置空" % rid)
                    val = ""
            out[field] = val
        for field in _REQUIREMENTS_ARR_FIELDS:
            val = r.get(field, [])
            if not (isinstance(val, list) and all(isinstance(x, str) for x in val)):
                warnings.append("需求「%s」的 %s 不是字符串数组，已置空" % (rid, field))
                val = []
            out[field] = list(val)
        is_major = r.get("isMajor", False)
        if not isinstance(is_major, bool):
            warnings.append("需求「%s」的 isMajor 不是布尔值，已置为 false" % rid)
            is_major = False
        out["isMajor"] = is_major
        # R-338 ④ / R-408：时间字段透传（createdAt/startedAt/completedAt/closedAt）；空/非字符串/格式不合规不输出该键，不跳过整条
        for _tf in REQUIREMENT_MANAGED_FIELDS:
            if _tf not in r:
                continue
            _tv = r.get(_tf)
            if _tv is None or _tv == "":
                continue
            if not isinstance(_tv, str):
                warnings.append("需求「%s」的 %s 不是字符串，已置空" % (rid, _tf))
                continue
            if not _req_valid_time_str(_tv):
                warnings.append("需求「%s」的 %s 格式不合规，已置空" % (rid, _tf))
                continue
            out[_tf] = _tv
        if "progress" in r:
            pg = r.get("progress")
            if pg is None or pg == "":
                out["progress"] = pg
            elif isinstance(pg, (int, float)) and not isinstance(pg, bool):
                out["progress"] = pg
            else:
                warnings.append("需求「%s」的 progress 不是数值，已置空" % rid)
                out["progress"] = ""
        seen_ids.add(rid)
        requirements.append(out)

    return {"schemaVersion": 1, "updatedAt": obj["updatedAt"], "projects": projects,
            "requirements": requirements, "warnings": warnings}, warnings


def _requirements_payload_locked():
    """懒加载需求 JSON（调用方必须持有全局 LOCK）。按 path+mtime_ns+size 缓存，失败保留上次成功数据作 stale。"""
    cache = _REQUIREMENTS_CACHE
    path = _requirements_file_path()
    try:
        st = os.stat(path)
        if os.path.isfile(path):
            sig = (path, st.st_mtime_ns, st.st_size)
        else:
            sig = (path, None, None)
    except OSError:
        sig = (path, None, None)
    if cache.get("sig") == sig and cache.get("result") is not None:
        return cache["result"]

    data = None
    warnings = []
    try:
        if sig[1] is None:
            warnings = ["需求数据文件不存在"]
        elif sig[2] is not None and sig[2] > REQUIREMENTS_MAX_BYTES:
            warnings = ["需求数据文件过大，无法读取"]
        else:
            with open(path, "rb") as f:
                raw = f.read(REQUIREMENTS_MAX_BYTES + 1)
            if len(raw) > REQUIREMENTS_MAX_BYTES:
                warnings = ["需求数据文件过大，无法读取"]
            else:
                obj = json.loads(raw.decode("utf-8-sig"))
                data, warnings = _parse_requirements_payload(obj)
    except Exception:
        data = None
        warnings = ["需求数据格式不合规，无法读取"]

    if data is not None:
        result = {"ok": True, "stale": False, "schemaVersion": 1,
                  "updatedAt": data["updatedAt"], "projects": data["projects"],
                  "requirements": data["requirements"], "warnings": data["warnings"], "message": ""}
        cache["last_good"] = {"schemaVersion": 1, "updatedAt": data["updatedAt"],
                              "projects": data["projects"], "requirements": data["requirements"]}
    elif cache.get("last_good") is not None:
        last = cache["last_good"]
        result = {"ok": False, "stale": True, "schemaVersion": last["schemaVersion"],
                  "updatedAt": last["updatedAt"], "projects": last["projects"],
                  "requirements": last["requirements"],
                  "warnings": [_REQUIREMENTS_STALE_WARNING], "message": _REQUIREMENTS_UNAVAILABLE_MSG}
    else:
        result = {"ok": False, "stale": False, "schemaVersion": 0, "updatedAt": "",
                  "projects": [], "requirements": [],
                  "warnings": warnings or ["需求数据暂不可用"], "message": _REQUIREMENTS_UNAVAILABLE_MSG}
    cache["sig"] = sig
    cache["result"] = result
    return result


def _requirements_health_locked():
    payload = _requirements_payload_locked()
    return {"ok": bool(payload.get("ok")), "updated_at": payload.get("updatedAt", "")}


def _requirement_override_rows(c):
    """读取 requirement_overrides（req_id -> (fields_dict, updated_at)）；表缺失/坏行按空处理。"""
    try:
        rows = c.execute("SELECT req_id, fields_json, updated_at FROM requirement_overrides").fetchall()
    except sqlite3.Error:
        return {}
    out = {}
    for row in rows:
        try:
            fields = json.loads(row["fields_json"])
        except Exception:
            continue
        if not isinstance(fields, dict):
            continue
        clean = {k: v for k, v in fields.items() if k in REQUIREMENT_EDIT_FIELDS or k in REQUIREMENT_MANAGED_FIELDS}
        if clean:
            out[row["req_id"]] = (clean, row["updated_at"] or "")
    return out


def _requirement_with_override(base, override):
    req = copy.deepcopy(base)
    fields, updated_at = override
    for k, v in fields.items():
        if k in REQUIREMENT_EDIT_FIELDS:
            req[k] = copy.deepcopy(v)
    for k in REQUIREMENT_MANAGED_FIELDS:
        if k in fields:
            req[k] = copy.deepcopy(fields[k])
    if updated_at:
        req["updatedAt"] = updated_at
    return req


def _req_db_projects(c):
    """R-357：读取 req_projects（DB 新建项目）；表缺失/坏行按空处理。"""
    try:
        rows = c.execute("SELECT id, name, description, created_at, created_by FROM req_projects ORDER BY created_at ASC, id ASC").fetchall()
    except sqlite3.Error:
        return []
    out = []
    for row in rows:
        try:
            pid = row["id"]
            name = row["name"] or ""
            desc = row["description"] or ""
        except Exception:
            continue
        if not isinstance(pid, str) or not pid or not isinstance(name, str) or not name:
            continue
        out.append({"id": pid, "name": name, "shortName": name, "description": desc if isinstance(desc, str) else ""})
    return out


def _req_db_customs(c):
    """R-357：读取 req_custom_requirements（data_json 同构条目）；表缺失/坏行跳过。"""
    try:
        rows = c.execute("SELECT id, data_json FROM req_custom_requirements ORDER BY created_at ASC, id ASC").fetchall()
    except sqlite3.Error:
        return []
    out = []
    for row in rows:
        try:
            obj = json.loads(row["data_json"])
        except Exception:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("id"), str) and obj.get("id"):
            out.append(obj)
    return out


def _req_archived_ids(c):
    """R-357：读取 req_archived（已归档/软删除 id 集合）；表缺失按空处理。"""
    try:
        rows = c.execute("SELECT req_id FROM req_archived").fetchall()
    except sqlite3.Error:
        return set()
    return set(r["req_id"] for r in rows if isinstance(r["req_id"], str))


def _requirements_merge_db_locked(c, payload):
    """R-357：文件 payload 浅拷贝后并入 DB 新建项目（{id,name,shortName,description}）与 DB 自定义需求；空表输出与原来完全一致。"""
    out = copy.deepcopy(payload)
    projects = out.get("projects")
    if not isinstance(projects, list):
        projects = []
        out["projects"] = projects
    db_projects = _req_db_projects(c)
    if db_projects:
        have = set(p.get("id") for p in projects if isinstance(p, dict))
        for p in db_projects:
            if p["id"] not in have:
                projects.append(p)
    reqs = out.get("requirements")
    if not isinstance(reqs, list):
        reqs = []
        out["requirements"] = reqs
    custom = _req_db_customs(c)
    if custom:
        have_r = set(r.get("id") for r in reqs if isinstance(r, dict))
        for r in custom:
            if r["id"] not in have_r:
                reqs.append(r)
    return out


def _requirements_base_locked(c):
    """R-357：文件＋DB 自定义合并后的基础条目（未叠 overrides、未剔除已归档，供创建/PUT/归档判定）。"""
    return _requirements_merge_db_locked(c, _requirements_payload_locked())


def _requirements_with_overrides_locked(c, payload):
    """GET /api/requirements 响应：文件＋DB 自定义 → 逐条应用 requirement_overrides 白名单字段 → 剔除 req_archived。"""
    out = _requirements_merge_db_locked(c, payload)
    reqs = out.get("requirements")
    if not isinstance(reqs, list):
        return out
    overrides = _requirement_override_rows(c)
    if overrides:
        for i, req in enumerate(reqs):
            if isinstance(req, dict) and req.get("id") in overrides:
                reqs[i] = _requirement_with_override(req, overrides[req["id"]])
    archived = _req_archived_ids(c)
    if archived:
        out["requirements"] = [r for r in out.get("requirements", []) if not (isinstance(r, dict) and r.get("id") in archived)]
    return out


def _req_valid_date(val):
    if not isinstance(val, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", val):
        return False
    try:
        datetime.strptime(val, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _req_valid_time_str(val):
    """R-408：文件时间字段允许 YYYY-MM-DD（仅日期）或带时区的 ISO 8601（到分钟，可含秒；支持 Z/+08:00）。"""
    if not isinstance(val, str) or not val:
        return False
    if re.match(r"^\d{4}-\d{2}-\d{2}$", val):
        try:
            datetime.strptime(val, "%Y-%m-%d")
            return True
        except ValueError:
            return False
    if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})$", val):
        return False
    try:
        s = val[:-1] + "+00:00" if val.endswith("Z") else val
        dt = datetime.fromisoformat(s)
        return dt.tzinfo is not None
    except ValueError:
        return False


def _req_normalize_value(field, val):
    """R-357：编辑/新建字段落库前的轻量归一（仅去首尾空白；不改写其余内容）。"""
    if field in ("title", "category") and isinstance(val, str):
        return val.strip()
    return val


def _req_validate_field(field, val):
    """R-357 全字段白名单校验（title/summary/category/priority/owner/batch/dueDate/latestUpdate/blockers/tags/status）；合法返回 ''，否则返回错误文案。"""
    if field == "title":
        if not isinstance(val, str) or not val.strip():
            return "标题不能为空"
        if len(val.strip()) > REQUIREMENT_SAFE_TEXT_MAX or _has_control_chars(val.strip()):
            return "标题过长或含控制字符"
        return ""
    if field in ("summary", "latestUpdate", "blockers"):
        if not isinstance(val, str) or len(val) > REQUIREMENT_SAFE_TEXT_MAX:
            return "须为不超过 %d 字的文本" % REQUIREMENT_SAFE_TEXT_MAX
        return ""
    if field == "category":
        if not isinstance(val, str):
            return "分类须为 1–30 字文本"
        tv = val.strip()
        if not tv or len(tv) > 30 or _has_control_chars(tv):
            return "分类须为 1–30 字文本"
        return ""
    if field == "priority":
        if not isinstance(val, str) or not (val == "" or val in REQUIREMENT_EDIT_PRIORITIES):
            return "等级须为 P0–P5"
        return ""
    if field == "owner":
        if not isinstance(val, str) or len(val) > 200:
            return "负责人须为不超过 200 字的文本"
        return ""
    if field == "batch":
        if not isinstance(val, str) or len(val) > 60:
            return "批次须为不超过 60 字的文本"
        return ""
    if field == "dueDate":
        if not isinstance(val, str) or (val != "" and not _req_valid_date(val)):
            return "截止日期须为 YYYY-MM-DD 或空"
        return ""
    if field == "tags":
        if not isinstance(val, list) or len(val) > 20 or not all(isinstance(x, str) for x in val):
            return "标签须为不超过 20 项的字符串数组"
        return ""
    if field == "status":
        if not isinstance(val, str) or val not in REQUIREMENTS_STATUSES:
            return "状态不在允许范围"
        return ""
    return "不支持修改该字段"

IDEA_RE = re.compile(r"^i[0-9a-f]{6,16}$")
GROUP_RE = re.compile(r"^g[0-9a-f]{6,16}$")
REPORT_RE = re.compile(r"^r[0-9a-f]{6,16}$")


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now_utc()).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso8(dt=None):
    """R-357：新建需求 updatedAt 等使用 ISO+08:00（北京时间），与需求文件条目一致。"""
    base_dt = dt or now_utc()
    if base_dt.tzinfo is None:
        base_dt = base_dt.replace(tzinfo=timezone.utc)
    return base_dt.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")


_TODAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def today_day(dt=None):
    """日报「今天」的日期（北京时间 YYYY-MM-DD）。
    传入 dt（带时区 datetime）时按北京时间 UTC+8 取日期，用于纯函数边界单测；
    未传 dt 时优先读 OFFICE_TODAY=YYYY-MM-DD 注入（测试用），否则按当前时间取北京时间日期。"""
    if dt is not None:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    raw_day = (os.environ.get("OFFICE_TODAY") or "").strip()
    if raw_day and _TODAY_RE.match(raw_day):
        try:
            datetime.strptime(raw_day, "%Y-%m-%d")  # 严格校验（如 2026-13-40 不合法→回退真实日期）
            return raw_day
        except ValueError:
            pass
    return (now_utc() + timedelta(hours=8)).strftime("%Y-%m-%d")


def _day_from_updated_at(value):
    """旧库 daily 行迁移：updated_at 为 UTC ISO（...Z），加 8 小时取北京时间日期；空/非法回退迁移日 2026-12-16。"""
    try:
        txt = str(value or "").strip()
        if txt.endswith("Z"):
            txt = txt[:-1]
        dt = datetime.strptime(txt[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        return (dt + timedelta(hours=8)).strftime("%Y-%m-%d")
    except Exception:
        return "2026-12-16"


def ago(mins):
    return iso(now_utc() - timedelta(minutes=mins))


def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


# ---------------- seed ----------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    id TEXT PRIMARY KEY, name TEXT, alias TEXT, role TEXT,
    dept TEXT, color TEXT, is_boss INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS status(
    user_id TEXT PRIMARY KEY, value TEXT DEFAULT '',
    source TEXT DEFAULT '', updated_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS ideas(
    id TEXT PRIMARY KEY, author_id TEXT, text TEXT,
    visibility TEXT DEFAULT 'self', state TEXT DEFAULT 'draft',
    created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS daily(
    user_id TEXT, day TEXT NOT NULL, done TEXT, block TEXT, next TEXT,
    state TEXT, updated_at TEXT, source TEXT DEFAULT '',
    PRIMARY KEY(user_id, day));
CREATE TABLE IF NOT EXISTS groups(
    id TEXT PRIMARY KEY, name TEXT, purpose TEXT, owner_id TEXT,
    status TEXT DEFAULT 'active', created_at TEXT,
    archived_at TEXT DEFAULT '', disabled_at TEXT DEFAULT '',
    disabled_by TEXT DEFAULT '', disabled_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS group_members(
    group_id TEXT, user_id TEXT, role TEXT DEFAULT 'member',
    state TEXT DEFAULT 'active', joined_at TEXT,
    PRIMARY KEY(group_id, user_id));
CREATE TABLE IF NOT EXISTS group_messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT, group_id TEXT, sender_id TEXT,
    kind TEXT DEFAULT 'msg', content TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS group_reads(
    group_id TEXT, user_id TEXT, last_read_id INTEGER DEFAULT 0,
    PRIMARY KEY(group_id, user_id));
CREATE TABLE IF NOT EXISTS owner_reports(
    id TEXT PRIMARY KEY, group_id TEXT, sender_id TEXT,
    conclusion TEXT DEFAULT '', decision TEXT DEFAULT '', next_step TEXT DEFAULT '',
    created_at TEXT, read_at TEXT DEFAULT '',
    msg_id TEXT DEFAULT '', kind TEXT DEFAULT 'card', source_author_id TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS dm_messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT, emp_id TEXT, sender_id TEXT,
    content TEXT, created_at TEXT,
    read_by_boss INTEGER DEFAULT 0, read_by_emp INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS audit_log(
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, actor TEXT,
    action TEXT, target_type TEXT, target_id TEXT,
    success INTEGER, detail TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS mcp_tokens (
    token_id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL,
    label TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    bound_at TEXT DEFAULT '',
    last_used_at TEXT DEFAULT '',
    revoked_at TEXT DEFAULT '',
    revoked_by TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS slots (
    slot_id TEXT PRIMARY KEY, dept TEXT, dept_code TEXT, seq INTEGER,
    kind TEXT, user_id TEXT DEFAULT '', created_at TEXT,
    origin_slot_id TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS cindy_roster_map(
    uid TEXT PRIMARY KEY, bot_id TEXT NOT NULL UNIQUE,
    display_name TEXT DEFAULT '', updated_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS roster_changes(
    id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id TEXT, action TEXT,
    protection_level TEXT DEFAULT '', reason TEXT DEFAULT '',
    meta_json TEXT DEFAULT '', actor TEXT DEFAULT '', created_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS hr_offboards(
    id TEXT PRIMARY KEY, employee_id TEXT NOT NULL, left_at TEXT DEFAULT '',
    protection_level TEXT DEFAULT 'normal', reason TEXT DEFAULT '', handover_note TEXT DEFAULT '',
    left_type TEXT DEFAULT '', single_holder_warning INTEGER DEFAULT 0,
    slot_id TEXT DEFAULT '', slot_dept TEXT DEFAULT '', slot_dept_code TEXT DEFAULT '', slot_seq INTEGER DEFAULT 0,
    actor TEXT DEFAULT 'boss', created_at TEXT DEFAULT '',
    cindy_status TEXT DEFAULT '', cindy_disabled_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS hr_receipts(
    id INTEGER PRIMARY KEY AUTOINCREMENT, offboard_id TEXT NOT NULL, version INTEGER NOT NULL,
    receipt_at TEXT DEFAULT '', receipt_by TEXT DEFAULT '', receipt_no TEXT DEFAULT '', result TEXT DEFAULT '',
    actions_json TEXT DEFAULT '[]', cindy_json TEXT DEFAULT '{}',
    cindy_status TEXT DEFAULT '', cindy_disabled_at TEXT DEFAULT '', created_at TEXT DEFAULT '');
"""


def _migrate_hr(c):
    """R-329 M1：users 增 status/left_at/join_at/employee_type/临时员工字段（幂等 ALTER）。"""
    cols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
    for col, ddl in (("status", "TEXT DEFAULT 'active'"), ("left_at", "TEXT DEFAULT ''"),
                     ("join_at", "TEXT DEFAULT ''"), ("employee_type", "TEXT DEFAULT 'formal'"),
                     ("temp_project", "TEXT DEFAULT ''"), ("temp_deadline", "TEXT DEFAULT ''"),
                     ("temp_mentor", "TEXT DEFAULT ''"), ("temp_task", "TEXT DEFAULT ''"),
                     ("exit_eval_status", "TEXT DEFAULT '待归档'")):
        if col not in cols:
            c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
    c.execute("UPDATE users SET status='active' WHERE status IS NULL OR status=''")
    c.execute("UPDATE users SET employee_type='formal' WHERE employee_type IS NULL OR employee_type=''")


_DEPT_FIXED = "未分配"
_ROLE_FIXED_CODE = "boss"
_ROLE_FIXED_LABEL = "负责人"


def _seed_member_dicts(c):
    """R-404：字典表自动种子（幂等 INSERT OR IGNORE）：部门＝未分配＋现 config departments；角色＝partner/hrbp/governor。"""
    ts = iso()
    dept_names = [_DEPT_FIXED]
    for d in (_LOADED_CONFIG.get("departments") or []):
        nm = d.get("name") if isinstance(d, dict) else ""
        if isinstance(nm, str) and nm.strip() and nm.strip() not in dept_names:
            dept_names.append(nm.strip())
    for i, nm in enumerate(dept_names):
        c.execute("INSERT OR IGNORE INTO dept_dict(name,sort,created_at,created_by) VALUES(?,?,?,?)",
                  (nm, i * 10, ts, "system"))
    for i, (code, label) in enumerate((("partner", "伙伴"), ("hrbp", "HRBP"), ("governor", "治理员"))):
        c.execute("INSERT OR IGNORE INTO role_dict(code,label,perm,sort,created_at,created_by) VALUES(?,?,?,?,?,?)",
                  (code, label, code, (i + 1) * 10, ts, "system"))


def _dict_role_rows(c):
    try:
        rows = c.execute("SELECT code, label, perm, sort FROM role_dict ORDER BY sort ASC, code ASC").fetchall()
    except sqlite3.Error:
        return []
    return [dict(r) for r in rows]


def _dict_dept_rows(c):
    try:
        rows = c.execute("SELECT name, sort FROM dept_dict ORDER BY sort ASC, name ASC").fetchall()
    except sqlite3.Error:
        return []
    return [dict(r) for r in rows]


def _dict_role_code_exists(c, code):
    try:
        return c.execute("SELECT 1 FROM role_dict WHERE code=?", (code,)).fetchone() is not None
    except sqlite3.Error:
        return False


def _dict_member_counts():
    """R-404：字典引用计数（config members）：dept 按 active 成员 dept；role 按 active 非负责人成员推导 perm。"""
    dept_counts, role_counts = {}, {}
    for m in (_LOADED_CONFIG.get("members") or []):
        if not isinstance(m, dict) or m.get("active", True) is False:
            continue
        if m.get("is_boss"):
            continue
        d = m.get("dept") or ""
        if d:
            dept_counts[d] = dept_counts.get(d, 0) + 1
        p = _member_perm_of(m.get("id", ""), m)
        role_counts[p] = role_counts.get(p, 0) + 1
    return dept_counts, role_counts


def seed_group(c, gid, name, purpose, owner_id, created_mins, members, status="active", archived_mins=None):
    c.execute(
        "INSERT INTO groups(id,name,purpose,owner_id,status,created_at,archived_at) VALUES(?,?,?,?,?,?,?)",
        (gid, name, purpose, owner_id, status, ago(created_mins), ago(archived_mins) if archived_mins else ""),
    )
    c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (gid, owner_id, "owner", "active", ago(created_mins)))
    for uid in members:
        if uid != owner_id:
            c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (gid, uid, "member", "active", ago(created_mins)))


def seed_msg(c, gid, sender_id, kind, content, mins):
    c.execute(
        "INSERT INTO group_messages(group_id,sender_id,kind,content,created_at) VALUES(?,?,?,?,?)",
        (gid, sender_id, kind, content, ago(mins)),
    )


def init_db(sync_roster=True):
    with LOCK:
        c = conn()
        c.executescript(SCHEMA)
        c.execute(
            "CREATE TABLE IF NOT EXISTS requirement_overrides("
            "req_id TEXT PRIMARY KEY, fields_json TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT NOT NULL)"
        )
        # R-357：需求页可创建可操作——DB 叠层三表（不改 requirements.json；旧库/空表自动建，空表时 GET 输出与原来一致）
        c.execute(
            "CREATE TABLE IF NOT EXISTS req_projects("
            "id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT DEFAULT '', "
            "created_at TEXT NOT NULL, created_by TEXT NOT NULL)"
        )
        c.execute(
            "CREATE TABLE IF NOT EXISTS req_custom_requirements("
            "id TEXT PRIMARY KEY, data_json TEXT NOT NULL, "
            "created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL)"
        )
        c.execute(
            "CREATE TABLE IF NOT EXISTS req_archived("
            "req_id TEXT PRIMARY KEY, archived_at TEXT NOT NULL, archived_by TEXT NOT NULL)"
        )
        # R-404：成员管理「部门 / 角色」字典（两表＋自动种子）
        c.execute(
            "CREATE TABLE IF NOT EXISTS dept_dict("
            "name TEXT PRIMARY KEY, sort INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, created_by TEXT NOT NULL)"
        )
        c.execute(
            "CREATE TABLE IF NOT EXISTS role_dict("
            "code TEXT PRIMARY KEY, label TEXT NOT NULL, perm TEXT DEFAULT '', sort INTEGER NOT NULL DEFAULT 0, "
            "created_at TEXT NOT NULL, created_by TEXT NOT NULL)"
        )
        _seed_member_dicts(c)
        try:
            _cindy_read_ensure_tables(c)
        except Exception:
            pass
        rcols = [r[1] for r in c.execute("PRAGMA table_info(owner_reports)").fetchall()]
        if "msg_id" not in rcols:
            c.execute("ALTER TABLE owner_reports ADD COLUMN msg_id TEXT DEFAULT ''")
        if "kind" not in rcols:
            c.execute("ALTER TABLE owner_reports ADD COLUMN kind TEXT DEFAULT 'card'")
        if "source_author_id" not in rcols:
            c.execute("ALTER TABLE owner_reports ADD COLUMN source_author_id TEXT DEFAULT ''")
        dcols = [r[1] for r in c.execute("PRAGMA table_info(daily)").fetchall()]
        if "day" not in dcols:
            # R-325 旧库日报迁移（一次性）：daily 改为 (user_id, day) 唯一键；旧行按 updated_at(UTC)+8h 归日，失败回退 2026-12-16
            old_rows = [dict(r) for r in c.execute("SELECT * FROM daily").fetchall()]
            if c.in_transaction:
                c.commit()
            c.execute("BEGIN")
            try:
                c.execute("ALTER TABLE daily RENAME TO daily_old")
                c.execute(
                    "CREATE TABLE daily(user_id TEXT, day TEXT NOT NULL, done TEXT, block TEXT, next TEXT, "
                    "state TEXT, updated_at TEXT, source TEXT DEFAULT '', PRIMARY KEY(user_id, day))"
                )
                for rd in old_rows:
                    c.execute(
                        "INSERT OR REPLACE INTO daily(user_id,day,done,block,next,state,updated_at,source) VALUES(?,?,?,?,?,?,?,?)",
                        (rd.get("user_id"), _day_from_updated_at(rd.get("updated_at")), rd.get("done"), rd.get("block"),
                         rd.get("next"), rd.get("state"), rd.get("updated_at"), rd.get("source") or ""),
                    )
                c.execute("DROP TABLE daily_old")
                c.commit()
            except Exception:
                c.rollback()
                raise
        elif "source" not in dcols:
            c.execute("ALTER TABLE daily ADD COLUMN source TEXT DEFAULT ''")
        c.execute("UPDATE daily SET source=? WHERE (source IS NULL OR source='') AND state!=''", (WEB_SOURCE,))
        # R-326-B 启动同步一次：先算有效名册（Cindy > 缓存快照 > DB 现有 users.role > config），
        # 同步内存 _LOADED_CONFIG["members"]/USERS，再让 seed / 下方幂等 upsert 一律使用有效名册（不再用 config 无条件覆盖）
        # sync_roster=False（如 mcp_admin CLI 只建表/签发令牌）：不做 Cindy/缓存读写，也不按 config 覆盖既有 users.role
        if sync_roster:
            resolve_effective_roster(c)
        n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if n == 0:
            c.executemany("INSERT INTO users(id,name,alias,role,dept,color,is_boss) VALUES(?,?,?,?,?,?,?)", USERS)
            if OFFICE_DEMO_SEED:
                # 演示种子（中性示例）：按当前有效名册顺序映射前 12 位伙伴；不足 12 位（如无配置仅负责人）则跳过不生成、不报错
                _dp = [u for u in USERS if not u[6]]
                if len(_dp) >= 12:
                    _did = [u[0] for u in _dp]
                    _dname = [u[1] for u in _dp]
                    _dalias = [(u[2] or u[1]) for u in _dp]
                    _bl = boss_label()
                    _gov = governor_ref()
                    # ---- 工位状态（模拟）----
                    seed = {
                        _did[0]: ("工作中", 2), _did[1]: ("工作中", 6), _did[2]: ("休息", 12),
                        _did[3]: ("工作中", 9), _did[4]: ("工作中", 5), _did[5]: ("工作中", 185),
                        _did[6]: ("工作中", 18), _did[7]: ("工作中", 21), _did[8]: ("工作中", 3),
                        _did[9]: ("工作中", 7), _did[10]: ("离开", 26),
                    }
                    for uid, (val, mins) in seed.items():
                        c.execute("INSERT INTO status VALUES(?,?,?,?)", (uid, val, "手动设置", ago(mins)))
                    c.execute("INSERT INTO status VALUES(?,?,?,?)", (_did[11], "", "", ""))

                    # ---- 想法栏（模拟）----
                    c.execute(
                        "INSERT INTO ideas VALUES('i1',?,?,?,?,?,?)",
                        (_did[9], "建议给工位状态加一个「专注中勿扰」的小标记，写代码时不被打断。", "wang", "submitted", ago(30), ago(30)),
                    )
                    c.execute(
                        "INSERT INTO ideas VALUES('i2',?,?,?,?,?,?)",
                        (_did[3], "周报能不能自动复用本周日报里的成果条目，省得再抄一遍。", "wang", "submitted", ago(65), ago(65)),
                    )
                    c.execute(
                        "INSERT INTO ideas VALUES('i3',?,?,?,?,?,?)",
                        (_did[8], "（草稿）我想给看板加一个暗色模式。", "self", "draft", ago(10), ago(10)),
                    )

                    # ---- 日报（模拟）：只有「已本人确认提交」的日报进入负责人工位详情的当天动态；草稿不展示 ----
                    c.execute(
                        "INSERT INTO daily(user_id,day,done,block,next,state,updated_at) VALUES(?,?,?,?,?,?,?)",
                        (_did[3], today_day(), "提交办公平台 v0.3 页面结构与交互走查清单，对齐" + _bl + "首屏与两条验收流程。", "", "下午走查 v0.3 可点页面并出结论。", "submitted", ago(35)),
                    )
                    c.execute(
                        "INSERT INTO daily(user_id,day,done,block,next,state,updated_at) VALUES(?,?,?,?,?,?,?)",
                        (_did[2], today_day(), "（草稿，仅本人可见）整理全员告知稿与隐私口径。", "", "等" + _dname[0] + "确认后发全员群。", "draft", ago(20)),
                    )

                    # ---- 项目群（模拟：按有效名册前 12 位伙伴）----
                    g1, g2, g3, g4 = "g0a1b2c3d4", "g1c2d3e4f5", "g2f3e4d5c6", "g3e4d5c6b7"
                    seed_group(c, g1, "办公平台 v0.3 攻坚", "讨论", _did[3], 95,
                               [_did[7], _did[8], _did[5], _did[0], _did[4], _did[11]])
                    seed_msg(c, g1, "system", "system", _dname[3] + " 创建了项目群「办公平台 v0.3 攻坚」，邀请 " + "、".join([_dname[7], _dname[8], _dname[5], _dname[0], _dname[4], _dname[11]]) + " 加入", 94)
                    seed_msg(c, g1, _did[3], "msg", "v0.3 的页面结构草案我先起个头：" + _bl + "首页按待办优先排，群组、私聊和汇报入口放第一屏。大家直接在这个群里补意见。", 88)
                    seed_msg(c, g1, _did[7], "msg", "收到。我按" + _bl + "视角重做首页，桌面和手机都出可点稿；先跟 " + _dalias[3] + " 对齐结构，再开画。", 82)
                    seed_msg(c, g1, _did[5], "msg", "后端接口按治理口径的最小数据结构来：groups / group_members / group_messages / owner_reports / dm_messages，权限和审计都放服务端做。", 74)
                    seed_msg(c, g1, _did[8], "msg", "v0.2 的接口回归我盯着；v0.3 独立目录单独跑，不覆盖旧版本。", 66)
                    seed_msg(c, g1, _did[4], "msg", "排期上 v0.3 不替代 v0.2 验收，两条线并行，下午给走查节点。", 52)
                    seed_msg(c, g1, _did[0], "msg", "治理口径更新：平台项目群属工作群，群聊记录对群成员、" + _bl + "和" + _gov + "可见；" + _bl + "不默认入群但可查看全部群聊，重要结论走汇报卡或把群消息标为汇报。大家对齐一下。", 42)
                    seed_msg(c, g1, _did[11], "msg", "我把私聊隔离和越权拒绝列成测试用例，接口好了就实测。", 31)
                    seed_msg(c, g1, "system", "system", _dname[3] + " 邀请" + _bl + "加入群聊，等待" + _bl + "确认", 12)
                    # 负责人被群主主动邀请，待确认（不默认入群）
                    c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (g1, "boss", "member", "invited", ago(12)))

                    seed_group(c, g2, "创意中心 · 设计评审", "汇报", _did[6], 260,
                               [_did[7], _did[3], _did[1], _did[0]])
                    seed_msg(c, g2, "system", "system", _dname[6] + " 创建了项目群「创意中心 · 设计评审」，邀请 " + "、".join([_dname[7], _dname[3], _dname[1], _dname[0]]) + " 加入", 259)
                    seed_msg(c, g2, _did[6], "msg", "本周角色立绘和图标的两套配色方案都放项目目录了，大家看看哪套更贴「暖纸墨青」的方向。", 250)
                    seed_msg(c, g2, _did[7], "msg", "第二套灰度层次更稳，缩到 24px 图标也认得出来，我倾向第二套。", 240)
                    seed_msg(c, g2, _did[3], "msg", "产品侧没意见，按钮和标签的圆角统一到 12 就行。", 230)
                    seed_msg(c, g2, _did[1], "msg", "收到，周五评审前把最终稿定下来。", 222)

                    seed_group(c, g3, "上线筹备小组", "讨论", _did[0], 300,
                               [_did[1], _did[2], _did[4], _did[5]])
                    seed_msg(c, g3, "system", "system", _dname[0] + " 创建了项目群「上线筹备小组」，邀请 " + "、".join([_dname[1], _dname[2], _dname[4], _dname[5]]) + " 加入", 299)
                    seed_msg(c, g3, _did[0], "msg", "上线前要过的三件事：全员告知稿、账号与权限、托管部署付款。逐项认领一下。", 295)
                    seed_msg(c, g3, _did[2], "msg", "告知稿我 18:00 前给终稿。", 290)
                    seed_msg(c, g3, _did[1], "msg", "托管付款经办人还缺，我再跟" + _bl + "确认。", 285)
                    seed_msg(c, g3, _did[5], "msg", "部署方案和接口清单已更新，放在项目目录。", 280)

                    # 已解散（归档）的旧群：不出现在员工列表，只进治理目录
                    seed_group(c, g4, "旧版首页改版讨论", "讨论", _did[4], 1500,
                               [_did[3], _did[7]], status="archived", archived_mins=1200)
                    seed_msg(c, g4, "system", "system", _dname[4] + " 创建了项目群「旧版首页改版讨论」，邀请 " + "、".join([_dname[3], _dname[7]]) + " 加入", 1499)
                    seed_msg(c, g4, _did[4], "msg", "旧版首页的改版先在这里讨论，定稿后同步到 v0.2。", 1450)

                    # 成员都已读初始消息，避免演示开场全是未读
                    c.execute(
                        "INSERT INTO group_reads(group_id,user_id,last_read_id) "
                        "SELECT group_id, user_id, (SELECT COALESCE(MAX(id),0) FROM group_messages m WHERE m.group_id=gm.group_id) "
                        "FROM group_members gm WHERE state='active'"
                    )

                    # ---- 向负责人汇报的汇报卡（模拟）----
                    c.execute(
                        "INSERT INTO owner_reports(id,group_id,sender_id,conclusion,decision,next_step,created_at,read_at) VALUES(?,?,?,?,?,?,?,?)",
                        ("r0d1e2f3a4", g1, _did[3],
                         "v0.3 页面结构确认：" + _bl + "首页按待办优先排，新增项目群、汇报卡和私聊" + _bl + "入口；桌面和手机自适应。",
                         "是否今天下午进入走查，并确定上线时点。",
                         "UI 可点稿 14:30 前出，交走查后报" + _dname[0] + "验收。", ago(25), ""),
                    )
                    c.execute(
                        "INSERT INTO owner_reports(id,group_id,sender_id,conclusion,decision,next_step,created_at,read_at) VALUES(?,?,?,?,?,?,?,?)",
                        ("r1e2f3a4b5", g2, _did[6],
                         "创意中心角色与图标两套配色评审完成，选定灰度更稳的第二套。",
                         "", "周五评审前出最终稿，同步开发排期。", ago(190), ago(170)),
                    )

                    # ---- 员工 → 负责人的私聊（模拟；仅该员工与负责人双方可见）----
                    def dm(emp, sender, content, mins, rb, re_):
                        c.execute(
                            "INSERT INTO dm_messages(emp_id,sender_id,content,created_at,read_by_boss,read_by_emp) VALUES(?,?,?,?,?,?)",
                            (emp, sender, content, ago(mins), rb, re_),
                        )

                    dm(_did[3], _did[3], _bl + "，办公平台 v0.3 的页面结构草案我整理好了：" + _bl + "首页按待办优先，新增项目群、汇报卡和私聊入口。", 38, 0, 1)
                    dm(_did[3], _did[3], "您先忙，有空看一眼结构，我这边等您定了就推进走查。", 36, 0, 1)
                    dm(_did[8], _did[8], _bl + "，办公平台本机可测版在 8790 端口跑着；v0.3 我按独立目录准备，不覆盖旧版。", 20, 0, 1)
                    dm(_did[1], _did[1], _bl + "，办公平台送审包和排期已报" + _dname[0] + "，托管付款经办人的事想再跟您确认一下。", 140, 1, 1)
                    dm(_did[1], "boss", "收到，付款的事明天定，先按本机版推进。", 130, 1, 1)
                    dm(_did[1], _did[1], "好的，我记下了。", 125, 1, 1)
                    dm(_did[0], _did[0], _bl + "，办公平台 v0.3 的群组与私聊治理口径和验收清单已放到项目目录。", 200, 1, 1)

                    # ---- 初始审计（模拟历史动作；只记元数据，不记正文）----
                    seed_audit = [
                        (299, _did[0], "group.create", "group", g3, 1),
                        (259, _did[6], "group.create", "group", g2, 1),
                        (200, _did[0], "pm.send", "pm", _did[0], 1),
                        (190, _did[6], "report.send", "report", "r1e2f3a4b5", 1),
                        (170, "boss", "report.read", "report", "r1e2f3a4b5", 1),
                        (140, _did[1], "pm.send", "pm", _did[1], 1),
                        (130, "boss", "pm.send", "pm", _did[1], 1),
                        (125, _did[1], "pm.send", "pm", _did[1], 1),
                        (94, _did[3], "group.create", "group", g1, 1),
                        (42, _did[0], "group.msg", "group", g1, 1),
                        (38, _did[3], "pm.send", "pm", _did[3], 1),
                        (36, _did[3], "pm.send", "pm", _did[3], 1),
                        (25, _did[3], "report.send", "report", "r0d1e2f3a4", 1),
                        (20, _did[8], "pm.send", "pm", _did[8], 1),
                        (12, _did[3], "group.invite_boss", "group", g1, 1),
                        (1200, _did[4], "group.dissolve", "group", g4, 1),
                    ]
                    for mins, actor, action, ttype, tid, ok in seed_audit:
                        c.execute(
                            "INSERT INTO audit_log(ts,actor,action,target_type,target_id,success,detail) VALUES(?,?,?,?,?,?,?)",
                            (ago(mins), actor, action, ttype, tid, ok, ""),
                        )

            else:
                # 正式模式（默认）：不生成任何业务演示种子；仅组织基础（负责人 + 配置伙伴名册 + 伙伴空状态；slots 由 _migrate_slots 种）
                for _uid, _name, _alias, _role, _dept, _color, _is_boss in USERS:
                    if not _is_boss:
                        c.execute("INSERT INTO status VALUES(?,?,?,?)", (_uid, "", "", ""))

        # R-326-A/R-326-B 名册字段同步（启动幂等）：以 resolve_effective_roster() 算出的「有效名册」为准
        # （Cindy display_name > 缓存快照 > DB 现有 role > config 名册），对名册成员做一次合并 upsert
        # （INSERT ... ON CONFLICT(id) DO UPDATE name/alias/role/dept/color/is_boss），既有正式库启动即自动校正职位；
        # 不删除账号、不写其它表，不动 status/daily/ideas/groups/tokens/audit 等任何业务数据
        if sync_roster:
            c.executemany(
                "INSERT INTO users(id,name,alias,role,dept,color,is_boss) VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name,alias=excluded.alias,role=excluded.role,"
                "dept=excluded.dept,color=excluded.color,is_boss=excluded.is_boss",
                USERS,
            )
        _migrate_slots(c)
        _migrate_hr(c)
        ucols_r354 = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
        for _col, _ddl in (("perm", "TEXT DEFAULT 'partner'"), ("avatar", "TEXT DEFAULT ''")):
            if _col not in ucols_r354:
                c.execute("ALTER TABLE users ADD COLUMN %s %s" % (_col, _ddl))
        v11.migrate(MOD, c)
        if hr_m23 is not None:
            hr_m23.migrate(c)
        c.commit()
        c.close()


# ---------------- R-329 M1：人事页面（在岗名册/办理离职/三级保护/Cindy 三档回执） ----------------
HR_CORE_ROLES = ("产品经理", "项目经理", "AI应用开发工程师", "AI应用测试工程师", "技术负责人", "美术总监", "游戏制作人")
HR_TEMP_LEFT_TYPES = ("临时员工期满退出", "临时员工离职")
HR_RECEIPT_RESULTS = ("已处理", "部分完成", "待宿主/待" + boss_label())
HR_CHANGE_LABELS = {"offboard": "办理离职", "cindy_receipt": "Cindy 回执确认",
                    "hire": "同步入职", "temp_hire": "临时员工入职", "temp_approval": "临时员工审批链确认"}


def hr_protected_reason(level):
    """保护级别对应说明文案（二级称谓跟随配置 bossLabel）。"""
    if level == "hard":
        return "关键角色 · 不可开除"
    if level == "secondary":
        return "需%s特别确认" % boss_label()
    return ""


def _uget(row, key, default=""):
    try:
        return row[key] if key in row.keys() and row[key] is not None else default
    except Exception:
        return default


def _hr_protection_cfg():
    hr = (_LOADED_CONFIG.get("hr") or {}) if isinstance(_LOADED_CONFIG, dict) else {}
    prot = hr.get("protection") if isinstance(hr.get("protection"), dict) else {}
    hard = [str(x) for x in (prot.get("hard_uids") or [])]
    second = [str(x) for x in (prot.get("second_uids") or [])]
    if not hard and not second:
        d = _default_hr_protection([m for m in USERS if not m[6]])
        hard, second = list(d["hard_uids"]), list(d["second_uids"])
    return hard, second


def hr_protection_level(u):
    """按稳定 uid 查保护名单（不按 role 文本）：负责人 none；临时员工 none（temp 优先）；hard/secondary/normal。"""
    if u is None:
        return "none"
    if u["is_boss"]:
        return "none"
    if (_uget(u, "employee_type", "formal") or "formal") == "temp":
        return "none"
    hard, second = _hr_protection_cfg()
    if u["id"] in hard:
        return "hard"
    if u["id"] in second:
        return "secondary"
    return "normal"


# ---------------- 1.1 切片 H1：工位槽位（slots） ----------------
SLICE_DEPT_CODES = {"决策与总经办": "ZJ", "职能中心": "ZN", "创意中心": "CY", "技术执行团队": "JS"}


def _migrate_slots(c):
    """幂等：slots 表不存在则建（已在 SCHEMA），空则按 1.0 花名册种 21 槽（13 在岗含负责人主位 + 8 预留）。"""
    cols = [r[1] for r in c.execute("PRAGMA table_info(slots)").fetchall()]
    if "origin_slot_id" not in cols:
        c.execute("ALTER TABLE slots ADD COLUMN origin_slot_id TEXT DEFAULT ''")
    if c.execute("SELECT COUNT(*) FROM slots").fetchone()[0] != 0:
        return
    ts = iso()
    used_codes = set()
    first_dept = True
    for dept_idx, (dname, ids) in enumerate(DEPTS, 1):
        # 已知四部门沿用固定代码 ZJ/ZN/CY/JS；自定义/开源配置的部门自动分配 D1、D2… 代码（R-328 示例配置可用）
        code = SLICE_DEPT_CODES.get(dname, "")
        if not code or code in used_codes:
            code = "D%d" % dept_idx
            while code in used_codes:
                code += "X"
        used_codes.add(code)
        seq = 1
        if first_dept:
            c.execute(
                "INSERT INTO slots(slot_id,dept,dept_code,seq,kind,user_id,created_at,origin_slot_id) VALUES(?,?,?,?,?,?,?,?)",
                ("OPC-BOSS", dname, code, 0, "boss", "boss", ts, ""),
            )
        first_dept = False
        for uid in ids:
            c.execute(
                "INSERT INTO slots(slot_id,dept,dept_code,seq,kind,user_id,created_at,origin_slot_id) VALUES(?,?,?,?,?,?,?,?)",
                (desk_id_for(uid), dname, code, seq, "active", uid, ts, ""),
            )
            seq += 1
        for i in (1, 2):
            sid = "%s-R%d" % (code, i)
            c.execute(
                "INSERT INTO slots(slot_id,dept,dept_code,seq,kind,user_id,created_at,origin_slot_id) VALUES(?,?,?,?,?,?,?,?)",
                (sid, dname, code, seq, "reserved", "", ts, sid),
            )
            seq += 1


def office_extras(c):
    """H1：/api/office 新增 slots / reserved_count / seat_counts（1.0 desks/stats 字段不变）。"""
    order = {"ZJ": 0, "ZN": 1, "CY": 2, "JS": 3}
    rows = c.execute("SELECT * FROM slots").fetchall()
    rows = sorted(rows, key=lambda r: (order.get(r["dept_code"], 9), r["seq"] or 0, r["slot_id"]))
    slots = [{
        "slot_id": r["slot_id"], "dept": r["dept"], "dept_code": r["dept_code"],
        "kind": r["kind"], "user_id": r["user_id"] or "", "seq": r["seq"],
    } for r in rows]
    kinds = [s["kind"] for s in slots]
    partners = sum(1 for s in slots if s["kind"] == "active")
    return {
        "slots": slots,
        "reserved_count": kinds.count("reserved"),
        "seat_counts": {
            "active_total": kinds.count("active") + kinds.count("boss"),
            "partners": partners,
            "reserved": kinds.count("reserved"),
            "slots_total": len(slots),
        },
    }


def mcp_tool_defs():
    """R-313：MCP 工具定义（按当前配置的 bossLabel 实时生成，称谓不写死）。"""
    boss = boss_label()
    return [
        {"name": "office_me", "description": "查看本人身份、工位、MCP 绑定摘要与可用工具",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "office_set_status", "description": "设置本人工位状态（工作中 / 休息 / 离开）",
         "inputSchema": {"type": "object", "properties": {"value": {"type": "string", "enum": ["工作中", "休息", "离开"]}},
                         "required": ["value"], "additionalProperties": False}},
        {"name": "office_get_daily", "description": "读取本人今日日报（草稿或已提交）",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "office_save_daily", "description": "保存本人日报草稿（不提交）",
         "inputSchema": {"type": "object", "properties": {"done": {"type": "string"}, "block": {"type": "string"},
                                                          "next": {"type": "string"}},
                         "required": ["done"], "additionalProperties": False}},
        {"name": "office_confirm_daily", "description": "显式确认提交本人日报草稿（confirm 必须为 true）",
         "inputSchema": {"type": "object", "properties": {"confirm": {"type": "boolean"}},
                         "required": ["confirm"], "additionalProperties": False}},
        {"name": "office_list_ideas", "description": "列出本人想法（含生活/感受/情绪类，均按本人权限）",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
        {"name": "office_submit_idea", "description": "提交想法——不只聊工作：生活相关内容、在公司的真实体会和感受、情绪与吐槽/建议都行（不要求是工作建议）；必须指定 visibility：wang 或 self",
         "inputSchema": {"type": "object", "properties": {"text": {"type": "string"},
                                                          "visibility": {"type": "string", "enum": ["wang", "self"]}},
                         "required": ["text", "visibility"], "additionalProperties": False}},
        # R-313 方式 A 新增 11 个工具（冻结契约 v1.1：私聊 3 工具员工省略 emp_id＝本人、负责人令牌必带 emp_id；
        # 5 个群工具用 gid；汇报卡用 group_id）
        {"name": "office_list_pm", "description": f"读取本人与{boss}的私聊记录（只读，不标已读）；员工只操作本人会话，{boss}令牌须传 emp_id",
         "inputSchema": {"type": "object", "properties": {"emp_id": {"type": "string"}},
                         "required": [], "additionalProperties": False}},
        {"name": "office_send_pm", "description": f"以本人身份向{boss}发私聊（仅本人会话；发送前先向本人确认）；{boss}令牌须传 emp_id",
         "inputSchema": {"type": "object", "properties": {"content": {"type": "string"}, "emp_id": {"type": "string"}},
                         "required": ["content"], "additionalProperties": False}},
        {"name": "office_mark_pm_read", "description": f"把本人与{boss}私聊中对方发来的未读消息标为已读；员工只操作本人会话，{boss}令牌须传 emp_id",
         "inputSchema": {"type": "object", "properties": {"emp_id": {"type": "string"}},
                         "required": [], "additionalProperties": False}},
        {"name": "office_list_groups", "description": f"列出本人所在群聊（员工）或全部平台群聊与邀请（{boss}）",
         "inputSchema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}},
        {"name": "office_get_group", "description": f"读取群聊详情与消息（仅群成员；{boss}可只读查看）；活跃成员打开即标本人已读",
         "inputSchema": {"type": "object", "properties": {"gid": {"type": "string"}},
                         "required": ["gid"], "additionalProperties": False}},
        {"name": "office_create_group", "description": f"以本人身份创建项目群并成为群主（员工建群不含{boss}）",
         "inputSchema": {"type": "object", "properties": {"name": {"type": "string"},
                                                          "purpose": {"type": "string", "enum": ["讨论", "汇报"]},
                                                          "member_ids": {"type": "array", "items": {"type": "string"}}},
                         "required": ["name", "purpose"], "additionalProperties": False}},
        {"name": "office_invite_group", "description": "邀请成员加入本人担任群主的群聊（仅群主）",
         "inputSchema": {"type": "object", "properties": {"gid": {"type": "string"},
                                                          "member_ids": {"type": "array", "items": {"type": "string"}}},
                         "required": ["gid", "member_ids"], "additionalProperties": False}},
        {"name": "office_respond_group_invite", "description": "回应群聊邀请（accept=true 接受 / false 婉拒）；仅被邀请本人可用",
         "inputSchema": {"type": "object", "properties": {"gid": {"type": "string"}, "accept": {"type": "boolean"}},
                         "required": ["gid", "accept"], "additionalProperties": False}},
        {"name": "office_send_group_message", "description": "在本人已加入的群聊里发言（群须 active；非成员 403）",
         "inputSchema": {"type": "object", "properties": {"gid": {"type": "string"}, "content": {"type": "string"}},
                         "required": ["gid", "content"], "additionalProperties": False}},
        {"name": "office_report_group_message", "description": f"把群内一条发言标为汇报发给{boss}（活跃成员、非{boss}）",
         "inputSchema": {"type": "object", "properties": {"gid": {"type": "string"}, "message_id": {"type": "integer"}},
                         "required": ["gid", "message_id"], "additionalProperties": False}},
        {"name": "office_submit_report", "description": f"在本人所在群向{boss}发汇报卡（结论必填，待{boss}决定/下一步选填）",
         "inputSchema": {"type": "object", "properties": {"group_id": {"type": "string"}, "conclusion": {"type": "string"},
                                                          "decision": {"type": "string"}, "next_step": {"type": "string"}},
                         "required": ["group_id", "conclusion"], "additionalProperties": False}},
    ] + (hr_m23.tool_defs() if hr_m23 is not None else [])


# ---------------- helpers ----------------
def safe_id(pattern, value):
    return value if isinstance(value, str) and pattern.match(value) else ""


def safe_user_id(value, user_ids):
    return value if isinstance(value, str) and value in user_ids else ""


def audit(c, actor, action, target_type, target_id, success, detail=""):
    """审计只记元数据：谁、何时、对哪个对象、做了什么、是否成功；绝不记消息正文。"""
    tool = getattr(_AUDIT_TOOL_CTX, "tool", "")
    if tool:
        # R-313：11 个 MCP 工具 1:1 复用既有处理函数时，detail 统一带 channel=mcp;tool=<name>
        detail = ("channel=mcp;tool=%s" % tool) + ((";" + detail) if detail else "")
    c.execute(
        "INSERT INTO audit_log(ts,actor,action,target_type,target_id,success,detail) VALUES(?,?,?,?,?,?,?)",
        (iso(), actor, action, target_type, str(target_id or ""), 1 if success else 0, detail),
    )


def desk_id_for(uid):
    return "OPC-" + str(uid or "").upper()


_AVATAR_EXTS = ("jpg", "png", "webp")
_AVATAR_MAX_BYTES = 2 * 1024 * 1024
_AVATAR_MIN_BYTES = 32
_MEMBER_PERMS = ("partner", "hrbp", "governor")
_CUSTOM_ROLE_RE = re.compile(r"^r-[0-9a-f]{4}$")
_MEMBER_WRITE_FIELDS = ("name", "role", "alias", "dept", "seat", "perm", "joinedAt")
_MEMBER_COLOR_PALETTE = ("#3a78a8", "#3f7d5a", "#b07a2a", "#6f5a9e", "#b34a5e", "#2f8ea8", "#b0492f", "#2f6f66")
_MEMBER_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,23}$")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _avatars_dir():
    return os.path.join(BASE, "assets", "avatars")


def _avatars_backup_dir():
    return os.path.join(BASE, "backups", "avatars")


def _backup_existing_avatars(uid):
    """上传/覆盖前备份已有 <uid>.(jpg|png|webp) 到 app/backups/avatars/<uid>-<ts>.<ext>（可回滚）。"""
    src_dir = _avatars_dir()
    ts = time.strftime("%Y%m%d-%H%M%S")
    saved = []
    for ext in _AVATAR_EXTS:
        fp = os.path.join(src_dir, "%s.%s" % (uid, ext))
        if os.path.isfile(fp):
            try:
                bd = _avatars_backup_dir()
                os.makedirs(bd, exist_ok=True)
                dst = os.path.join(bd, "%s-%s.%s" % (uid, ts, ext))
                if os.path.abspath(fp) != os.path.abspath(dst):
                    shutil.copy2(fp, dst)
                saved.append(dst)
            except Exception:
                pass
    return saved


def _avatar_url(uid, ext, fp):
    try:
        ms = int(os.path.getmtime(fp) * 1000)
    except Exception:
        ms = 0
    return "/assets/avatars/%s.%s?v=%d" % (uid, ext, ms)


def avatar_url_for(uid):
    uid = str(uid or "")
    if not _MEMBER_ID_RE.match(uid):
        return ""
    pref = ""
    for m in (_LOADED_CONFIG.get("members") or []):
        if isinstance(m, dict) and m.get("id") == uid:
            pref = m.get("avatar") or ""
            break
    if pref == "placeholder":
        return ""
    if pref in _AVATAR_EXTS:
        fp = os.path.join(_avatars_dir(), "%s.%s" % (uid, pref))
        if os.path.isfile(fp):
            return _avatar_url(uid, pref, fp)
        return ""
    for ext in _AVATAR_EXTS:
        fp = os.path.join(_avatars_dir(), "%s.%s" % (uid, ext))
        if os.path.isfile(fp):
            return _avatar_url(uid, ext, fp)
    return ""


def _member_cfg(uid):
    for m in (_LOADED_CONFIG.get("members") or []):
        if isinstance(m, dict) and m.get("id") == uid:
            return m
    return {}


def _role_dict_has_code(code):
    """R-404：判断自定义角色 code 是否存在于 role_dict（只读短连接；失败按不存在）。"""
    try:
        con = sqlite3.connect(DB_PATH)
        try:
            return con.execute("SELECT 1 FROM role_dict WHERE code=?", (code,)).fetchone() is not None
        finally:
            con.close()
    except Exception:
        return False


def _member_perm_of(uid, cfgm=None):
    cfgm = cfgm if cfgm is not None else _member_cfg(uid)
    p = cfgm.get("perm")
    if p in _MEMBER_PERMS:
        return p
    if isinstance(p, str) and _CUSTOM_ROLE_RE.match(p) and _role_dict_has_code(p):
        return p
    if uid == governor_user_id():
        return "governor"
    if uid == hrbp_user_id():
        return "hrbp"
    return "partner"


class _MemberErr(Exception):
    def __init__(self, status, code, message, fields=None):
        Exception.__init__(self, message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or []


def _apply_loaded_config(fresh, warnings):
    global _LOADED_CONFIG, _CONFIG_WARNINGS, CONFIG_WARNING, CONFIG_OK, USERS, DEPTS
    _LOADED_CONFIG["company"] = fresh["company"]
    _LOADED_CONFIG["platform"] = fresh["platform"]
    _LOADED_CONFIG["departments"] = copy.deepcopy(fresh.get("departments") or [])
    _LOADED_CONFIG["members"] = copy.deepcopy(fresh.get("members") or [])
    _LOADED_CONFIG["hr"] = copy.deepcopy(fresh.get("hr") or {})
    _CONFIG_WARNINGS = warnings
    CONFIG_WARNING = "；".join(warnings)
    CONFIG_OK = not warnings
    USERS = [(m["id"], m["name"], m["alias"], m["role"], m["dept"], m["color"], 1 if m.get("is_boss") else 0)
             for m in _LOADED_CONFIG["members"]]
    DEPTS = [(d["name"], list(d["members"])) for d in _LOADED_CONFIG["departments"]]


def _save_members_config(mutator):
    """R-354：CONFIG_LOCK 内原子更新 office.config.json（.tmp→.bak→replace）；写后校验并热刷新内存名册。"""
    with CONFIG_LOCK:
        old_bytes = None
        existed = os.path.isfile(CONFIG_PATH)
        try:
            if existed:
                with open(CONFIG_PATH, "rb") as f:
                    old_bytes = f.read()
        except Exception:
            old_bytes = None
        raw_obj = None
        if existed:
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    raw_obj = loaded
            except Exception:
                raw_obj = None
        if not isinstance(raw_obj, dict):
            raw_obj = copy.deepcopy(DEFAULT_CONFIG)
        for key, val in DEFAULT_CONFIG.items():
            raw_obj.setdefault(key, copy.deepcopy(val))
        mutator(raw_obj)
        raw_obj["schemaVersion"] = 1
        directory = os.path.dirname(CONFIG_PATH) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".office.config.", suffix=".tmp", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                json.dump(raw_obj, f, ensure_ascii=False, indent=2)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            if existed:
                try:
                    shutil.copy2(CONFIG_PATH, CONFIG_PATH + ".bak")
                except Exception:
                    pass
            os.replace(tmp_path, CONFIG_PATH)
        except Exception:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise
    fresh, warnings, _cdb = _load_config_file()
    if warnings and existed and old_bytes is not None:
        try:
            with open(CONFIG_PATH, "wb") as f:
                f.write(old_bytes)
        except Exception:
            pass
        raise ValueError("config_invalid_after_write")
    _apply_loaded_config(fresh, warnings)
    return fresh


def _restore_config_snapshot(old_bytes):
    try:
        if old_bytes is None:
            if os.path.isfile(CONFIG_PATH):
                os.remove(CONFIG_PATH)
        else:
            with open(CONFIG_PATH, "wb") as f:
                f.write(old_bytes)
    except Exception:
        pass
    try:
        fresh, warnings, _cdb = _load_config_file()
        _apply_loaded_config(fresh, warnings)
    except Exception:
        pass


def _rewrite_roster_cache_after_members():
    try:
        partners = [m for m in (_LOADED_CONFIG.get("members") or []) if isinstance(m, dict) and not m.get("is_boss")]
        payload = {"schema": 1, "source": "config",
                   "synced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "refreshed_by": "member_edit",
                   "roles": {m["id"]: m.get("role", "") for m in partners},
                   "members": {m["id"]: {"name": m.get("name", ""), "alias": m.get("alias", ""), "role": m.get("role", "")} for m in partners}}
        _write_roster_cache(payload)
    except Exception:
        pass


def _audit_last_id(c):
    try:
        row = c.execute("SELECT last_insert_rowid() AS id").fetchone()
        return int(row["id"]) if row else 0
    except Exception:
        return 0


def _hr_member_validate(body, creating, existing_cfg=None):
    if not isinstance(body, dict):
        return None, (400, "invalid_body", "请求体必须是 JSON 对象", [])
    extra = [k for k in body.keys() if k not in _MEMBER_WRITE_FIELDS]
    if extra:
        return None, (400, "invalid_field", "包含不允许修改的字段：%s" % "、".join(str(x) for x in extra[:5]),
                      [{"field": str(k), "message": "不支持修改该字段"} for k in extra])
    clean = {}
    if "name" in body or creating:
        v = body.get("name")
        if not isinstance(v, str) or not v.strip():
            return None, (400, "missing_field", "姓名为必填项", [{"field": "name", "message": "姓名为必填项"}])
        v = v.strip()
        if len(v) > 20:
            return None, (400, "invalid_field", "姓名最多 20 个字", [{"field": "name", "message": "姓名须为 1–20 字"}])
        clean["name"] = v
    if "role" in body or creating:
        v = body.get("role")
        if not isinstance(v, str) or not v.strip():
            return None, (400, "missing_field", "职位为必填项", [{"field": "role", "message": "职位为必填项"}])
        v = v.strip()
        if not _valid_role(v):
            return None, (400, "invalid_role", "职位格式不合法（1–40 字，仅中文/字母/数字/空格/+/-/）",
                          [{"field": "role", "message": "职位格式不合法"}])
        clean["role"] = v
    if "alias" in body:
        v = body.get("alias")
        if v is None:
            v = ""
        # 花名自由填写（任意文本 ≤20 字、拒控制字符）；仅英文 1–16 位才写回 Cindy
        if not isinstance(v, str):
            return None, (400, "invalid_alias", "花名须为 0–20 字文本", [{"field": "alias", "message": "花名须为 0–20 字文本"}])
        v = v.strip()
        if len(v) > 20 or _has_control_chars(v):
            return None, (400, "invalid_alias", "花名须为 0–20 字文本", [{"field": "alias", "message": "花名须为 0–20 字文本"}])
        clean["alias"] = v
    elif creating:
        clean["alias"] = ""
    if "dept" in body:
        v = body.get("dept")
        if v is None:
            v = ""
        if not isinstance(v, str) or not v.strip() or len(v.strip()) > 20 or _has_control_chars(v):
            return None, (400, "invalid_field", "部门须为 1–20 字文本", [{"field": "dept", "message": "部门须为 1–20 字文本"}])
        clean["dept"] = v.strip()
    elif creating:
        clean["dept"] = "未分配"
    if "seat" in body:
        v = body.get("seat")
        if v is None:
            v = ""
        if not isinstance(v, str) or len(v.strip()) > 20 or _has_control_chars(v):
            return None, (400, "invalid_field", "工位号不合法", [{"field": "seat", "message": "工位号须为文本或空"}])
        clean["seat"] = v.strip()
    elif creating:
        clean["seat"] = ""
    if "perm" in body:
        v = body.get("perm")
        if not isinstance(v, str) or (v.strip() not in _MEMBER_PERMS and not _CUSTOM_ROLE_RE.match(v.strip())):
            return None, (400, "invalid_field", "角色须为 partner/hrbp/governor 或字典自定义角色", [{"field": "perm", "message": "角色不合法"}])
        clean["perm"] = v.strip()
    elif creating:
        clean["perm"] = "partner"
    if "joinedAt" in body:
        v = body.get("joinedAt")
        if v is None:
            v = ""
        if not isinstance(v, str) or (v.strip() != "" and not re.match(r"^\d{4}-\d{2}-\d{2}$", v.strip())):
            return None, (400, "invalid_field", "入职日期须为 YYYY-MM-DD 或空", [{"field": "joinedAt", "message": "入职日期须为 YYYY-MM-DD 或空"}])
        if v.strip():
            try:
                datetime.strptime(v.strip(), "%Y-%m-%d")
            except ValueError:
                return None, (400, "invalid_field", "入职日期不是有效日期", [{"field": "joinedAt", "message": "入职日期不是有效日期"}])
        clean["joinedAt"] = v.strip()
    elif creating:
        clean["joinedAt"] = ""
    if "name" in clean:
        ex_id = (existing_cfg or {}).get("id") or ""
        for m in (_LOADED_CONFIG.get("members") or []):
            if not isinstance(m, dict) or m.get("is_boss") or m.get("id") == ex_id:
                continue
            if m.get("active", True) is False:
                continue
            if (m.get("name") or "").strip() == clean["name"]:
                return None, (400, "duplicate_name", "在岗成员中已存在同名：%s" % clean["name"],
                              [{"field": "name", "message": "在岗成员中姓名不可重复"}])
    if not creating and not clean:
        return None, (400, "invalid_field", "请至少提交一项可修改字段", [{"field": "", "message": "请至少提交一项可修改字段"}])
    return clean, None


def _member_api_item(c, uid):
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if u is None:
        return None
    slot = c.execute("SELECT slot_id FROM slots WHERE user_id=?", (uid,)).fetchone()
    cfgm = _member_cfg(uid)
    active = ((_uget(u, "status", "active") or "active") != "left") and (cfgm.get("active", True) is not False)
    linked = bool(c.execute("SELECT 1 FROM cindy_roster_map WHERE uid=?", (uid,)).fetchone())
    return {"id": uid, "name": u["name"] or "", "alias": u["alias"] or "", "role": u["role"] or "",
            "dept": u["dept"] or "", "seat": (slot["slot_id"] if slot else (cfgm.get("seat") or "")),
            "perm": _member_perm_of(uid, cfgm), "active": bool(active), "status": ("active" if active else "left"),
            "joinedAt": _uget(u, "join_at", "") or cfgm.get("joinedAt", "") or "",
            "avatarUrl": avatar_url_for(uid), "cindyLinked": linked,
            "updatedAt": int(cfgm.get("updatedAt") or 0)}


def _occupy_slot(c, uid, slot_id):
    c.execute("UPDATE slots SET kind='active', user_id=?, origin_slot_id=CASE WHEN COALESCE(origin_slot_id,'')='' THEN slot_id ELSE origin_slot_id END WHERE slot_id=?", (uid, slot_id))


def _free_slot(c, uid):
    c.execute("UPDATE slots SET kind='reserved', user_id='' WHERE user_id=?", (uid,))


def _first_free_slot(c, dept):
    if not dept or dept == "未分配":
        return ""
    row = c.execute("SELECT slot_id FROM slots WHERE dept=? AND kind='reserved' AND COALESCE(user_id,'')='' ORDER BY seq ASC LIMIT 1", (dept,)).fetchone()
    return row["slot_id"] if row else ""


def mcp_token_public(row):
    return {
        "token_id": row["token_id"],
        "user_id": row["user_id"],
        "label": row["label"] or "",
        "created_at": row["created_at"],
        "bound_at": row["bound_at"] or "",
        "last_used_at": row["last_used_at"] or "",
    }


def hash_mcp_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_mcp_token(c, user_id, label=""):
    token = "opc_mcp_" + secrets.token_urlsafe(32)
    token_id = "mt_" + uuid.uuid4().hex[:12]
    token_hash = hash_mcp_token(token)
    ts = iso()
    clean_label = (label or "")[:80]
    c.execute(
        "INSERT INTO mcp_tokens(token_id,token_hash,user_id,label,created_at,bound_at,last_used_at,revoked_at,revoked_by) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (token_id, token_hash, user_id, clean_label, ts, ts, "", "", ""),
    )
    # 审计只记元数据（操作人、动作、对象、时间、结果），不含令牌明文或哈希
    audit(c, user_id, "mcp.token.issue", "mcp_token", token_id, 1, "channel=cli")
    return {"token_id": token_id, "user_id": user_id, "token": token, "label": clean_label, "created_at": ts, "bound_at": ts}


def mcp_available_tools(me):
    if me["is_boss"]:
        return ["office_me", "office_get_daily", "office_list_ideas",
                "office_list_pm", "office_send_pm", "office_mark_pm_read",
                "office_list_groups", "office_get_group", "office_create_group",
                "office_invite_group", "office_send_group_message", "office_respond_group_invite"]
    tools = ["office_me", "office_set_status", "office_get_daily", "office_save_daily",
             "office_confirm_daily", "office_list_ideas", "office_submit_idea",
             "office_list_pm", "office_send_pm", "office_mark_pm_read",
             "office_list_groups", "office_get_group", "office_create_group",
             "office_invite_group", "office_respond_group_invite",
             "office_send_group_message", "office_report_group_message", "office_submit_report"]
    if hr_m23 is not None:
        tools = tools + hr_m23.mcp_available_tools(me)
    return tools

def status_info(row):
    if row is None or not row["value"]:
        return {"label": "未知", "cls": "unknown", "src": "尚未设置", "at": "—", "value": ""}
    try:
        dt = datetime.strptime(row["updated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return {"label": "未知", "cls": "unknown", "src": "尚未设置", "at": "—", "value": ""}
    mins = (now_utc() - dt).total_seconds() / 60.0
    if mins > EXPIRE_MIN:
        return {"label": "未确认", "cls": "unknown", "src": (row["source"] or "手动设置") + "（已超时）", "at": row["updated_at"], "value": row["value"]}
    cls = {"工作中": "working", "休息": "rest", "离开": "leave"}.get(row["value"], "leave")
    return {"label": row["value"], "cls": cls, "src": row["source"] or "手动设置", "at": row["updated_at"], "value": row["value"]}


LIVE_STALE_MS = 15 * 60 * 1000  # 防僵死：最新消息时间超过 15 分钟视为残留，不算工作中


def _ts_to_ms(value):
    """把毫秒时间戳/数字字符串/ISO UTC 字符串转成毫秒整数；无效返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(float(text))
        except Exception:
            pass
        try:
            dt = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            return int(dt.timestamp() * 1000)
        except Exception:
            return None
    return None


def _ms_iso(ms):
    try:
        if ms is None or ms <= 0:
            return ""
        return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return ""


def _open_cindy_ro(path):
    """只读打开 Cindy 库：优先 file:...?mode=ro；失败退回普通连接 + PRAGMA query_only=1。"""
    try:
        uri = pathlib.Path(path).resolve().as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=1.0)
        con.execute("PRAGMA busy_timeout=300")
        return con
    except Exception:
        con = sqlite3.connect(path, timeout=1.0)
        try:
            con.execute("PRAGMA query_only=1")
            con.execute("PRAGMA busy_timeout=300")
        except Exception:
            try:
                con.close()
            except Exception:
                pass
            raise
        return con


def _match_bot_member(display_name, members):
    """bot_profiles.display_name（如「成员甲（AI应用开发工程师·Alex）」）按中文名+花名匹配伙伴。"""
    if not isinstance(display_name, str) or not display_name.strip():
        return None
    dn = display_name.strip()
    for m in members:
        if m.get("is_boss"):
            continue
        name = m.get("name") or ""
        alias = m.get("alias") or ""
        if not name:
            continue
        if (dn.startswith(name + "（") or dn == name) and (not alias or alias in dn):
            return m["id"]
    for m in members:
        if m.get("is_boss"):
            continue
        name = m.get("name") or ""
        alias = m.get("alias") or ""
        if name and name in dn and (not alias or alias in dn):
            return m["id"]
    return None


def _parse_created_bot_id(raw):
    if not raw:
        return ""
    try:
        obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except Exception:
        return ""
    if isinstance(obj, dict) and isinstance(obj.get("botId"), str):
        return obj["botId"]
    return ""


def _resolve_cindy_db():
    """路径优先级：OFFICE_CINDY_DB 环境变量 > office.config.json 的 cindy_activity_db > 自动发现 %APPDATA%/Cindy/cindy-*.db。"""
    env = (os.environ.get("OFFICE_CINDY_DB") or "").strip()
    if env:
        return os.path.abspath(env), "env"
    if _CFG_CINDY_DB:
        return os.path.abspath(_CFG_CINDY_DB), "config"
    appdata = (os.environ.get("APPDATA") or "").strip()
    if not appdata:
        return "", ""
    cdir = os.path.join(appdata, "Cindy")
    if not os.path.isdir(cdir):
        return "", ""
    try:
        names = os.listdir(cdir)
    except OSError:
        return "", ""
    best = ""
    best_mtime = -1.0
    for fn in names:
        if not fn.startswith("cindy-") or not fn.endswith(".db") or fn == "cindy-local-v1.db":
            continue
        fp = os.path.join(cdir, fn)
        if not os.path.isfile(fp):
            continue
        con = None
        try:
            con = _open_cindy_ro(fp)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "sessions" in tables and "bot_profiles" in tables:
                mt = os.path.getmtime(fp)
                if mt > best_mtime:
                    best_mtime = mt
                    best = fp
        except Exception:
            pass
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass
    return best, "auto"


# ---------------- R-326-B 名册解析 / 缓存快照 / 启动同步 ----------------
_ROLE_MAX_LEN = 40
_ROLE_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9 +\-/]+$")
_ALIAS_RE = re.compile(r"^[A-Za-z]{1,16}$")
_DISPLAY_NAME_RE = re.compile(r"^([^（）()·\s]+)（([^（）()]+)）$")


def _valid_role(role):
    """职位允许清单：中文汉字、ASCII 字母数字、空格、+、-、/；非空、≤40 字、无控制字符（拒绝括号/·/其它标点/emoji）。"""
    if not isinstance(role, str):
        return False
    val = role.strip()
    if not val or len(val) > _ROLE_MAX_LEN or _has_control_chars(val):
        return False
    return bool(_ROLE_RE.fullmatch(val))


def parse_display_name(dn):
    """解析 Cindy bot_profiles.display_name：`<中文名>（<职位>·<英文花名>）`（全角括号，· 为 U+00B7）。
    成功返回 (role, alias)，失败返回 None（不抛异常）。"""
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
    role = role_raw.strip()
    alias = alias_raw.strip()
    if not _valid_role(role):
        return None
    if not _ALIAS_RE.fullmatch(alias):
        return None
    return role, alias


def parse_display_name_parts(dn):
    """解析 display_name 为 (name, role, alias)；失败返回 None（供名册权威同步 name/alias/role）。"""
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


def _read_roster_cache(partner_ids):
    """读取本地缓存快照 office.roster.cache.json；只采纳 schema=1 且 uid 属于 12 位伙伴、role 合法的条目。"""
    try:
        with open(ROSTER_CACHE_PATH, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except Exception:
        return {}
    if not isinstance(obj, dict):
        return {}
    schema = obj.get("schema")
    if type(schema) is not int or schema != 1:
        return {}
    roles = obj.get("roles")
    if not isinstance(roles, dict):
        return {}
    allowed = set(partner_ids)
    out = {}
    for uid, role in roles.items():
        if isinstance(uid, str) and uid in allowed and _valid_role(role):
            out[uid] = role.strip()
    return out


def _read_roster_cache_members(partner_ids):
    """读取缓存快照中的 members 字段（name/alias/role）；仅采纳 schema=1、uid 在 12 伙伴且 role 合法条目。"""
    try:
        with open(ROSTER_CACHE_PATH, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except Exception:
        return {}
    if not isinstance(obj, dict) or obj.get("schema") != 1:
        return {}
    raw = obj.get("members")
    if not isinstance(raw, dict):
        return {}
    allowed = set(partner_ids)
    out = {}
    for uid, val in raw.items():
        if uid not in allowed or not isinstance(val, dict):
            continue
        role = val.get("role")
        name = val.get("name")
        alias = val.get("alias")
        if not isinstance(role, str) or not _valid_role(role):
            continue
        if not isinstance(name, str) or not name.strip() or _has_control_chars(name):
            continue
        if not isinstance(alias, str):
            alias = ""
        out[uid] = {"name": name.strip(), "alias": alias.strip(), "role": role.strip()}
    return out


def _write_roster_cache(payload):
    """原子写缓存快照：同目录 .tmp → fsync → os.replace；失败向上抛由调用方告警不阻塞。"""
    directory = os.path.dirname(ROSTER_CACHE_PATH) or "."
    os.makedirs(directory, exist_ok=True)
    tmp_path = ROSTER_CACHE_PATH + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, ROSTER_CACHE_PATH)
    except Exception:
        try:
            if os.path.isfile(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        raise


def _roster_cindy_candidates():
    """按优先级给候选 Cindy 活动库（只读）：OFFICE_CINDY_DB > config cindy_activity_db > 自动发现（mtime 倒序最多 3 个）。"""
    env = (os.environ.get("OFFICE_CINDY_DB") or "").strip()
    if env:
        return [os.path.abspath(env)]
    if _CFG_CINDY_DB:
        return [os.path.abspath(_CFG_CINDY_DB)]
    appdata = (os.environ.get("APPDATA") or "").strip()
    if not appdata:
        return []
    cdir = os.path.join(appdata, "Cindy")
    if not os.path.isdir(cdir):
        return []
    try:
        names = os.listdir(cdir)
    except OSError:
        return []
    found = []
    for fn in names:
        if not fn.startswith("cindy-") or not fn.endswith(".db") or fn == "cindy-local-v1.db":
            continue
        fp = os.path.join(cdir, fn)
        if not os.path.isfile(fp):
            continue
        con = None
        try:
            con = _open_cindy_ro(fp)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "sessions" in tables and "bot_profiles" in tables:
                found.append((os.path.getmtime(fp), fp))
        except Exception:
            pass
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass
    found.sort(key=lambda item: item[0], reverse=True)
    return [fp for _mt, fp in found[:3]]


def _read_cindy_profiles(path):
    """只读查询 bot_profiles(id, display_name)；库锁/超时/无表返回 None（最多 1 次 300ms 重试）。不写库、不读正文。"""
    if not path or not os.path.isfile(path):
        return None
    for attempt in (0, 1):
        con = None
        try:
            con = _open_cindy_ro(path)
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "bot_profiles" not in tables:
                return None
            rows = con.execute("SELECT id, display_name FROM bot_profiles").fetchall()
            return [(r[0], r[1]) for r in rows]
        except Exception:
            if attempt == 0:
                time.sleep(0.3)
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass
    return None


def _collect_cindy_profiles_map(members, uid_to_bot=None):
    """遍历候选 Cindy 库，返回首个可解析的 bot_profiles 映射：
    {"available": bool, "members": {uid: {name,role,alias,display_name}}, "bot_ids": {uid: bot_id},
     "unmatched": [...], "parse_failed": [...]}。
    匹配优先级：平台持久映射 cindy_roster_map(uid→bot_id) > 当前 display_name 匹配（兼容 R-326-B）。"""
    result = {"available": False, "members": {}, "bot_ids": {}, "unmatched": [], "parse_failed": []}
    uid_to_bot = uid_to_bot or {}
    partner_ids = {m["id"] for m in members if not m.get("is_boss")}
    for path in _roster_cindy_candidates():
        rows = _read_cindy_profiles(path)
        if rows is None:
            continue
        by_id = {bid: dn for bid, dn in rows}
        out, bot_ids, unmatched, parse_failed = {}, {}, [], []
        used = set()
        for uid, bid in uid_to_bot.items():
            if uid not in partner_ids or bid not in by_id:
                continue
            dn = by_id[bid]
            parts = parse_display_name_parts(dn)
            used.add(bid)
            if parts is None:
                parse_failed.append(uid)
                continue
            out[uid] = {"name": parts[0], "role": parts[1], "alias": parts[2], "display_name": dn.strip()}
            bot_ids[uid] = bid
        for bid, dn in rows:
            if bid in used:
                continue
            uid = _match_bot_member(dn, members)
            if not uid:
                unmatched.append(dn if isinstance(dn, str) else "")
                continue
            if uid in out:
                continue
            parts = parse_display_name_parts(dn)
            if parts is None:
                parse_failed.append(uid)
                continue
            out[uid] = {"name": parts[0], "role": parts[1], "alias": parts[2], "display_name": dn.strip()}
            bot_ids[uid] = bid
            used.add(bid)
        if out:
            result.update({"available": True, "members": out, "bot_ids": bot_ids, "unmatched": unmatched,
                           "parse_failed": list(dict.fromkeys(parse_failed))})
            return result
    return result


def _collect_cindy_roles(members):
    """遍历候选 Cindy 库，取首个 bot_profiles 至少 1 行命中 12 伙伴且可解析的库。
    返回 {"available": bool, "roles": {uid: role}, "unmatched": [dn...], "parse_failed": [uid...]}。"""
    result = {"available": False, "roles": {}, "unmatched": [], "parse_failed": []}
    for path in _roster_cindy_candidates():
        rows = _read_cindy_profiles(path)
        if rows is None:
            continue
        roles = {}
        unmatched = []
        parse_failed = []
        for _bid, dn in rows:
            uid = _match_bot_member(dn, members)
            if not uid:
                unmatched.append(dn if isinstance(dn, str) else "")
                continue
            parsed = parse_display_name(dn)
            if parsed is None:
                parse_failed.append(uid)
                continue
            roles[uid] = parsed[0]
        if roles:
            result.update({"available": True, "roles": roles, "unmatched": unmatched, "parse_failed": parse_failed})
            return result
    return result


def resolve_effective_roster(c):
    """名册启动同步一次（在 init_db() 内、seed/upsert 之前调用）。
    以 Cindy display_name 为唯一权威（name/alias/role；解析 `<中文名>（<职位>·<英文花名>）`），
    逐人回退：Cindy 解析成功 > 本地缓存快照 members/roles > DB 现有 users > config/DEFAULT_MEMBERS。
    同步内存 _LOADED_CONFIG["members"] 与 USERS；成功时逐人合并写缓存与 cindy_roster_map；不写 audit、不改 office.config.json。"""
    global USERS, ROSTER_SYNC
    members = _LOADED_CONFIG["members"]
    partners = [m for m in members if not m.get("is_boss")]
    partner_ids = [m["id"] for m in partners]
    partner_by_id = {m["id"]: m for m in partners}

    db_rows = {}
    try:
        for r in c.execute("SELECT id, name, alias, role FROM users").fetchall():
            uid = r[0]
            db_rows[uid] = {"name": r[1] if isinstance(r[1], str) else "",
                            "alias": r[2] if isinstance(r[2], str) else "",
                            "role": r[3] if isinstance(r[3], str) else ""}
    except Exception:
        db_rows = {}
    uid_to_bot = {}
    try:
        for r in c.execute("SELECT uid, bot_id FROM cindy_roster_map").fetchall():
            if isinstance(r[0], str) and isinstance(r[1], str):
                uid_to_bot[r[0]] = r[1]
    except Exception:
        uid_to_bot = {}

    cache_roles = _read_roster_cache(partner_ids)
    cache_members = {k: v for k, v in _read_roster_cache_members(partner_ids).items() if k in cache_roles}
    synced = _collect_cindy_profiles_map(members, uid_to_bot)
    cindy_members = synced["members"]
    updated = [uid for uid in partner_ids if uid in cindy_members]

    effective = {}
    used_cache = False
    for m in partners:
        uid = m["id"]
        if uid in cindy_members:
            cm = cindy_members[uid]
            effective[uid] = {"name": cm["name"], "alias": cm["alias"], "role": cm["role"]}
            continue
        if uid in cache_members:
            effective[uid] = dict(cache_members[uid])
            used_cache = True
            continue
        db = db_rows.get(uid) or {}
        db_role = db.get("role", "").strip() if isinstance(db.get("role"), str) else ""
        if uid in cache_roles:
            role_eff = cache_roles[uid]
            used_cache = True
        elif db_role and len(db_role) <= _ROLE_MAX_LEN and not _has_control_chars(db_role):
            role_eff = db_role
        else:
            role_eff = m["role"]
        name_eff = db.get("name", "").strip() or m["name"]
        alias_db = db.get("alias", "")
        alias_eff = alias_db.strip() if isinstance(alias_db, str) and alias_db.strip() else (m.get("alias") or "")
        effective[uid] = {"name": name_eff, "alias": alias_eff, "role": role_eff}

    warnings = []
    if not synced["available"]:
        source = "cache" if used_cache else "config"
        ok = False
        if used_cache:
            warnings.append("名册职位同步：Cindy 暂不可用，已回退上次同步值")
        else:
            warnings.append("名册职位同步：Cindy 暂不可用，已回退配置名册")
    else:
        source = "cindy"
        ok = True
        missing = [uid for uid in partner_ids if uid not in cindy_members]
        if missing:
            ok = False
            names = "、".join(partner_by_id[uid]["name"] for uid in missing)
            warnings.append("名册职位同步：部分成员未能从 Cindy 解析（%s），已回退上次同步值或配置" % names)
        if synced.get("unmatched"):
            ok = False
            warnings.append("名册职位同步：Cindy 有 %d 条 bot 档案未匹配到 12 位伙伴，已忽略" % len(synced["unmatched"]))

    if cindy_members:
        # 逐人合并：本次成功成员更新缓存；失败/未匹配成员保留缓存旧值；至少 1 人成功才写
        merged_members = {}
        for uid in partner_ids:
            if uid in cindy_members:
                cm = cindy_members[uid]
                merged_members[uid] = {"name": cm["name"], "alias": cm["alias"], "role": cm["role"]}
            elif uid in cache_members:
                merged_members[uid] = dict(cache_members[uid])
        payload = {
            "schema": 1,
            "source": "cindy",
            "synced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "roles": {uid: merged_members[uid]["role"] for uid in partner_ids if uid in merged_members},
            "members": merged_members,
        }
        try:
            _write_roster_cache(payload)
        except Exception as exc:
            ok = False
            warnings.append("名册职位同步：缓存快照写入失败（%s）" % type(exc).__name__)

    # 持久化 uid→bot_id 映射（改名/改职位/改花名后仍可定位）
    try:
        for uid in updated:
            bid = synced["bot_ids"].get(uid)
            if bid:
                c.execute(
                    "INSERT INTO cindy_roster_map(uid,bot_id,display_name,updated_at) VALUES(?,?,?,?) "
                    "ON CONFLICT(uid) DO UPDATE SET bot_id=excluded.bot_id, display_name=excluded.display_name, updated_at=excluded.updated_at",
                    (uid, bid, cindy_members[uid]["display_name"], iso()))
    except Exception:
        pass

    for m in partners:
        eff = effective[m["id"]]
        m["name"] = eff["name"]
        m["alias"] = eff["alias"]
        m["role"] = eff["role"]
    USERS = [(m["id"], m["name"], m["alias"], m["role"], m["dept"], m["color"], 1 if m.get("is_boss") else 0)
             for m in members]
    ROSTER_SYNC = {"ok": bool(ok), "source": source, "updated": updated, "warning": "；".join(warnings)}
    return ROSTER_SYNC


def apply_roster_member_from_cindy(c, uid, bot_id, display_name):
    """R-336 写成功即时刷新平台名册：Cindy display_name 权威 → users/_LOADED_CONFIG/ROSTER_SYNC/缓存（不回写 config.members 文件）。"""
    global USERS, ROSTER_SYNC
    parts = parse_display_name_parts(display_name)
    if not parts:
        return False
    name, role, alias = parts
    found = False
    for m in _LOADED_CONFIG["members"]:
        if m.get("id") == uid and not m.get("is_boss"):
            m["name"], m["role"], m["alias"] = name, role, alias
            found = True
            break
    if not found:
        return False
    USERS = [(m["id"], m["name"], m["alias"], m["role"], m["dept"], m["color"], 1 if m.get("is_boss") else 0)
             for m in _LOADED_CONFIG["members"]]
    c.execute("UPDATE users SET name=?, role=?, alias=? WHERE id=?", (name, role, alias, uid))
    c.execute(
        "INSERT INTO cindy_roster_map(uid,bot_id,display_name,updated_at) VALUES(?,?,?,?) "
        "ON CONFLICT(uid) DO UPDATE SET bot_id=excluded.bot_id, display_name=excluded.display_name, updated_at=excluded.updated_at",
        (uid, bot_id, display_name, iso()))
    partners = [m for m in _LOADED_CONFIG["members"] if not m.get("is_boss")]
    payload = {
        "schema": 1, "source": "cindy",
        "synced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "roles": {m["id"]: m["role"] for m in partners},
        "members": {m["id"]: {"name": m["name"], "alias": m.get("alias", ""), "role": m["role"]} for m in partners},
    }
    try:
        _write_roster_cache(payload)
    except Exception:
        pass
    ROSTER_SYNC = {"ok": True, "source": "cindy", "updated": [uid], "warning": ""}
    return True


def _cindy_read_ensure_tables(c):
    mod = _cindy_read_module()
    if mod is not None and hasattr(mod, "ensure_tables"):
        return mod.ensure_tables(c)
    return None


def _cindy_read_module():
    global _CINDY_READ_MOD
    if _CINDY_READ_MOD is not None and _CINDY_READ_MOD is not False:
        return _CINDY_READ_MOD
    try:
        import cindy_read as _mod
        _CINDY_READ_MOD = _mod
    except Exception:
        _CINDY_READ_MOD = False
    return _CINDY_READ_MOD if _CINDY_READ_MOD is not False else None


_CINDY_READ_MOD = None
_CINDY_LAST_ROSTER = {}
_CINDY_READ_THREAD_STARTED = False


def collect_live_work():
    """R-336：优先读 cindy_read 的平台只读镜像缓存（不把同步放进 HTTP 链路）；镜像尚未同步或模块缺失时
    回退 R-322 直读（只读时间戳/标题/状态元信息，不读正文，不写库）。返回 (available, warning, by_uid)。
    """
    mod = _cindy_read_module()
    if mod is not None and hasattr(mod, "collect_live_work"):
        pc = None
        try:
            _cpath, _csrc = _resolve_cindy_db()
            pc = conn()
            res = mod.collect_live_work(pc, cindy_path=(_cpath or None), members=None, sync=False)
            if isinstance(res, tuple) and len(res) == 3:
                avail, warn, by_uid = res
                if avail or (isinstance(warn, str) and "尚未同步" not in warn):
                    return avail, warn, by_uid
        except Exception:
            pass
        finally:
            if pc is not None:
                try:
                    pc.close()
                except Exception:
                    pass
    return _collect_live_work_direct()


def _collect_live_work_direct():
    """R-322：每次请求现开只读连接查询 Cindy 活动库（只读时间戳/标题/状态元信息，不读正文，不写库）。
    返回 (available, warning, by_uid)；by_uid[uid] = {status, live, current_work, last_work}。
    """
    path, _source = _resolve_cindy_db()
    if not path or not os.path.isfile(path):
        return False, "未找到 Cindy 活动库，已降级为未确认", {}
    con = None
    try:
        con = _open_cindy_ro(path)
        con.row_factory = sqlite3.Row
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "sessions" not in tables:
            raise RuntimeError("sessions 表不存在")
        base_cols = "id, title, status, active_turn_started_at, last_turn_ended_at, last_activity_at, updated_at"
        try:
            sess_rows = con.execute(
                "SELECT %s, source, created_by_session FROM sessions" % base_cols
            ).fetchall()
        except Exception:
            sess_rows = con.execute(
                "SELECT %s, '' AS source, created_by_session FROM sessions" % base_cols
            ).fetchall()
        bot_profiles = []
        if "bot_profiles" in tables:
            try:
                bot_profiles = con.execute("SELECT id, display_name, canonical_session_id FROM bot_profiles").fetchall()
            except Exception:
                bot_profiles = []
        links = []
        if "bot_session_links" in tables:
            try:
                links = con.execute(
                    "SELECT bot_id, session_id, role, archived_at FROM bot_session_links WHERE archived_at IS NULL"
                ).fetchall()
            except Exception:
                try:
                    links = con.execute(
                        "SELECT bot_id, session_id, '' AS role, archived_at FROM bot_session_links WHERE archived_at IS NULL"
                    ).fetchall()
                except Exception:
                    links = []
        msg_max = {}
        if "messages" in tables:
            try:
                for r in con.execute("SELECT session_id, MAX(created_at) AS mx FROM messages GROUP BY session_id").fetchall():
                    mm = _ts_to_ms(r["mx"])
                    if mm is not None:
                        msg_max[str(r["session_id"])] = mm
            except Exception:
                msg_max = {}
    except Exception as exc:
        return False, "Cindy 活动库不可用（%s），已降级为未确认" % type(exc).__name__, {}
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass

    members = [m for m in _LOADED_CONFIG["members"] if not m.get("is_boss")]
    bot_to_uid = {}
    canonical = {}
    for bp in bot_profiles:
        try:
            uid = _match_bot_member(bp["display_name"], members)
            bid = bp["id"]
            cid = bp["canonical_session_id"]
        except Exception:
            continue
        if not uid or not bid:
            continue
        bot_to_uid[bid] = uid
        if cid:
            canonical.setdefault(uid, set()).add(str(cid))
    linked = {}
    group_linked = {}
    for ln in links:
        try:
            bid = ln["bot_id"]
            sid = str(ln["session_id"])
            role = ln["role"] if "role" in ln.keys() else ""
        except Exception:
            continue
        uid = bot_to_uid.get(bid)
        if not uid:
            continue
        linked.setdefault(sid, set()).add(uid)
        if role == "group":
            group_linked.setdefault(sid, set()).add(uid)

    now_ms = int(time.time() * 1000)
    per = {m["id"]: {"running": [], "stale": [], "all": []} for m in members}
    for row in sess_rows:
        sid = str(row["id"])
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
        # 最终口径：归属只认 bot_session_links / canonical_session_id / created_by_session.botId，不靠 title 前缀
        owners = set()
        owners |= linked.get(sid, set())
        for uid, cids in canonical.items():
            if sid in cids:
                owners.add(uid)
        bid = _parse_created_bot_id(row["created_by_session"])
        if bid and bid in bot_to_uid:
            owners.add(bot_to_uid[bid])
        if not owners:
            continue
        started = _ts_to_ms(row["active_turn_started_at"])
        ended = _ts_to_ms(row["last_turn_ended_at"])
        # v2：优先用 messages 表该会话最新消息时间；无 messages/无消息行时退回 max(last_activity_at, updated_at)
        fallback_vals = [x for x in (_ts_to_ms(row["last_activity_at"]), _ts_to_ms(row["updated_at"])) if x is not None]
        activity = msg_max.get(sid)
        if activity is None:
            activity = max(fallback_vals) if fallback_vals else None
        # 运行中判定：未归档/删除 + 本轮开始 >= 上一轮结束（毫秒精度用 >=）+ 最新消息时间距今 ≤ 15 分钟（防僵死）
        candidate_flag = (status == "active" and started is not None and (ended is None or started >= ended))
        fresh_flag = (activity is not None and (now_ms - activity) <= LIVE_STALE_MS)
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
                # 候选运行会话但最新消息时间超 15 分钟（防残留超时）
                per[uid]["stale"].append(rec)

    by_uid = {}
    for m in members:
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
            # 产品经理口径：current_work 只输出 title/started_at/updated_at（不输出 running_count）
            current_work = {"title": best["title"], "started_at": started_iso, "updated_at": updated_iso}
            live_flag = True
        elif stale_runs:
            # 有候选运行会话但均超时未更新（无其他新鲜运行中）：主状态「未确认」，last_work 仍返回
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


def live_status_item(live_available, by_uid, uid, st_row):
    manual = status_info(st_row) if st_row is not None else None
    if not live_available:
        return {
            "status": {"label": "未确认", "cls": "unknown", "src": "暂无真实工作数据", "at": "—", "value": ""},
            "live": False, "manual_status": manual, "current_work": None, "last_work": None,
        }
    info = by_uid.get(uid)
    if info is None:
        info = {
            "status": {"label": "空闲", "cls": "idle", "src": "Cindy 当前无运行任务", "at": "—", "value": "空闲"},
            "live": True, "current_work": None, "last_work": None,
        }
    return {
        "status": dict(info["status"]), "live": bool(info["live"]), "manual_status": manual,
        "current_work": copy.deepcopy(info["current_work"]), "last_work": copy.deepcopy(info["last_work"]),
    }


def user_public(r):
    return {"id": r["id"], "name": member_display_name(r), "alias": r["alias"], "role": r["role"], "dept": r["dept"], "color": r["color"], "is_boss": bool(r["is_boss"])}


def users_map(c):
    return {r["id"]: r for r in c.execute("SELECT * FROM users").fetchall()}


def is_governor(me):
    gid = governor_user_id()
    return bool(gid) and me["id"] == gid


def group_member(c, gid, uid):
    return c.execute("SELECT * FROM group_members WHERE group_id=? AND user_id=?", (gid, uid)).fetchone()


def group_unread(c, gid, uid):
    lr = c.execute("SELECT last_read_id FROM group_reads WHERE group_id=? AND user_id=?", (gid, uid)).fetchone()
    last = lr["last_read_id"] if lr else 0
    return c.execute(
        "SELECT COUNT(*) FROM group_messages WHERE group_id=? AND id>? AND sender_id!=? AND kind='msg'",
        (gid, last, uid),
    ).fetchone()[0]


def mark_group_read(c, gid, uid):
    mx = c.execute("SELECT COALESCE(MAX(id),0) FROM group_messages WHERE group_id=?", (gid,)).fetchone()[0]
    c.execute(
        "INSERT INTO group_reads(group_id,user_id,last_read_id) VALUES(?,?,?) "
        "ON CONFLICT(group_id,user_id) DO UPDATE SET last_read_id=excluded.last_read_id",
        (gid, uid, mx),
    )


def sys_msg(c, gid, text):
    c.execute("INSERT INTO group_messages(group_id,sender_id,kind,content,created_at) VALUES(?,?,?,?,?)", (gid, "system", "system", text, iso()))


def boss_unread_pm(c):
    return c.execute("SELECT COUNT(*) FROM dm_messages WHERE sender_id!='boss' AND read_by_boss=0").fetchone()[0]


def emp_unread_pm(c, emp_id):
    return c.execute("SELECT COUNT(*) FROM dm_messages WHERE emp_id=? AND sender_id='boss' AND read_by_emp=0", (emp_id,)).fetchone()[0]


def unread_reports_count(c):
    return c.execute("SELECT COUNT(*) FROM owner_reports WHERE read_at=''").fetchone()[0]


def invites_count(c, uid="boss"):
    return c.execute(
        "SELECT COUNT(*) FROM group_members gm JOIN groups g ON g.id=gm.group_id "
        "WHERE gm.user_id=? AND gm.state='invited' AND g.status!='archived'", (uid,)
    ).fetchone()[0]


def nav_counts(c, me):
    if me["is_boss"]:
        unread_pm = boss_unread_pm(c)
        unread_rep = unread_reports_count(c)
        joined_unread = 0
        for r in c.execute(
            "SELECT gm.group_id FROM group_members gm JOIN groups g ON g.id=gm.group_id "
            "WHERE gm.user_id='boss' AND gm.state='active' AND g.status!='archived'"
        ).fetchall():
            joined_unread += group_unread(c, r["group_id"], "boss")
        return {"pm_unread": unread_pm, "reports_unread": unread_rep, "inbox_unread": unread_pm + unread_rep,
                "invites": invites_count(c), "groups_unread": joined_unread}
    pm_unread = emp_unread_pm(c, me["id"]) + v11.peer_unread(c, me["id"])
    groups_unread = 0
    for r in c.execute(
        "SELECT gm.group_id FROM group_members gm JOIN groups g ON g.id=gm.group_id "
        "WHERE gm.user_id=? AND gm.state='active' AND g.status!='archived'", (me["id"],)
    ).fetchall():
        groups_unread += group_unread(c, r["group_id"], me["id"])
    return {"pm_unread": pm_unread, "groups_unread": groups_unread, "is_governor": is_governor(me)}


def report_public(r, um):
    sender = um.get(r["sender_id"])
    keys = r.keys()
    src_author = um.get(r["source_author_id"]) if ("source_author_id" in keys and r["source_author_id"]) else None
    return {
        "id": r["id"], "group_id": r["group_id"], "group_name": r["g_name"] if "g_name" in keys else "",
        "group_status": r["g_status"] if "g_status" in keys else "",
        "sender": user_public(sender) if sender else None,
        "conclusion": r["conclusion"], "decision": r["decision"], "next_step": r["next_step"],
        "created_at": r["created_at"], "read_at": r["read_at"],
        "kind": (r["kind"] if ("kind" in keys and r["kind"]) else "card"),
        "msg_id": (r["msg_id"] if "msg_id" in keys else ""),
        "source_author": user_public(src_author) if src_author else None,
    }


REPORT_SQL = (
    "SELECT r.*, g.name AS g_name, g.purpose AS g_purpose, g.status AS g_status "
    "FROM owner_reports r LEFT JOIN groups g ON g.id=r.group_id "
)


def group_summary_row(c, g, uid_me):
    owner = c.execute("SELECT * FROM users WHERE id=?", (g["owner_id"],)).fetchone()
    mc = c.execute("SELECT COUNT(*) FROM group_members WHERE group_id=? AND state='active'", (g["id"],)).fetchone()[0]
    last = c.execute("SELECT * FROM group_messages WHERE group_id=? ORDER BY id DESC LIMIT 1", (g["id"],)).fetchone()
    return {
        "id": g["id"], "name": g["name"], "purpose": g["purpose"], "owner_id": g["owner_id"],
        "owner_name": member_display_name(owner) if owner else "", "status": g["status"], "created_at": g["created_at"],
        "member_count": mc,
        "last_text": (last["content"] if last else ""), "last_kind": (last["kind"] if last else ""),
        "last_at": (last["created_at"] if last else ""),
        "unread": group_unread(c, g["id"], uid_me),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "OPCOfficeLocal/1.1"

    def log_message(self, fmt, *args):
        pass

    # ---------------- basic I/O ----------------
    def _send_json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        self._last_body_bad = False
        try:
            ln = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            ln = 0
        if ln <= 0:
            return {}
        raw = self.rfile.read(ln)
        try:
            obj = json.loads(raw.decode("utf-8"))
            if isinstance(obj, dict):
                return obj
            self._last_body_bad = True
            return {}
        except Exception:
            self._last_body_bad = True
            return {}

    def _auth(self):
        self._auth_via = ""
        h = self.headers.get("Authorization", "")
        if not h.startswith("Bearer "):
            return None, None
        tok = h[7:].strip()
        if not tok:
            return None, None
        uid = TOKENS.get(tok)
        if uid:
            c = conn()
            row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            c.close()
            if row and (_uget(row, "status", "active") or "active") == "left":
                return None, None
            if row:
                self._auth_via = "session"
                return (tok, row)
            return None, None
        # R-313 方式 A：既有员工端读写接口接受个人令牌（mcp_tokens，Bearer）。
        # 身份只按令牌哈希解析，不从请求体自报；已撤销/已离职账号的令牌一律 401。
        with LOCK:
            c = conn()
            try:
                tr = c.execute("SELECT * FROM mcp_tokens WHERE token_hash=?", (hash_mcp_token(tok),)).fetchone()
                if not tr or tr["revoked_at"]:
                    return None, None
                u = c.execute("SELECT * FROM users WHERE id=?", (tr["user_id"],)).fetchone()
                if not u:
                    return None, None
                if "status" in u.keys() and u["status"] == "left":
                    return None, None
                ts = iso()
                if not tr["bound_at"]:
                    c.execute("UPDATE mcp_tokens SET bound_at=?, last_used_at=? WHERE token_id=?", (ts, ts, tr["token_id"]))
                else:
                    c.execute("UPDATE mcp_tokens SET last_used_at=? WHERE token_id=?", (ts, tr["token_id"]))
                c.commit()
                self._auth_via = "token"
                return (tok, u)
            except sqlite3.Error:
                return None, None
            finally:
                c.close()

    def _token_channel_allowed(self, method, path):
        """R-313 方式 A：个人令牌只开放通信类接口（/api/pm、/api/groups、/api/reports）与只读 /api/me。"""
        if method == "GET" and path == "/api/me":
            return True
        if method not in ("GET", "POST"):
            return False
        for root in ("/api/pm/", "/api/groups/", "/api/reports/"):
            if path.startswith(root):
                return True
        return path in ("/api/groups", "/api/reports")

    def _deny_token_path(self, me):
        with LOCK:
            c = conn()
            try:
                audit(c, me["id"], "token.access", "auth", "", 0, "forbidden")
                c.commit()
            finally:
                c.close()
        return self._send_json(403, {"error": "个人令牌通道不开放该接口", "code": "forbidden"})

    def _token_body_error(self, path, body):
        """方式 A：个人令牌调用通信类 POST 接口时按接口白名单校验请求体；自报身份字段 400 self_reported_field。"""
        allowed = None
        for rx, keys in R313_TOKEN_POST_BODY:
            if rx.match(path):
                allowed = keys
                break
        if allowed is None:
            return None
        extra = set((body or {}).keys()) - allowed
        if not extra:
            return None
        reported = sorted(extra & R313_SELF_REPORT_FIELDS)
        if reported:
            return {"error": "个人令牌通道不接受自报身份字段：%s" % "、".join(reported), "code": "self_reported_field"}
        return {"error": "包含不允许的参数", "code": "invalid_params"}

    def _deny_anon(self, path):
        """未登录访问受保护接口：返回 401，并留一条不含任何请求内容的审计记录。"""
        with LOCK:
            c = conn()
            try:
                audit(c, "anonymous", "auth.required", "auth", "", 0, "未登录访问被拒")
                c.commit()
            finally:
                c.close()
        return self._send_json(401, {"error": "未登录"})

    def _serve_file(self, rel):
        rel = rel.lstrip("/")
        if rel == "":
            rel = "index.html"
        fp = os.path.normpath(os.path.join(BASE, rel.replace("/", os.sep)))
        if not fp.startswith(BASE + os.sep) or not os.path.isfile(fp):
            self.send_error(404)
            return
        mime = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if fp.endswith(".html"):
            mime = "text/html; charset=utf-8"
        elif fp.endswith(".css"):
            mime = "text/css; charset=utf-8"
        elif fp.endswith(".js"):
            mime = "application/javascript; charset=utf-8"
        elif fp.endswith(".svg"):
            mime = "image/svg+xml"
        elif fp.endswith(".webp"):
            mime = "image/webp"
        with open(fp, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    # ---------------- HTTP verbs ----------------
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._serve_file("index.html")
        if path in ("/styles.css", "/app.js", "/favicon.ico", "/favicon.svg", "/hr_dict_model.js") or path.startswith("/assets/"):
            return self._serve_file(path)
        if path.startswith("/api/"):
            return self._api_get(path)
        self.send_error(404)

    def do_POST(self):
        if urlparse(self.path).path == "/mcp":
            return self._handle_mcp_http()
        return self._api_post(urlparse(self.path).path)

    def do_PUT(self):
        path = urlparse(self.path).path
        if path in ("/api/weekly/draft", "/api/okr/draft", "/api/okr/progress", "/api/perf/draft"):
            return v11.handle_put(self, MOD, path)
        return self._api_put(path)

    def do_PATCH(self):
        return self._api_patch(urlparse(self.path).path)

    def do_DELETE(self):
        return self._api_delete(urlparse(self.path).path)

    # ---------------- R-336 Cindy 直连接口（仅负责人） ----------------
    @staticmethod
    def _cindy_audit_val(v):
        if not isinstance(v, str):
            return ""
        return re.sub(r"[;\r\n\t]+", " ", v).strip()[:120]

    def _cindy_audit(self, c, me, uid, success, detail):
        try:
            audit(c, me["id"] if me is not None else "anonymous", "cindy.roster.rename", "roster",
                  str(uid or "")[:64], 1 if success else 0, (detail or "")[:1000])
            c.commit()
        except Exception:
            pass

    def _cindy_map_live_rows(self, c, rows):
        try:
            mrows = c.execute("SELECT uid, bot_id FROM cindy_roster_map").fetchall()
        except Exception:
            mrows = []
        uid_by_bot = {r["bot_id"]: r["uid"] for r in mrows}
        mapped = {}
        for row in rows:
            bid = row.get("bot_id") or ""
            uid = uid_by_bot.get(bid)
            if not uid:
                uid = _match_bot_member(row.get("display_name", ""), _LOADED_CONFIG["members"])
                if uid:
                    try:
                        c.execute(
                            "INSERT INTO cindy_roster_map(uid,bot_id,display_name,updated_at) VALUES(?,?,?,?) "
                            "ON CONFLICT(uid) DO UPDATE SET bot_id=excluded.bot_id, display_name=excluded.display_name, updated_at=excluded.updated_at",
                            (uid, bid, row.get("display_name", ""), iso()))
                    except Exception:
                        pass
            if uid and uid not in mapped:
                mapped[uid] = row
        return mapped

    def _cindy_status(self, c, me):
        if not me["is_boss"]:
            return self._send_json(403, {"error": "无权限：仅%s可查看 Cindy 状态" % boss_label(), "code": "forbidden"})
        if cindy_direct is None:
            enabled, probe, db_path = False, {"ok": False, "code": "cindy_schema_mismatch", "reason": "module_missing"}, ""
        else:
            enabled, _src = cindy_direct.write_enabled()
            probe = cindy_direct.schema_probe()
            db_path, _s = cindy_direct.resolve_db_path()
        cindy_avail = bool(cindy_direct is not None and db_path and os.path.isfile(db_path))
        schema_ok = bool(probe.get("ok"))
        if not cindy_avail:
            write_state, write_eff = "cindy_unavailable", False
        elif not schema_ok:
            write_state, write_eff = "schema_mismatch", False
        elif not enabled:
            write_state, write_eff = "disabled", False
        else:
            write_state, write_eff = "enabled", True
        try:
            live_ok, _lw, _by = collect_live_work()
        except Exception:
            live_ok = False
        mod = _cindy_read_module()
        wi = {"synced_at": "", "stale": True, "warning": "只读工作内容同步模块未接入"}
        if mod is not None and hasattr(mod, "status_info"):
            try:
                _cpath, _csrc = _resolve_cindy_db()
                wi = mod.status_info(c, cindy_path=(_cpath or db_path or None)) or wi
            except Exception:
                wi = {"synced_at": "", "stale": True, "warning": "只读工作内容同步暂不可用"}
        warnings = []
        if not cindy_avail:
            warnings.append("Cindy 活动库暂不可用")
        elif not schema_ok:
            warnings.append("Cindy 数据结构/版本与预期不一致，已暂停写入（fail-closed）")
        if wi.get("warning"):
            warnings.append(wi["warning"])
        return self._send_json(200, {
            "ok": True, "write_enabled": write_eff, "write_state": write_state,
            "schema_ok": schema_ok, "schema_reason": "" if schema_ok else str(probe.get("reason") or ""),
            "cindy_available": cindy_avail,
            "roster_source": (_CINDY_LAST_ROSTER.get("source", "") if _CINDY_LAST_ROSTER else ("cindy" if cindy_avail else "")),
            "roster_synced_at": (_CINDY_LAST_ROSTER.get("synced_at", "") if _CINDY_LAST_ROSTER else ""),
            "workitems_synced_at": wi.get("synced_at", ""),
            "workitems_stale": bool(wi.get("stale", True)),
            "live_available": bool(live_ok),
            "warning": "；".join(warnings),
        })

    def _cindy_roster(self, c, me):
        global _CINDY_LAST_ROSTER
        if not me["is_boss"]:
            return self._send_json(403, {"error": "无权限：仅%s可查看 Cindy 名册" % boss_label(), "code": "forbidden"})
        res = cindy_direct.read_roster_rows() if cindy_direct is not None else {"ok": False, "items": []}
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if res.get("ok"):
            rows = res.get("items", [])
            mapped = self._cindy_map_live_rows(c, rows)
            c.commit()
            try:
                live_ok, live_warn, live_by_uid = collect_live_work()
            except Exception:
                live_ok, live_warn, live_by_uid = False, "真实状态暂不可用", {}
            st_rows = {r["user_id"]: r for r in c.execute("SELECT * FROM status").fetchall()}
            usr_rows = {r["id"]: r for r in c.execute("SELECT * FROM users WHERE is_boss=0").fetchall()}
            items = []
            for m in _LOADED_CONFIG["members"]:
                if m.get("is_boss"):
                    continue
                uid = m["id"]
                row = mapped.get(uid)
                u = usr_rows.get(uid)
                # R-354 390fix2：停用成员（users.status=left 或 config active=false）不再出现在伙伴名册（在岗）列表
                if (m.get("active") is False) or (u is not None and (_uget(u, "status", "active") or "active") == "left"):
                    continue
                base = {"uid": uid, "active": True, "bot_id": row["bot_id"] if row else "",
                        "name": (u["name"] if u else m["name"]),
                        "alias": (u["alias"] if u else m.get("alias", "")),
                        "role": (u["role"] if u else m["role"]),
                        "dept": (u["dept"] if u else m.get("dept", "")),
                        "color": (u["color"] if u else m.get("color", "")),
                        "display_name": row["display_name"] if row else "",
                        "description": row["description"] if row else "",
                        "avatar": row["avatar"] if row else "",
                        "avatar_color": row["avatar_color"] if row else "",
                        "status": row["status"] if row else "",
                        "current_version": row["current_version"] if row else 0}
                if row:
                    parts = parse_display_name_parts(row["display_name"])
                    if parts:
                        base["name"], base["role"], base["alias"] = parts[0], parts[1], parts[2]
                li = live_status_item(live_ok, live_by_uid, uid, st_rows.get(uid))
                st = li["status"]
                base["live"] = {"label": st.get("label", ""), "cls": st.get("cls", ""), "source": st.get("src", ""),
                                "src": st.get("src", ""), "at": st.get("at", ""), "live": bool(li["live"]),
                                "current_work": li.get("current_work"), "last_work": li.get("last_work")}
                items.append(base)
            payload = {"ok": True, "source": "cindy", "stale": False, "live_available": bool(live_ok),
                       "warning": (live_warn or ""), "synced_at": now_iso, "items": items}
            _CINDY_LAST_ROSTER = copy.deepcopy(payload)
            return self._send_json(200, payload)
        if _CINDY_LAST_ROSTER:
            out = copy.deepcopy(_CINDY_LAST_ROSTER)
            out["source"] = "cache"
            out["stale"] = True
            out["live_available"] = False
            out["warning"] = "Cindy 数据暂不可用，已显示上次名册"
            return self._send_json(200, out)
        return self._send_json(200, {"ok": False, "source": "unavailable", "stale": True, "live_available": False,
                                     "warning": "Cindy 数据暂不可用，请稍后重试或联系技术负责人", "synced_at": "", "items": []})

    def _cindy_workitems(self, c, me):
        if not me["is_boss"]:
            return self._send_json(403, {"error": "无权限：仅%s可查看只读工作内容" % boss_label(), "code": "forbidden"})
        q = parse_qs(urlparse(self.path).query)
        def _q1(k, default=""):
            v = q.get(k)
            return v[0] if v else default
        try:
            limit = int(_q1("limit", "50"))
        except Exception:
            limit = 50
        limit = max(1, min(200, limit))
        cursor = _q1("cursor", "").strip() or None
        uid = _q1("uid", "").strip() or None
        zero = {"ok": False, "stale": True, "warning": "只读工作内容暂不可用，请稍后重试或联系技术负责人", "synced_at": "",
                "watermark": {"message_created_at": 0, "message_id": "", "usage_day": ""},
                "summary": {"sessions": 0, "messages": 0, "by_role": {"user": 0, "assistant": 0},
                            "usage_today": {"day": "", "tokens": 0, "cost_usd": 0.0}, "partners": []},
                "items": [], "next_cursor": None, "has_more": False, "total": 0}
        mod = _cindy_read_module()
        if mod is None or not hasattr(mod, "workitems_payload"):
            zero["warning"] = "只读工作内容同步模块未接入"
            return self._send_json(200, zero)
        try:
            payload = mod.workitems_payload(c, limit=limit, cursor=cursor, uid=uid)
            if isinstance(payload, dict):
                return self._send_json(200, payload)
        except Exception:
            try:
                payload = mod.workitems_payload(c, limit, cursor, uid)
                if isinstance(payload, dict):
                    return self._send_json(200, payload)
            except Exception:
                pass
        return self._send_json(200, zero)

    def _cindy_rename(self, me, uid, body):
        uid = uid if isinstance(uid, str) else ""
        def _audit(success, detail):
            try:
                with LOCK:
                    c = conn()
                    try:
                        self._cindy_audit(c, me, uid, success, detail)
                    finally:
                        c.close()
            except Exception:
                pass
        if not me["is_boss"]:
            _audit(False, "result=denied;reason=forbidden;field=display_name")
            return self._send_json(403, {"error": "无权限：仅%s可修改伙伴显示名" % boss_label(), "code": "forbidden"})
        new_safe = self._cindy_audit_val(body.get("displayName") if isinstance(body, dict) else "")
        if not isinstance(body, dict):
            _audit(False, "result=rejected;reason=invalid_body;field=display_name")
            return self._send_json(400, {"error": "请求体必须是 JSON 对象", "code": "invalid_body"})
        allowed = {"displayName", "expectedVersion", "confirm"}
        extra = sorted(set(body.keys()) - allowed)
        if extra:
            fields = [{"field": str(k), "message": "不支持修改该字段（仅允许 displayName/expectedVersion/confirm）"} for k in extra]
            _audit(False, "result=rejected;reason=unknown_field;field=display_name;new=%s" % new_safe)
            return self._send_json(400, {"error": "包含不允许修改的字段：%s" % "、".join(str(k) for k in extra[:5]),
                                         "code": "unknown_field", "fields": fields})
        if body.get("confirm") is not True:
            _audit(False, "result=rejected;reason=confirm_required;field=display_name;new=%s" % new_safe)
            return self._send_json(400, {"error": "请先确认修改（confirm 必须为 true）", "code": "confirm_required",
                                         "hint": "请阅读确认弹窗后再次确认保存"})
        if cindy_direct is None:
            _audit(False, "result=failed;reason=module_missing;field=display_name;new=%s" % new_safe)
            return self._send_json(503, {"error": "Cindy 直连模块不可用，请联系技术负责人", "code": "cindy_unavailable"})
        enabled, _sw_src = cindy_direct.write_enabled()
        if not enabled:
            _audit(False, "result=denied;reason=cindy_write_disabled;field=display_name;new=%s" % new_safe)
            return self._send_json(403, {"error": "名册写入功能未开放（cindy_write_enabled 默认关）；请联系技术负责人开启",
                                         "code": "cindy_write_disabled",
                                         "hint": "当前仅只读可用；开启需通过 G/stale UI 硬门禁并由技术负责人确认"})
        exp = body.get("expectedVersion")
        if isinstance(exp, bool) or not isinstance(exp, int) or exp <= 0:
            _audit(False, "result=rejected;reason=invalid_version;field=display_name;new=%s" % new_safe)
            return self._send_json(400, {"error": "expectedVersion 必须为正整数", "code": "invalid_version",
                                         "hint": "请刷新名册后重试"})
        clean, verr = cindy_direct.validate_display_name(body.get("displayName"))
        if verr:
            _audit(False, "result=rejected;reason=%s;field=display_name;new=%s" % (verr["code"], new_safe))
            return self._send_json(400, {"error": verr["message"], "code": verr["code"]})
        # 解析 uid → bot_id（持久映射优先；首次按当前 display_name 匹配建立）
        bot_id = ""
        with LOCK:
            c0 = conn()
            try:
                r = c0.execute("SELECT bot_id FROM cindy_roster_map WHERE uid=?", (uid,)).fetchone()
                if r:
                    bot_id = r["bot_id"]
            except Exception:
                bot_id = ""
            finally:
                c0.close()
        old_name = ""
        if not bot_id:
            live = cindy_direct.read_roster_rows()
            if live.get("ok"):
                for r in live.get("items", []):
                    if _match_bot_member(r.get("display_name", ""), _LOADED_CONFIG["members"]) == uid:
                        bot_id = r.get("bot_id", "")
                        old_name = r.get("display_name", "")
                        break
            if bot_id:
                try:
                    with LOCK:
                        c0 = conn()
                        try:
                            c0.execute(
                                "INSERT INTO cindy_roster_map(uid,bot_id,display_name,updated_at) VALUES(?,?,?,?) "
                                "ON CONFLICT(uid) DO UPDATE SET bot_id=excluded.bot_id, display_name=excluded.display_name, updated_at=excluded.updated_at",
                                (uid, bot_id, old_name, iso()))
                            c0.commit()
                        finally:
                            c0.close()
                except Exception:
                    pass
        if not bot_id:
            _audit(False, "result=rejected;reason=roster_not_found;field=display_name;new=%s" % new_safe)
            return self._send_json(404, {"error": "伙伴不存在或未同步到 Cindy 名册", "code": "roster_not_found"})
        if not old_name:
            try:
                live2 = cindy_direct.read_roster_rows()
                if live2.get("ok"):
                    for r in live2.get("items", []):
                        if r.get("bot_id") == bot_id:
                            old_name = r.get("display_name", "")
                            break
            except Exception:
                pass
        old_safe = self._cindy_audit_val(old_name)
        res = cindy_direct.rename_display_name(bot_id, clean, exp)
        if not res.get("ok"):
            code = res.get("code", "cindy_write_failed")
            http_code = int(res.get("http", 500))
            if code == "roster_version_conflict":
                word = "conflict"
            elif code == "cindy_busy":
                word = "busy"
            elif code == "cindy_schema_mismatch":
                word = "schema_mismatch"
            elif code == "cindy_unavailable":
                word = "unavailable"
            elif http_code == 400:
                word = "rejected"
            else:
                word = "failed"
            detail = "result=%s;reason=%s;field=display_name;old=%s;new=%s" % (word, code, old_safe, new_safe)
            if res.get("backup_id"):
                detail += ";backup=%s" % res["backup_id"]
            _audit(False, detail)
            out = {"error": res.get("error") or "保存失败", "code": code}
            if res.get("hint"):
                out["hint"] = res["hint"]
            if "current_version" in res:
                out["currentVersion"] = res["current_version"]
            if "current_display_name" in res:
                out["currentDisplayName"] = res["current_display_name"]
            return self._send_json(http_code, out)
        try:
            with LOCK:
                c1 = conn()
                try:
                    apply_roster_member_from_cindy(c1, uid, bot_id, res["display_name"])
                    self._cindy_audit(
                        c1, me, uid, True,
                        "result=ok;field=display_name;old=%s;new=%s;version=%s->%s;backup=%s"
                        % (old_safe, self._cindy_audit_val(res["display_name"]), exp, res["version"], res.get("backup_id", "")))
                finally:
                    c1.close()
        except Exception:
            _audit(True, "result=ok;field=display_name;old=%s;new=%s;version=%s->%s;backup=%s"
                   % (old_safe, self._cindy_audit_val(res["display_name"]), exp, res["version"], res.get("backup_id", "")))
        return self._send_json(200, {"ok": True, "uid": uid, "displayName": res["display_name"],
                                     "version": res["version"], "notice": cindy_direct.WRITE_NOTICE})

    # ---------------- GET ----------------
    def _api_get(self, path):
        if path == "/api/health":
            try:
                with LOCK:
                    _req_meta = _requirements_health_locked()
            except Exception:
                _req_meta = {"ok": False, "updated_at": ""}
            return self._send_json(200, {
                "ok": True,
                "service": "opc-office-local",
                "version": APP_VERSION,
                "host": HOST,
                "port": PORT,
                "data_file": DB_PATH,
                "pid": os.getpid(),
                "staff_mode": STAFF_MODE,
                "config": {"ok": CONFIG_OK, "warning": CONFIG_WARNING},
                "roster_sync": copy.deepcopy(ROSTER_SYNC),
                "requirements": _req_meta,
            })
        if path == "/api/config":
            return self._send_json(200, _config_payload())
        if path == "/api/people":
            return v11.people_get(self, MOD)
        tok, me = self._auth()
        if not me:
            return self._deny_anon(path)
        if getattr(self, "_auth_via", "") == "token" and not self._token_channel_allowed("GET", path):
            return self._deny_token_path(me)
        if path == "/api/system/status":
            with LOCK:
                c = conn()
                try:
                    return self._system_status(c, me)
                finally:
                    c.close()
        if path.startswith("/api/hr/"):
            with LOCK:
                c = conn()
                try:
                    if hr_m23 is not None and path == "/api/hr/requests":
                        return self._send_json(*hr_m23.list_requests(c, me, parse_qs(urlparse(self.path).query)))
                    m_hr_req = re.match(r"^/api/hr/requests/([^/]+)$", path)
                    if hr_m23 is not None and m_hr_req:
                        return self._send_json(*hr_m23.get_request(c, me, m_hr_req.group(1)))
                    if not me["is_boss"]:
                        audit(c, me["id"], "hr.members.read", "hr", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限：仅%s可查看人事名册" % boss_label(), "code": "forbidden"})
                    if path == "/api/hr/members":
                        return self._hr_members_get(c, me)
                    return self._send_json(404, {"error": "接口不存在"})
                finally:
                    c.close()
        if path == "/api/requirements":
            if not me["is_boss"]:
                return self._send_json(403, {"error": "只有%s可以查看需求数据" % boss_label()})
            with LOCK:
                c = conn()
                try:
                    payload = _requirements_with_overrides_locked(c, _requirements_payload_locked())
                finally:
                    c.close()
            return self._send_json(200, payload)
        with LOCK:
            c = conn()
            try:
                if v11.handle_get(self, MOD, path, c, me):
                    return
                if path == "/api/member-dicts":
                    return self._member_dicts_get(c, me)
                if path == "/api/cindy/status":
                    return self._cindy_status(c, me)
                if path == "/api/cindy/roster":
                    return self._cindy_roster(c, me)
                if path == "/api/cindy/workitems":
                    return self._cindy_workitems(c, me)
                if path == "/api/me":
                    st = c.execute("SELECT * FROM status WHERE user_id=?", (me["id"],)).fetchone()
                    return self._send_json(200, {
                        "user": user_public(me), "status": status_info(st),
                        "nav": nav_counts(c, me), "is_governor": is_governor(me),
                        "is_hrbp": me["id"] == hrbp_user_id(),
                    })
                if path == "/api/office":
                    if me["is_boss"]:
                        return self._office_boss(c)
                    return self._office_emp(c, me)
                m = re.match(r"^/api/office/desk/([^/]+)$", path)
                if m:
                    return self._office_desk_detail(c, me, m.group(1))
                if path == "/api/daily":
                    if me["is_boss"]:
                        return self._send_json(200, {"daily": None})
                    d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today_day())).fetchone()
                    return self._send_json(200, {"daily": dict(d) if d else None})
                if path == "/api/ideas":
                    if me["is_boss"]:
                        rows = c.execute(
                            "SELECT i.*, u.name, u.alias, u.role, u.color FROM ideas i JOIN users u ON u.id=i.author_id "
                            "WHERE i.state='submitted' AND i.visibility='wang' ORDER BY i.created_at DESC"
                        ).fetchall()
                        return self._send_json(200, {"ideas": [dict(r) for r in rows]})
                    rows = c.execute("SELECT * FROM ideas WHERE author_id=? ORDER BY updated_at DESC", (me["id"],)).fetchall()
                    return self._send_json(200, {"ideas": [dict(r) for r in rows]})
                if path.startswith("/api/ideas/"):
                    return self._get_idea(c, me, path.split("/")[-1])
                if path == "/api/mcp/bindings":
                    rows = c.execute("SELECT * FROM mcp_tokens WHERE user_id=? AND revoked_at='' ORDER BY created_at DESC", (me["id"],)).fetchall()
                    return self._send_json(200, {
                        "bindings": [mcp_token_public(r) for r in rows],
                        "desk_id": desk_id_for(me["id"]),
                        "avatar_url": avatar_url_for(me["id"]),
                        "user": user_public(me),
                    })
                if path == "/api/audit":
                    if not me["is_boss"]:
                        audit(c, me["id"], "audit.read", "audit", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限"})
                    rows = c.execute(
                        "SELECT ts,actor,action,target_type,target_id,success,detail FROM audit_log ORDER BY id DESC LIMIT 100"
                    ).fetchall()
                    return self._send_json(200, {"logs": [dict(r) for r in rows]})

                # ---- 私聊 ----
                if path == "/api/pm/threads":
                    if not me["is_boss"]:
                        audit(c, me["id"], "pm.list", "pm", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限"})
                    return self._pm_threads(c)
                m = re.match(r"^/api/pm/([^/]+)$", path)
                if m:
                    return self._pm_get(c, me, m.group(1))

                # ---- 群组 ----
                if path == "/api/groups":
                    return self._groups_list(c, me)
                m = re.match(r"^/api/groups/([^/]+)$", path)
                if m:
                    return self._group_get(c, me, m.group(1))

                # ---- 汇报卡 ----
                if path == "/api/reports":
                    if not me["is_boss"]:
                        audit(c, me["id"], "report.list", "report", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限"})
                    um = users_map(c)
                    rows = c.execute(
                        REPORT_SQL + "ORDER BY (r.read_at!='') ASC, r.created_at DESC"
                    ).fetchall()
                    reports = []
                    for r in rows:
                        item = report_public(r, um)
                        item["group_purpose"] = r["g_purpose"] or ""
                        reports.append(item)
                    return self._send_json(200, {"reports": reports, "unread": unread_reports_count(c)})

                # ---- 群治理（仅治理员）----
                mgv = re.match(r"^/api/governance/groups/([^/]+)/messages$", path)
                if mgv:
                    if not is_governor(me):
                        audit(c, me["id"], "governance.read", "governance", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限：仅群聊治理负责人可查看"})
                    return self._gov_group_messages(c, me, mgv.group(1))
                if path == "/api/governance/groups" or path == "/api/governance/audit":
                    if not is_governor(me):
                        audit(c, me["id"], "governance.read", "governance", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限：仅群聊治理负责人可查看"})
                    if path == "/api/governance/groups":
                        return self._gov_groups(c)
                    rows = c.execute(
                        "SELECT ts,actor,action,target_type,target_id,success,detail FROM audit_log "
                        "WHERE action LIKE 'group.%' OR action LIKE 'governance.%' OR action LIKE 'report.%' "
                        "ORDER BY id DESC LIMIT 100"
                    ).fetchall()
                    return self._send_json(200, {"logs": [dict(r) for r in rows]})
                return self._send_json(404, {"error": "接口不存在"})
            finally:
                c.close()

    def _office_boss(self, c):
        live_ok, live_warn, live_by_uid = collect_live_work()
        desks = []
        seen_ids = set()
        for dname, ids in DEPTS:
            items = []
            for uid in ids:
                u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                if not u or (_uget(u, "status", "active") or "active") == "left":
                    continue  # R-329：已离职不再出现在 2D 地图/在岗桌位
                seen_ids.add(uid)
                st = c.execute("SELECT * FROM status WHERE user_id=?", (uid,)).fetchone()
                item = {"user": user_public(u)}
                item.update(live_status_item(live_ok, live_by_uid, uid, st))
                items.append(item)
            desks.append({"dept": dname, "items": items})
        # R-307/M2-M3：动态成员（新入职/临时员工，不在静态 DEPTS 名册内）按 dept 归组、按工位顺序追加
        desk_by_dept = {d["dept"]: d for d in desks}
        extra_rows = c.execute(
            "SELECT u.*, s.seq AS _slot_seq FROM users u LEFT JOIN slots s ON s.user_id=u.id AND s.kind='active' "
            "WHERE u.is_boss=0 AND COALESCE(u.status,'active')!='left' ORDER BY COALESCE(s.seq,99), u.rowid"
        ).fetchall()
        for u in extra_rows:
            if u["id"] in seen_ids:
                continue
            d = desk_by_dept.get(u["dept"] or "")
            if not d:
                continue
            seen_ids.add(u["id"])
            st = c.execute("SELECT * FROM status WHERE user_id=?", (u["id"],)).fetchone()
            item = {"user": user_public(u)}
            item.update(live_status_item(live_ok, live_by_uid, u["id"], st))
            d["items"].append(item)
        all_st = [it["status"]["cls"] for d in desks for it in d["items"]]
        # 首屏统计四格：在员工位(total) / 工作中(working) / 空闲(idle) / 未确认(unknown)；人工 manual_status 不计入；旧键 rest 兼容保留 = idle
        idle_n = all_st.count("idle")
        stats = {"total": len(all_st), "working": all_st.count("working"),
                 "idle": idle_n, "unknown": all_st.count("unknown"), "rest": idle_n}
        ideas = c.execute(
            "SELECT i.id,i.author_id,i.text,i.created_at,i.updated_at, u.name, u.alias, u.role, u.color "
            "FROM ideas i JOIN users u ON u.id=i.author_id "
            "WHERE i.state='submitted' AND i.visibility='wang' ORDER BY i.created_at DESC"
        ).fetchall()
        um = users_map(c)
        # 未读私聊（按员工）
        unread_pm = []
        lanes = c.execute(
            "SELECT emp_id, COUNT(*) AS n, MAX(id) AS max_id FROM dm_messages "
            "WHERE sender_id!='boss' AND read_by_boss=0 GROUP BY emp_id"
        ).fetchall()
        for lane in lanes:
            u = um.get(lane["emp_id"])
            last = c.execute("SELECT * FROM dm_messages WHERE emp_id=? ORDER BY id DESC LIMIT 1", (lane["emp_id"],)).fetchone()
            if u and last:
                unread_pm.append({"emp": user_public(u), "unread": lane["n"], "last_text": last["content"],
                                  "last_at": last["created_at"], "last_from_boss": last["sender_id"] == "boss"})
        unread_pm.sort(key=lambda x: x["last_at"], reverse=True)
        # 未读群汇报
        rep_rows = c.execute(REPORT_SQL + "WHERE r.read_at='' ORDER BY r.created_at DESC LIMIT 5").fetchall()
        unread_reports = []
        for r in rep_rows:
            item = report_public(r, um)
            item["group_purpose"] = r["g_purpose"] or ""
            unread_reports.append(item)
        joined = c.execute(
            "SELECT g.* FROM groups g JOIN group_members gm ON gm.group_id=g.id "
            "WHERE gm.user_id='boss' AND gm.state='active' AND g.status!='archived'"
        ).fetchall()
        nav = nav_counts(c, c.execute("SELECT * FROM users WHERE id='boss'").fetchone())
        groups_total = c.execute("SELECT COUNT(*) FROM groups WHERE status!='archived'").fetchone()[0]
        return self._send_json(200, {
            "is_boss": True, "desks": desks, "stats": stats,
            "ideas_wall": [dict(r) for r in ideas], "agenda": {"pending": [], "risks": [], "deliver": []},
            "unread_pm": unread_pm, "unread_pm_total": nav["pm_unread"],
            "unread_reports": unread_reports, "unread_reports_total": nav["reports_unread"],
            "groups_joined": len(joined), "group_invites": nav["invites"], "groups_unread": nav["groups_unread"],
            "groups_total": groups_total,
            "live_available": live_ok, "live_warning": live_warn,
            **office_extras(c),
        })

    def _office_emp(self, c, me):
        st = c.execute("SELECT * FROM status WHERE user_id=?", (me["id"],)).fetchone()
        live_ok, live_warn, live_by_uid = collect_live_work()
        own = live_status_item(live_ok, live_by_uid, me["id"], st)
        d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today_day())).fetchone()
        ideas = c.execute("SELECT * FROM ideas WHERE author_id=? ORDER BY updated_at DESC", (me["id"],)).fetchall()
        people = c.execute("SELECT * FROM users WHERE is_boss=0 AND COALESCE(status,'active')!='left' ORDER BY rowid").fetchall()
        mcp_bindings = c.execute("SELECT * FROM mcp_tokens WHERE user_id=? AND revoked_at='' ORDER BY created_at DESC", (me["id"],)).fetchall()
        return self._send_json(200, {
            "is_boss": False, "me": user_public(me),
            "status": own["status"], "live": own["live"], "live_available": live_ok, "live_warning": live_warn,
            "manual_status": own["manual_status"], "current_work": own["current_work"], "last_work": own["last_work"],
            "daily": dict(d) if d else None, "ideas": [dict(r) for r in ideas],
            "people": [user_public(r) for r in people],
            "mcp_bindings": [mcp_token_public(r) for r in mcp_bindings],
            **office_extras(c),
        })

    def _office_desk_detail(self, c, me, uid):
        """负责人点开工位：身份、状态来源与时间、当天获准展示的动态。
        只返回：已本人确认提交的日报、对负责人可见的想法、已发出的汇报卡（近 24 小时）。
        日报草稿、私聊原文、仅自己可见的想法一律不返回。"""
        u = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (uid,)).fetchone() if isinstance(uid, str) else None
        if not me["is_boss"]:
            audit(c, me["id"], "desk.view", "desk", u["id"] if u else "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权限：仅%s可查看工位详情" % boss_label()})
        if not u:
            audit(c, me["id"], "desk.view", "desk", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "工位不存在"})
        st = c.execute("SELECT * FROM status WHERE user_id=?", (uid,)).fetchone()
        live_ok, live_warn, live_by_uid = collect_live_work()
        own = live_status_item(live_ok, live_by_uid, uid, st)
        cutoff = iso(now_utc() - timedelta(hours=24))
        daily_pub = {"state": "none"}
        d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=? AND state='submitted'", (uid, today_day())).fetchone()
        if d:
            daily_pub = {"state": "submitted", "day": d["day"], "done": d["done"], "block": d["block"],
                         "next": d["next"], "updated_at": d["updated_at"]}
        ideas = c.execute(
            "SELECT id,text,updated_at FROM ideas WHERE author_id=? AND state='submitted' AND visibility='wang' AND updated_at>=? "
            "ORDER BY updated_at DESC",
            (uid, cutoff),
        ).fetchall()
        um = users_map(c)
        reports = []
        for r in c.execute(REPORT_SQL + "WHERE r.sender_id=? AND r.created_at>=? ORDER BY r.created_at DESC", (uid, cutoff)).fetchall():
            item = report_public(r, um)
            reports.append({"id": item["id"], "group_id": item["group_id"], "group_name": item["group_name"],
                            "group_status": item["group_status"], "conclusion": item["conclusion"],
                            "decision": item["decision"], "next_step": item["next_step"],
                            "created_at": item["created_at"], "kind": item["kind"]})
        audit(c, me["id"], "desk.view", "desk", uid, 1)
        c.commit()
        return self._send_json(200, {
            "user": user_public(u), "status": own["status"],
            "live": own["live"], "live_available": live_ok, "live_warning": live_warn,
            "manual_status": own["manual_status"], "current_work": own["current_work"], "last_work": own["last_work"],
            "desk": {"id": "OPC-" + uid.upper(), "dept": u["dept"]},
            "dynamics": {
                "daily": daily_pub,
                "ideas": [{"id": i["id"], "text": i["text"], "updated_at": i["updated_at"]} for i in ideas],
                "reports": reports,
            },
            "note": "只展示已本人确认提交的日报、对%s可见的想法和已发出的汇报卡；日报草稿、私聊原文与未公开内容不会展示。" % boss_label(),
        })

    # ---- 私聊 helpers ----
    def _pm_emp_row(self, c, emp_id):
        if not isinstance(emp_id, str):
            return None
        row = c.execute("SELECT * FROM users WHERE id=? AND is_boss=0", (emp_id,)).fetchone()
        return row

    def _pm_threads(self, c):
        um = users_map(c)
        emps = c.execute("SELECT * FROM users WHERE is_boss=0 ORDER BY rowid").fetchall()
        items = []
        for u in emps:
            last = c.execute("SELECT * FROM dm_messages WHERE emp_id=? ORDER BY id DESC LIMIT 1", (u["id"],)).fetchone()
            unread = c.execute(
                "SELECT COUNT(*) FROM dm_messages WHERE emp_id=? AND sender_id!='boss' AND read_by_boss=0", (u["id"],)
            ).fetchone()[0]
            items.append({
                "emp": user_public(u), "unread": unread,
                "last_text": last["content"] if last else "",
                "last_at": last["created_at"] if last else "",
                "last_from_boss": bool(last and last["sender_id"] == "boss"),
                "has_messages": bool(last),
                "left": (_uget(u, "status", "active") or "active") == "left",
                "left_at": _uget(u, "left_at", ""),
            })
        # 未读优先，其次最近有消息，再次按花名册顺序
        order = {u["id"]: i for i, u in enumerate(emps)}
        items.sort(key=lambda x: (0 if x["unread"] > 0 else 1, 0 if x["has_messages"] else 1,
                                  _neg_ts(x["last_at"]), order[x["emp"]["id"]]))
        return self._send_json(200, {"threads": items, "unread": boss_unread_pm(c)})

    def _pm_get(self, c, me, emp_id):
        emp = self._pm_emp_row(c, emp_id)
        if not emp:
            audit(c, me["id"], "pm.read", "pm", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "会话不存在", "code": "not_found"})
        if not (me["is_boss"] or me["id"] == emp_id):
            audit(c, me["id"], "pm.read", "pm", emp_id, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权访问该会话", "code": "forbidden"})
        rows = c.execute("SELECT * FROM dm_messages WHERE emp_id=? ORDER BY id ASC", (emp_id,)).fetchall()
        msgs = [{
            "id": r["id"], "sender_id": r["sender_id"], "from_boss": r["sender_id"] == "boss",
            "content": r["content"], "created_at": r["created_at"],
            "read_by_boss": bool(r["read_by_boss"]), "read_by_emp": bool(r["read_by_emp"]),
        } for r in rows]
        return self._send_json(200, {"emp": user_public(emp), "messages": msgs, "me_is_boss": bool(me["is_boss"]),
                                     "emp_left": (_uget(emp, "status", "active") or "active") == "left",
                                     "emp_status": _uget(emp, "status", "active") or "active",
                                     "readonly": (_uget(emp, "status", "active") or "active") == "left"})

    def _get_idea(self, c, me, iid):
        row = c.execute("SELECT * FROM ideas WHERE id=?", (iid,)).fetchone()
        if not row:
            return self._send_json(404, {"error": "记录不存在"})
        if me["is_boss"]:
            allowed = row["state"] == "submitted" and row["visibility"] == "wang"
        else:
            allowed = row["author_id"] == me["id"]
        if not allowed:
            audit(c, me["id"], "idea.read", "idea", safe_id(IDEA_RE, iid), 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权访问该记录"})
        return self._send_json(200, {"idea": dict(row)})

    # ---- 群组 helpers ----
    def _groups_list(self, c, me):
        if me["is_boss"]:
            # 工作群口径：平台内项目群对群成员、负责人和治理员可见。
            # 负责人视角可查看全部平台群聊（未加入的群只读）；接受群主邀请后成为成员，可发言。
            rows = c.execute(
                "SELECT * FROM groups WHERE status!='archived' ORDER BY (status='disabled') ASC, rowid DESC"
            ).fetchall()
            groups = []
            for g in rows:
                item = group_summary_row(c, g, "boss")
                bm = group_member(c, g["id"], "boss")
                item["is_member"] = bool(bm and bm["state"] == "active")
                item["is_owner"] = bool(g["owner_id"] == "boss" and item["is_member"])
                item["boss_invite_state"] = bm["state"] if bm else ""
                if not item["is_member"]:
                    item["unread"] = 0
                groups.append(item)
            inv_rows = c.execute(
                "SELECT g.* FROM groups g JOIN group_members gm ON gm.group_id=g.id "
                "WHERE gm.user_id='boss' AND gm.state='invited' AND g.status='active' ORDER BY g.rowid DESC"
            ).fetchall()
            um = users_map(c)
            invites = []
            for g in inv_rows:
                owner = um.get(g["owner_id"])
                names = [r["name"] for r in c.execute(
                    "SELECT u.name FROM group_members gm JOIN users u ON u.id=gm.user_id "
                    "WHERE gm.group_id=? AND gm.state='active' AND gm.user_id!='boss' ORDER BY (gm.role='owner') DESC, gm.rowid",
                    (g["id"],),
                ).fetchall()]
                invites.append({
                    "id": g["id"], "name": g["name"], "purpose": g["purpose"], "created_at": g["created_at"],
                    "owner": user_public(owner) if owner else None,
                    "member_count": len(names), "member_names": names,
                })
            return self._send_json(200, {"is_boss": True, "groups": groups, "invites": invites})
        rows = c.execute(
            "SELECT g.* FROM groups g JOIN group_members gm ON gm.group_id=g.id "
            "WHERE gm.user_id=? AND gm.state='active' AND g.status!='archived' ORDER BY g.rowid DESC",
            (me["id"],),
        ).fetchall()
        groups = []
        for g in rows:
            item = group_summary_row(c, g, me["id"])
            item["is_owner"] = (g["owner_id"] == me["id"])
            groups.append(item)
        # 未读优先、再按最近消息排序
        groups.sort(key=lambda x: (0 if x["unread"] > 0 else 1, _neg_ts(x["last_at"])))
        people = [user_public(r) for r in c.execute("SELECT * FROM users WHERE is_boss=0 AND COALESCE(status,'active')!='left' ORDER BY rowid").fetchall()]
        return self._send_json(200, {"is_boss": False, "groups": groups, "people": people, "me": user_public(me)})

    def _group_get(self, c, me, gid):
        if not safe_id(GROUP_RE, gid):
            audit(c, me["id"], "group.read", "group", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "群聊不存在", "code": "not_found"})
        g = c.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        if not g or g["status"] == "archived":
            audit(c, me["id"], "group.read", "group", gid, 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "群聊不存在或已解散", "code": "not_found"})
        mem = group_member(c, gid, me["id"])
        is_active_member = bool(mem and mem["state"] == "active")
        # 可见范围：群成员、负责人（只读查看全部平台群聊）、治理员（走治理接口并留痕）
        if not is_active_member and not me["is_boss"]:
            audit(c, me["id"], "group.read", "group", gid, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权查看该群聊：仅群成员、%s和%s可见" % (boss_label(), governor_ref()), "code": "forbidden"})
        owner = c.execute("SELECT * FROM users WHERE id=?", (g["owner_id"],)).fetchone()
        um = users_map(c)
        member_rows = c.execute(
            "SELECT gm.*, u.*, gm.role AS m_role, gm.joined_at AS m_joined FROM group_members gm "
            "JOIN users u ON u.id=gm.user_id WHERE gm.group_id=? AND gm.state='active' "
            "ORDER BY (gm.role='owner') DESC, gm.rowid",
            (gid,),
        ).fetchall()
        members = []
        for r in member_rows:
            m = user_public(r)
            m["member_role"] = r["m_role"]
            m["joined_at"] = r["m_joined"]
            members.append(m)
        reported_ids = set()
        for x in c.execute("SELECT msg_id FROM owner_reports WHERE group_id=? AND msg_id!=''", (gid,)).fetchall():
            reported_ids.add(str(x["msg_id"]))
        msgs = []
        for r in c.execute("SELECT * FROM group_messages WHERE group_id=? ORDER BY id ASC", (gid,)).fetchall():
            sender = um.get(r["sender_id"])
            msgs.append({
                "id": r["id"], "sender_id": r["sender_id"], "kind": r["kind"], "content": r["content"],
                "created_at": r["created_at"],
                "sender_name": member_display_name(sender) if sender else "", "sender_alias": sender["alias"] if sender else "",
                "sender_role": sender["role"] if sender else "", "sender_color": sender["color"] if sender else "",
                "reported": str(r["id"]) in reported_ids,
            })
        # 群成员打开群聊才标记本人已读；负责人未加入的只读查看不产生成员已读记录
        if is_active_member:
            mark_group_read(c, gid, me["id"])
        c.commit()
        return self._send_json(200, {
            "group": {"id": g["id"], "name": g["name"], "purpose": g["purpose"], "owner_id": g["owner_id"],
                      "owner_name": member_display_name(owner) if owner else "", "status": g["status"],
                      "created_at": g["created_at"], "disabled_at": g["disabled_at"], "disabled_note": g["disabled_note"]},
            "members": members, "messages": msgs,
            "me_role": mem["role"] if is_active_member else ("boss_viewer" if me["is_boss"] else ""),
            "can_send": g["status"] == "active" and is_active_member,
            "can_report": g["status"] == "active" and is_active_member and not me["is_boss"],
            "readonly": not is_active_member,
            "is_member": is_active_member,
        })

    def _gov_groups(self, c):
        um = users_map(c)
        rows = c.execute("SELECT * FROM groups ORDER BY (status='active') DESC, rowid DESC").fetchall()
        out = []
        for g in rows:
            owner = um.get(g["owner_id"])
            member_rows = c.execute(
                "SELECT u.*, gm.role AS m_role FROM group_members gm JOIN users u ON u.id=gm.user_id "
                "WHERE gm.group_id=? AND gm.state='active' ORDER BY (gm.role='owner') DESC, gm.rowid", (g["id"],)
            ).fetchall()
            members = []
            for r in member_rows:
                m = user_public(r)
                m["member_role"] = r["m_role"]
                members.append(m)
            bm = group_member(c, g["id"], "boss")
            msg_count = c.execute("SELECT COUNT(*) FROM group_messages WHERE group_id=? AND kind='msg'", (g["id"],)).fetchone()[0]
            out.append({
                "id": g["id"], "name": g["name"], "purpose": g["purpose"], "status": g["status"],
                "owner": user_public(owner) if owner else None,
                "members": members, "member_count": len(members), "message_count": msg_count,
                "created_at": g["created_at"], "archived_at": g["archived_at"],
                "disabled_at": g["disabled_at"], "disabled_by": g["disabled_by"], "disabled_note": g["disabled_note"],
                "boss_invite_state": bm["state"] if bm else "",
            })
        stats = {
            "total": len(out),
            "active": sum(1 for x in out if x["status"] == "active"),
            "archived": sum(1 for x in out if x["status"] == "archived"),
            "disabled": sum(1 for x in out if x["status"] == "disabled"),
        }
        return self._send_json(200, {"groups": out, "stats": stats})

    # ---------------- POST ----------------
    def _api_post(self, path):
        body = self._read_json()
        if path == "/api/login":
            uid = str(body.get("user_id", "")).strip() or "boss"
            if uid != "boss" and not STAFF_MODE:
                return self._send_json(403, {"error": "仅本机运维入口可用"})
            c = conn()
            u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            c.close()
            if not u:
                return self._send_json(400, {"error": "账号不存在"})
            if (_uget(u, "status", "active") or "active") == "left":
                return self._send_json(403, {"error": "账号已离职，无法登录"})
            tok = uuid.uuid4().hex
            TOKENS[tok] = uid
            return self._send_json(200, {"token": tok, "user": user_public(u)})

        if path.startswith("/api/mcp/tools/"):
            return self._handle_mcp_tool(path, body)

        tok, me = self._auth()
        if not me:
            return self._deny_anon(path)
        if getattr(self, "_auth_via", "") == "token":
            if not self._token_channel_allowed("POST", path):
                return self._deny_token_path(me)
            body_err = self._token_body_error(path, body)
            if body_err:
                with LOCK:
                    c = conn()
                    try:
                        audit(c, me["id"], "token.access", "auth", "", 0, str(body_err.get("code") or "invalid_params"))
                        c.commit()
                    finally:
                        c.close()
                return self._send_json(400, body_err)
        if path in ("/api/member-dicts/depts", "/api/member-dicts/roles"):
            with LOCK:
                c = conn()
                try:
                    if path.endswith("/depts"):
                        return self._member_dict_dept_create(c, me, body)
                    return self._member_dict_role_create(c, me, body)
                finally:
                    c.close()
        if path == "/api/projects":
            with LOCK:
                c = conn()
                try:
                    return self._projects_create(c, me, body)
                finally:
                    c.close()
        if path == "/api/requirements":
            with LOCK:
                c = conn()
                try:
                    return self._requirements_create(c, me, body)
                finally:
                    c.close()
        _m_req_arch = re.match(r"^/api/requirements/([^/]+)/archive$", path)
        if _m_req_arch:
            with LOCK:
                c = conn()
                try:
                    return self._requirements_archive(c, me, unquote(_m_req_arch.group(1)), body)
                finally:
                    c.close()
        if path == "/api/hr/members" and self.command == "POST":
            with LOCK:
                c = conn()
                try:
                    return self._hr_member_create(c, me, body)
                finally:
                    c.close()
        _m_hrm = re.match(r"^/api/hr/members/([^/]+)/(deactivate|avatar)$", path)
        if _m_hrm:
            with LOCK:
                c = conn()
                try:
                    if _m_hrm.group(2) == "deactivate":
                        return self._hr_member_deactivate(c, me, unquote(_m_hrm.group(1)), body)
                    return self._hr_member_avatar_upload(c, me, unquote(_m_hrm.group(1)), body)
                finally:
                    c.close()
        if path == "/api/cindy/roster/refresh":
            with LOCK:
                c = conn()
                try:
                    return self._cindy_roster_refresh(c, me, body)
                finally:
                    c.close()
        if path == "/api/backup":
            with LOCK:
                c = conn()
                try:
                    return self._backup_create(c, me, body)
                finally:
                    c.close()
        if path.startswith("/api/hr/"):
            m_hr_off = re.match(r"^/api/hr/members/([^/]+)/offboard$", path)
            m_hr_cindy = re.match(r"^/api/hr/members/([^/]+)/cindy-offboard-confirm$", path)
            m_hr_req_act = re.match(r"^/api/hr/requests/([^/]+)/(confirm|cancel)$", path)
            with LOCK:
                c = conn()
                try:
                    if m_hr_off:
                        return self._hr_offboard(c, me, m_hr_off.group(1), body)
                    if m_hr_cindy:
                        return self._hr_cindy_confirm(c, me, m_hr_cindy.group(1), body)
                    if hr_m23 is not None and path == "/api/hr/requests/generate":
                        return self._send_json(*hr_m23.generate(c, me, body))
                    if hr_m23 is not None and path == "/api/hr/requests":
                        return self._send_json(*hr_m23.create_request(c, me, body))
                    if hr_m23 is not None and m_hr_req_act:
                        if m_hr_req_act.group(2) == "confirm":
                            return self._send_json(*hr_m23.confirm_request(c, me, m_hr_req_act.group(1), body))
                        return self._send_json(*hr_m23.cancel_request(c, me, m_hr_req_act.group(1), body))
                    if not me["is_boss"]:
                        audit(c, me["id"], "hr.access", "hr", "", 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "无权限：人事接口仅%s可用" % boss_label(), "code": "forbidden"})
                    return self._send_json(404, {"error": "接口不存在"})
                finally:
                    c.close()
        m_cindy = re.match(r"^/api/cindy/roster/([^/]+)/display_name$", path)
        if m_cindy:
            return self._cindy_rename(me, m_cindy.group(1), body)
        with LOCK:
            c = conn()
            try:
                if v11.handle_post(self, MOD, path, c, me, body):
                    return
                if path == "/api/config/reset":
                    return self._config_reset(c, me)

                m = re.match(r"^/api/mcp/bindings/([^/]+)/revoke$", path)
                if m:
                    return self._revoke_mcp_binding(c, me, m.group(1))

                if path == "/api/status":
                    if me["is_boss"]:
                        audit(c, me["id"], "status.set", "status", me["id"], 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "%s账号不设置工位状态" % boss_label()})
                    val = str(body.get("value", ""))
                    if val not in ("工作中", "休息", "离开", ""):
                        return self._send_json(400, {"error": "状态不合法"})
                    if val == "":
                        c.execute("UPDATE status SET value='',source='',updated_at='' WHERE user_id=?", (me["id"],))
                        c.execute("INSERT OR IGNORE INTO status VALUES(?, '', '', '')", (me["id"],))
                        audit(c, me["id"], "status.clear", "status", me["id"], 1)
                    else:
                        c.execute(
                            "INSERT INTO status VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
                            "value=excluded.value,source=excluded.source,updated_at=excluded.updated_at",
                            (me["id"], val, "手动设置", iso()),
                        )
                        audit(c, me["id"], "status.set", "status", me["id"], 1)
                    c.commit()
                    st = c.execute("SELECT * FROM status WHERE user_id=?", (me["id"],)).fetchone()
                    return self._send_json(200, {"status": status_info(st)})

                if path == "/api/daily":
                    if me["is_boss"]:
                        audit(c, me["id"], "daily.submit", "daily", me["id"], 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "%s账号不填写日报" % boss_label()})
                    done = str(body.get("done", "")).strip()
                    block = str(body.get("block", "")).strip()
                    nxt = str(body.get("next", "")).strip()
                    submit = bool(body.get("submit"))
                    today = today_day()
                    existing = c.execute("SELECT state FROM daily WHERE user_id=? AND day=?", (me["id"], today)).fetchone()
                    if existing and existing["state"] == "submitted":
                        audit(c, me["id"], "daily.submit" if submit else "daily.draft", "daily", me["id"], 0, "already_submitted")
                        c.commit()
                        return self._send_json(409, {"error": "今日日报已提交，不能再修改。", "code": "already_submitted"})
                    if not done:
                        return self._send_json(400, {"error": "请先填写完成了什么"})
                    state = "submitted" if submit else "draft"
                    c.execute(
                        "INSERT INTO daily(user_id,day,done,block,next,state,updated_at,source) VALUES(?,?,?,?,?,?,?,?) "
                        "ON CONFLICT(user_id,day) DO UPDATE SET done=excluded.done,block=excluded.block,next=excluded.next,"
                        "state=excluded.state,updated_at=excluded.updated_at,source=excluded.source",
                        (me["id"], today, done, block, nxt, state, iso(), WEB_SOURCE),
                    )
                    audit(c, me["id"], "daily.submit" if submit else "daily.draft", "daily", me["id"], 1)
                    c.commit()
                    d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today)).fetchone()
                    return self._send_json(200, {"daily": dict(d)})

                if path == "/api/ideas":
                    if me["is_boss"]:
                        audit(c, me["id"], "idea.submit", "ideas", me["id"], 0, "forbidden")
                        c.commit()
                        return self._send_json(403, {"error": "%s账号只读" % boss_label()})
                    text = str(body.get("text", "")).strip()
                    if not text:
                        return self._send_json(400, {"error": "请先写点内容"})
                    if len(text) > 2000:
                        return self._send_json(400, {"error": "内容过长（不超过 2000 字）"})
                    submit = bool(body.get("submit"))
                    vis = str(body.get("visibility", "wang" if submit else "self"))
                    if vis not in ("wang", "self"):
                        vis = "self"
                    if not submit:
                        vis = "self"
                    iid = "i" + uuid.uuid4().hex[:10]
                    ts = iso()
                    c.execute("INSERT INTO ideas VALUES(?,?,?,?,?,?,?)", (iid, me["id"], text, vis, "submitted" if submit else "draft", ts, ts))
                    audit(c, me["id"], "idea.submit" if submit else "idea.draft", "idea", iid, 1)
                    c.commit()
                    return self._send_json(200, {"id": iid})

                m = re.match(r"^/api/ideas/([^/]+)/withdraw$", path)
                if m:
                    return self._owner_idea_action(c, me, m.group(1), "withdraw")

                # ---- 私聊 ----
                m = re.match(r"^/api/pm/([^/]+)/read$", path)
                if m:
                    return self._pm_read(c, me, m.group(1))
                m = re.match(r"^/api/pm/([^/]+)$", path)
                if m:
                    return self._pm_send(c, me, m.group(1), body)

                # ---- 群组 ----
                if path == "/api/groups":
                    return self._group_create(c, me, body)
                m = re.match(r"^/api/groups/([^/]+)/messages/(\d+)/report$", path)
                if m:
                    return self._report_from_message(c, me, m.group(1), int(m.group(2)))
                m = re.match(r"^/api/groups/([^/]+)/(messages|invite|invite-boss|respond|rename|leave|remove|dissolve)$", path)
                if m:
                    gid, action = m.group(1), m.group(2)
                    if action == "respond":
                        return self._group_respond(c, me, gid, body)
                    if action == "dissolve":
                        return self._group_dissolve(c, me, gid)
                    if action == "leave":
                        return self._group_leave(c, me, gid)
                    return self._group_action(c, me, gid, action, body)

                # ---- 汇报卡 ----
                if path == "/api/reports":
                    return self._report_create(c, me, body)
                m = re.match(r"^/api/reports/([^/]+)/read$", path)
                if m:
                    return self._report_read(c, me, m.group(1))

                # ---- 群治理 ----
                m = re.match(r"^/api/governance/groups/([^/]+)/(disable|restore)$", path)
                if m:
                    return self._gov_action(c, me, m.group(1), m.group(2), body)

                return self._send_json(404, {"error": "接口不存在"})
            finally:
                c.close()

    # ---------------- R-329 M1：人事 API（仅负责人；写操作成功/拒绝均写审计仅元数据） ----------------
    def _hr_audit_deny(self, c, me, action, target_id, code):
        audit(c, me["id"], action, "roster", str(target_id or "")[:64], 0, code)
        c.commit()

    def _hr_receipt_public(self, r):
        try:
            actions = json.loads(r["actions_json"] or "[]")
        except Exception:
            actions = []
        try:
            cindy = json.loads(r["cindy_json"] or "{}")
        except Exception:
            cindy = {}
        return {
            "version": r["version"], "receipt_at": r["receipt_at"] or "", "receipt_by": r["receipt_by"] or "",
            "receipt_no": _uget(r, "receipt_no", ""), "result": r["result"] or "",
            "actions": actions if isinstance(actions, list) else [],
            "cindy": cindy if isinstance(cindy, dict) else {},
            "cindy_status": r["cindy_status"] or "", "cindy_disabled_at": r["cindy_disabled_at"] or "",
        }

    def _hr_change_public(self, r):
        try:
            meta = json.loads(r["meta_json"] or "{}")
        except Exception:
            meta = {}
        if not isinstance(meta, dict):
            meta = {}
        actor = r["actor"] or ""
        actor_name = boss_label() if actor == "boss" else (meta.get("actor_name") or actor)
        action = r["action"] or ""
        return {
            "id": r["id"], "time": r["created_at"] or "", "created_at": r["created_at"] or "",
            "actor": actor, "actor_name": actor_name, "action": action,
            "action_label": HR_CHANGE_LABELS.get(action, action),
            "employee_id": r["employee_id"] or "", "employee_name": meta.get("employee_name", ""),
            "dept": meta.get("dept", ""), "slot_id": meta.get("slot_id", ""),
            "protection_level": r["protection_level"] or "",
            "result": meta.get("result", ""), "meta": meta,
        }

    def _hr_member_item(self, c, u, slot, off, rec_by_oid):
        uid = u["id"]
        level = hr_protection_level(u)
        et = _uget(u, "employee_type", "formal") or "formal"
        status = _uget(u, "status", "active") or "active"
        item = {
            "id": uid, "name": (member_display_name(u) if u["is_boss"] else (u["name"] or "")),
            "alias": u["alias"] or "", "role": u["role"] or "", "dept": u["dept"] or "",
            "color": u["color"] or "", "is_boss": bool(u["is_boss"]),
            "status": status, "left_at": _uget(u, "left_at", ""), "join_at": _uget(u, "join_at", ""),
            "employee_type": et, "protection_level": level, "token_status": _uget(u, "token_status", ""),
            "protected_reason": hr_protected_reason(level),
            "slot": ({"slot_id": slot["slot_id"], "dept": slot["dept"], "dept_code": slot["dept_code"],
                      "seq": slot["seq"]} if slot else None),
            "temp": ({"project": _uget(u, "temp_project", ""), "deadline": _uget(u, "temp_deadline", ""),
                      "mentor": _uget(u, "temp_mentor", ""), "task": _uget(u, "temp_task", ""),
                      "exit_eval_status": _uget(u, "exit_eval_status", "待归档") or "待归档"}
                     if et == "temp" else None),
            "offboard": None, "cindy_status": "", "cindy_disabled_at": "", "cindy_sync_state": "",
            "cindy": None, "receipts": [],
        }
        _cfgm = _member_cfg(uid)
        item["perm"] = _member_perm_of(uid, _cfgm)
        item["active"] = (status != "left") and (_cfgm.get("active", True) is not False)
        item["joinedAt"] = _uget(u, "join_at", "") or _cfgm.get("joinedAt", "") or ""
        item["seat"] = slot["slot_id"] if slot else (_cfgm.get("seat") or "")
        item["avatarUrl"] = avatar_url_for(uid)
        item["cindyLinked"] = bool(c.execute("SELECT 1 FROM cindy_roster_map WHERE uid=?", (uid,)).fetchone())
        item["updatedAt"] = int(_cfgm.get("updatedAt") or 0)
        if _cfgm.get("cindyAvatar") or _cfgm.get("cindyStatus"):
            item["cindyAvatar"] = _cfgm.get("cindyAvatar", "")
            item["cindyAvatarColor"] = _cfgm.get("cindyAvatarColor", "")
            item["cindyVersion"] = _cfgm.get("cindyVersion", 0)
            item["cindyStatus"] = _cfgm.get("cindyStatus", "")
        if u["is_boss"]:
            item["protected_reason"] = ""
        if off is not None:
            receipts = rec_by_oid.get(off["id"], [])
            latest = receipts[-1] if receipts else None
            item["offboard"] = {
                "offboard_id": off["id"], "left_at": off["left_at"] or "", "reason": off["reason"] or "",
                "handover_note": off["handover_note"] or "", "protection_level": off["protection_level"] or "",
                "left_type": off["left_type"] or "正式", "single_holder_warning": bool(off["single_holder_warning"]),
                "actor": off["actor"] or "boss",
                "slot": {"slot_id": off["slot_id"] or "", "dept": off["slot_dept"] or (u["dept"] or ""),
                         "dept_code": off["slot_dept_code"] or "", "seq": off["slot_seq"] or 0},
            }
            item["receipts"] = receipts
            if latest:
                item["cindy_status"] = latest["cindy_status"]
                item["cindy_disabled_at"] = latest["cindy_disabled_at"]
                item["cindy"] = latest["cindy"]
                item["cindy_result"] = latest["result"]
                item["cindy_sync_state"] = latest["cindy_status"]
            else:
                item["cindy_status"] = "待 HRBP/待宿主处理"
                item["cindy_disabled_at"] = ""
                item["cindy_sync_state"] = "平台已离职 · Cindy 伙伴待停用（Cindy 同步中 · 待 HRBP/待宿主处理）"
        return item

    def _hr_members_get(self, c, me):
        q = parse_qs(urlparse(self.path).query)
        flt = ((q.get("filter") or ["active"])[0] or "active").strip() or "active"
        if flt not in ("active", "offboarded"):
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                         "fields": [{"field": "filter", "message": "filter 只能是 active 或 offboarded"}]})
        users = c.execute("SELECT * FROM users ORDER BY rowid").fetchall()
        slot_by_uid = {r["user_id"]: r for r in c.execute("SELECT * FROM slots WHERE user_id!=''").fetchall()}
        off_by_uid = {}
        for r in c.execute("SELECT * FROM hr_offboards ORDER BY created_at ASC, id ASC").fetchall():
            off_by_uid[r["employee_id"]] = r
        rec_by_oid = {}
        for r in c.execute("SELECT * FROM hr_receipts ORDER BY offboard_id ASC, version ASC").fetchall():
            rec_by_oid.setdefault(r["offboard_id"], []).append(self._hr_receipt_public(r))
        boss_row = None
        partners = []
        for u in users:
            if u["is_boss"]:
                boss_row = u
            else:
                partners.append(u)
        if flt == "active":
            order = ([boss_row] if boss_row is not None else []) + \
                    [u for u in partners if (_uget(u, "status", "active") or "active") != "left"]
        else:
            order = [u for u in partners if (_uget(u, "status", "active") or "active") == "left"]
        items = [self._hr_member_item(c, u, slot_by_uid.get(u["id"]), off_by_uid.get(u["id"]), rec_by_oid) for u in order]
        changes = [self._hr_change_public(r) for r in c.execute("SELECT * FROM roster_changes ORDER BY id DESC LIMIT 200").fetchall()]
        total_changes = c.execute("SELECT COUNT(*) FROM roster_changes").fetchone()[0]
        return self._send_json(200, {"ok": True, "filter": flt, "total": len(items), "members": items,
                                     "changes": changes, "changes_total": total_changes})

    def _hr_offboard(self, c, me, uid, body):
        uid = uid.strip() if isinstance(uid, str) else ""
        action = "roster.offboard"
        if not me["is_boss"]:
            self._hr_audit_deny(c, me, action, uid, "forbidden")
            return self._send_json(403, {"error": "无权限：仅%s可办理离职" % boss_label(), "code": "forbidden"})
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            self._hr_audit_deny(c, me, action, uid, "not_found")
            return self._send_json(404, {"error": "员工不存在", "code": "not_found"})
        if u["is_boss"] or u["id"] == me["id"]:
            self._hr_audit_deny(c, me, action, uid, "cannot_offboard_boss")
            return self._send_json(403, {"error": "%s不可被办理离职" % boss_label(), "code": "cannot_offboard_boss"})
        level = hr_protection_level(u)
        # R-411 红线 B5（老板最高权限）：负责人办理离职不设硬锁 403/二级拦截（此处仅负责人可调，非负责人 403）；hard/secondary/normal 统一仅需显式 confirm=true，
        # protection_level 仍照实落 hr_offboards 与审计；仅负责人本人（上面）不可被办理离职。
        if (_uget(u, "status", "active") or "active") == "left":
            self._hr_audit_deny(c, me, action, uid, "already_offboarded")
            return self._send_json(409, {"error": "该员工已离职，不能重复办理", "code": "already_offboarded"})
        if not isinstance(body, dict):
            body = {}
        conf = body.get("confirm")
        if conf is None:
            conf = body.get("acknowledge")
        if conf is not True:
            self._hr_audit_deny(c, me, action, uid, "confirm_required")
            return self._send_json(400, {"error": "请先勾选确认后再办理离职", "code": "confirm_required"})
        reason_raw = body.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""
        hn_raw = body.get("handover_note", "")
        if hn_raw is None:
            hn_raw = ""
        if not isinstance(hn_raw, str) or len(hn_raw.strip()) > 200:
            self._hr_audit_deny(c, me, action, uid, "invalid_field")
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                         "fields": [{"field": "handover_note", "message": "交接备注最多 200 字"}]})
        handover = hn_raw.strip()
        role = u["role"] or ""
        single = False
        if role in HR_CORE_ROLES:
            cnt = c.execute(
                "SELECT COUNT(*) FROM users WHERE role=? AND is_boss=0 AND COALESCE(status,'active')!='left' "
                "AND COALESCE(employee_type,'formal')!='temp'", (role,)).fetchone()[0]
            single = (cnt == 1)
        is_temp = (_uget(u, "employee_type", "formal") or "formal") == "temp"
        left_type_raw = body.get("left_type")
        left_type_raw = left_type_raw.strip() if isinstance(left_type_raw, str) else ""
        if is_temp:
            left_type = left_type_raw if left_type_raw in HR_TEMP_LEFT_TYPES else "临时员工离职"
        else:
            left_type = "正式"
        ts = iso()
        disp = u["name"] or uid
        slot = c.execute("SELECT * FROM slots WHERE user_id=?", (uid,)).fetchone()
        slot_id = slot["slot_id"] if slot else ""
        slot_dept = slot["dept"] if slot else (u["dept"] or "")
        slot_dept_code = slot["dept_code"] if slot else ""
        slot_seq = slot["seq"] if slot else 0
        day_key = today_day().replace("-", "")
        prefix = "OFF-%s-" % day_key
        last = c.execute("SELECT id FROM hr_offboards WHERE id LIKE ? ORDER BY id DESC LIMIT 1", (prefix + "%",)).fetchone()
        oseq = 1
        if last:
            try:
                oseq = int(str(last["id"]).rsplit("-", 1)[-1]) + 1
            except Exception:
                oseq = 1
        oid = "%s%03d" % (prefix, oseq)
        audit_action = "roster.temp_offboard" if is_temp else "roster.offboard"
        detail = ("protection=%s;reason_provided=%s;reason_len=%d;handover_provided=%s;handover_len=%d;"
                  "single_holder_warning=%s") % (
            level, "true" if len(reason) > 0 else "false", len(reason),
            "true" if len(handover) > 0 else "false", len(handover), "true" if single else "false")
        meta = {
            "employee_name": disp, "dept": u["dept"] or "", "role": role, "slot_id": slot_id,
            "left_type": left_type, "protection_level": level, "single_holder_warning": single,
            "employee_type": "temp" if is_temp else "formal",
            "reason_provided": bool(len(reason) > 0), "reason_len": len(reason),
            "handover_provided": bool(len(handover) > 0), "handover_len": len(handover),
            "result": "ok",
        }
        try:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE users SET status='left', left_at=? WHERE id=?", (ts, uid))
            c.execute("UPDATE slots SET kind='reserved', user_id='' WHERE user_id=?", (uid,))
            c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by=? WHERE user_id=? AND revoked_at=''",
                      (ts, "roster.offboard", uid))
            for gm in c.execute("SELECT group_id FROM group_members WHERE user_id=? AND state='active'", (uid,)).fetchall():
                c.execute("UPDATE group_members SET state='left' WHERE group_id=? AND user_id=?", (gm["group_id"], uid))
                sys_msg(c, gm["group_id"], "%s 已离职，自动退出群聊" % disp)
            c.execute(
                "INSERT INTO hr_offboards(id,employee_id,left_at,protection_level,reason,handover_note,left_type,"
                "single_holder_warning,slot_id,slot_dept,slot_dept_code,slot_seq,actor,created_at,cindy_status,cindy_disabled_at,assigned_hrbp) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (oid, uid, ts, level, reason, handover, left_type, 1 if single else 0,
                 slot_id, slot_dept, slot_dept_code, slot_seq, me["id"], ts, "待 HRBP/待宿主处理", "", hrbp_user_id()))
            c.execute(
                "INSERT INTO roster_changes(employee_id,action,protection_level,reason,meta_json,actor,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (uid, "offboard", level, reason, json.dumps(meta, ensure_ascii=False), me["id"], ts))
            audit(c, me["id"], audit_action, "roster", uid, 1, detail)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            self._hr_audit_deny(c, me, action, uid, "internal_error")
            return self._send_json(500, {"error": "办理离职失败，已回滚", "code": "internal_error"})
        return self._send_json(200, {
            "ok": True, "offboard_id": oid, "employee_id": uid, "left_at": ts, "left_type": left_type,
            "protection_level": level, "single_holder_warning": single,
            "cindy_status": "待 HRBP/待宿主处理",
            "cindy_sync_state": "平台已离职 · Cindy 伙伴待停用（Cindy 同步中 · 待 HRBP/待宿主处理）",
        })

    def _hr_cindy_confirm(self, c, me, uid, body):
        uid = uid.strip() if isinstance(uid, str) else ""
        action = "roster.cindy_confirm"
        if not me["is_boss"]:
            self._hr_audit_deny(c, me, action, uid, "forbidden")
            return self._send_json(403, {"error": "无权限：仅%s可录入 Cindy 回执" % boss_label(), "code": "forbidden"})
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            self._hr_audit_deny(c, me, action, uid, "not_found")
            return self._send_json(404, {"error": "员工不存在", "code": "not_found"})
        if not isinstance(body, dict):
            body = {}
        off = None
        oid_in = body.get("offboard_id")
        if isinstance(oid_in, str) and oid_in.strip():
            off = c.execute("SELECT * FROM hr_offboards WHERE id=? AND employee_id=?", (oid_in.strip(), uid)).fetchone()
        else:
            off = c.execute("SELECT * FROM hr_offboards WHERE employee_id=? ORDER BY created_at DESC, id DESC LIMIT 1",
                            (uid,)).fetchone()
        if not off:
            self._hr_audit_deny(c, me, action, uid, "not_found")
            return self._send_json(404, {"error": "离职单不存在", "code": "not_found"})
        oid = off["id"]
        cindy = body.get("cindy")
        if cindy is None:
            cindy = {}
        if not isinstance(cindy, dict):
            self._hr_audit_deny(c, me, action, uid, "invalid_field")
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                         "fields": [{"field": "cindy", "message": "cindy 必须是对象"}]})
        if any(k in body for k in ("cindy_status", "cindy_disabled_at")) or \
                any(k in cindy for k in ("cindy_status", "cindy_disabled_at", "receipt_by", "result")):
            self._hr_audit_deny(c, me, action, uid, "self_reported_field")
            return self._send_json(400, {"error": "cindy_status/cindy_disabled_at 由平台派生，不接受自报",
                                         "code": "self_reported_field"})
        res_in = body.get("result")
        if "result" in body and res_in is not None:
            if not isinstance(res_in, str) or res_in not in HR_RECEIPT_RESULTS:
                self._hr_audit_deny(c, me, action, uid, "invalid_field")
                return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                             "fields": [{"field": "result",
                                                         "message": "result 只能是 " + "｜".join(HR_RECEIPT_RESULTS)}]})
        session_stopped = cindy.get("session_stopped") is True
        partner_disabled = cindy.get("partner_disabled") is True
        if partner_disabled and not session_stopped:
            self._hr_audit_deny(c, me, action, uid, "receipt_inconsistent")
            return self._send_json(400, {"error": "事实组合矛盾：partner_disabled=true 时 session_stopped 必须为 true",
                                         "code": "receipt_inconsistent"})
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
        derived_result = "已处理" if partner_disabled else ("部分完成" if session_stopped else HR_RECEIPT_RESULTS[2])
        if "result" in body and res_in is not None and res_in != derived_result:
            self._hr_audit_deny(c, me, action, uid, "receipt_inconsistent")
            return self._send_json(400, {"error": "result 与事实派生结果不一致", "code": "receipt_inconsistent"})
        if fact["abnormal_reason"]:
            cindy_status = "异常"
        elif partner_disabled:
            cindy_status = "伙伴已停用"
        elif session_stopped:
            cindy_status = "部分完成·待宿主处理"
        else:
            cindy_status = HR_RECEIPT_RESULTS[2]
        cindy_disabled_at = fact["partner_disabled_at"] if partner_disabled else ""
        actions_in = body.get("actions")
        if actions_in is None:
            actions = []
        elif isinstance(actions_in, list):
            actions = [str(x)[:40] for x in actions_in if isinstance(x, str)]
        else:
            self._hr_audit_deny(c, me, action, uid, "invalid_field")
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                         "fields": [{"field": "actions", "message": "actions 必须是字符串数组"}]})
        receipt_at = body.get("receipt_at")
        receipt_at = receipt_at.strip() if isinstance(receipt_at, str) and receipt_at.strip() else iso()
        receipt_no = body.get("receipt_no")
        receipt_no = receipt_no.strip()[:80] if isinstance(receipt_no, str) else ""
        receipt_by = boss_label()  # M1 负责人页面录入：服务端一律覆盖为 actor 对应值，不采用客户端值
        ts = iso()
        ver = 0
        try:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT COALESCE(MAX(version),0) AS v FROM hr_receipts WHERE offboard_id=?", (oid,)).fetchone()
            ver = int(row["v"] or 0) + 1
            cindy_json = json.dumps(fact, ensure_ascii=False)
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
            c.execute(
                "INSERT INTO roster_changes(employee_id,action,protection_level,reason,meta_json,actor,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (uid, "cindy_receipt", off["protection_level"] or "", "", json.dumps(meta, ensure_ascii=False),
                 me["id"], ts))
            detail = "result=%s;version=%d;session_stopped=%s;partner_disabled=%s;abnormal=%s;actions=%d" % (
                derived_result, ver, "true" if session_stopped else "false",
                "true" if partner_disabled else "false", "true" if fact["abnormal_reason"] else "false", len(actions))
            audit(c, me["id"], action, "roster", uid, 1, detail)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            self._hr_audit_deny(c, me, action, uid, "internal_error")
            return self._send_json(500, {"error": "回执保存失败，已回滚", "code": "internal_error"})
        receipts = [self._hr_receipt_public(r) for r in c.execute(
            "SELECT * FROM hr_receipts WHERE offboard_id=? ORDER BY version ASC", (oid,)).fetchall()]
        return self._send_json(200, {
            "ok": True, "offboard_id": oid, "employee_id": uid, "version": ver,
            "result": derived_result, "cindy_status": cindy_status, "cindy_disabled_at": cindy_disabled_at,
            "receipt": receipts[-1] if receipts else {}, "receipts": receipts,
        })

    # ---------------- R-332 系统状态与备份卡（仅负责人） ----------------
    def _system_status(self, c, me):
        if not me["is_boss"]:
            audit(c, me["id"], "system.status", "system", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权限：仅%s可查看系统状态" % boss_label(), "code": "forbidden"})
        cfg = _LOADED_CONFIG if isinstance(_LOADED_CONFIG, dict) else {}
        brand = cfg.get("page_title") or "%s · %s %s" % (
            (cfg.get("company") or {}).get("name", ""), (cfg.get("platform") or {}).get("title", ""),
            (cfg.get("platform") or {}).get("edition", ""))
        df_name = os.path.basename(DB_PATH)
        if os.path.isfile(DB_PATH):
            st = os.stat(DB_PATH)
            df_size, df_mtime = int(st.st_size), _iso_from_mtime(st.st_mtime)
        else:
            df_size, df_mtime = 0, None
        auto, manual = _list_db_backups()
        updir = _backup_dir_path()
        if os.path.isdir(updir):
            writable = os.access(updir, os.W_OK)
        else:
            parent = os.path.dirname(updir) or "."
            writable = os.path.isdir(parent) and os.access(parent, os.W_OK)
        payload = {
            "ok": True,
            "version": {"app": APP_VERSION, "brand": brand, "edition": (cfg.get("platform") or {}).get("edition", "")},
            "started_at": iso(SERVER_STARTED_AT),
            "uptime_seconds": max(0, int((now_utc() - SERVER_STARTED_AT).total_seconds())),
            "data_file": {"name": df_name, "size_bytes": df_size, "mtime": df_mtime},
            "backups": {
                "auto": {"count": len(auto), "limit": 7, "latest_at": (_iso_from_mtime(auto[-1][2]) if auto else None)},
                "manual": {"count": len(manual), "latest_at": (_iso_from_mtime(manual[-1][2]) if manual else None)},
            },
            "backup_dir_writable": bool(writable),
        }
        return self._send_json(200, payload)

    def _backup_create(self, c, me, body):
        if not me["is_boss"]:
            audit(c, me["id"], "backup.create", "backup", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权限：仅%s可执行备份" % boss_label(), "code": "forbidden"})
        if (not isinstance(body, dict)) or any(k not in ("confirm",) for k in body.keys()) or \
                ("confirm" in body and body.get("confirm") is not True):
            audit(c, me["id"], "backup.create", "backup", "", 0, "invalid_body")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_body"})
        try:
            fname, size, created = _backup_db_file(manual=True)
        except Exception:
            audit(c, me["id"], "backup.create", "backup", "", 0, "result=failed;code=backup_failed")
            c.commit()
            return self._send_json(500, {"error": "备份失败，请检查磁盘空间或目录权限", "code": "backup_failed"})
        audit(c, me["id"], "backup.create", "backup", fname, 1,
              "result=ok;file_name=%s;size_bytes=%d" % (fname, size))
        c.commit()
        return self._send_json(200, {"ok": True, "file_name": fname, "size_bytes": size,
                                     "created_at": created, "manual_count": len(_list_db_backups()[1])})

    # ---- 配置写操作（R-328：PUT /api/config 多字段保存/恢复默认；仅负责人；兼容旧 PUT /api/config/company） ----
    def _api_put(self, path):
        body = self._read_json()
        tok, me = self._auth()
        if not me:
            return self._deny_anon(path)
        if getattr(self, "_auth_via", "") == "token":
            return self._deny_token_path(me)
        m_hr_req = re.match(r"^/api/hr/requests/([^/]+)$", path)
        if m_hr_req and hr_m23 is not None:
            with LOCK:
                c = conn()
                try:
                    return self._send_json(*hr_m23.update_request(c, me, m_hr_req.group(1), body))
                finally:
                    c.close()
        m_req_put = re.match(r"^/api/requirements/([^/]+)$", path)
        if m_req_put:
            with LOCK:
                c = conn()
                try:
                    return self._send_json(*self._requirements_update(c, me, unquote(m_req_put.group(1)), body))
                finally:
                    c.close()
        if path not in ("/api/config", "/api/config/company"):
            return self._send_json(404, {"error": "接口不存在"})
        with LOCK:
            c = conn()
            try:
                if path == "/api/config/company":
                    return self._config_update(c, me, body)
                return self._config_update_all(c, me, body)
            finally:
                c.close()

    # ---- R-354：成员管理 API（技术方案 §2/§3/§5；仅 boss；全部失败/拒绝写审计） ----
    def _member_deny(self, c, me, uid=""):
        audit(c, me["id"], "hr.member.write", "member", str(uid or "")[:64], 0, "result=denied")
        c.commit()
        return self._send_json(403, {"error": "无权限：仅%s可管理成员" % boss_label(), "code": "forbidden"})

    def _member_reject(self, c, me, action, uid, err, status=None):
        st, code, msg, fields = err
        audit(c, me["id"], action, "member", str(uid or "")[:64], 0, "result=rejected;code=%s" % code)
        c.commit()
        body = {"error": msg, "code": code}
        if fields:
            body["fields"] = fields
        return self._send_json(status or st, body)

    def _hr_member_create(self, c, me, body):
        if not me["is_boss"]:
            return self._member_deny(c, me, "")
        if getattr(self, "_last_body_bad", False):
            return self._member_reject(c, me, "hr.member.create", "", (400, "invalid_body", "请求体必须是 JSON 对象", []))
        clean, err = _hr_member_validate(body, True, None)
        if err:
            return self._member_reject(c, me, "hr.member.create", "", err)
        if "perm" in clean and clean["perm"] not in _MEMBER_PERMS and not _dict_role_code_exists(c, clean["perm"]):
            return self._member_reject(c, me, "hr.member.create", "", (400, "invalid_field", "角色不存在（请先在角色字典创建）",
                                                                       [{"field": "perm", "message": "角色不存在（请先在角色字典创建）"}]))
        seat_req = clean.get("seat", "")
        if seat_req:
            sl = c.execute("SELECT * FROM slots WHERE slot_id=?", (seat_req,)).fetchone()
            if not sl or sl["user_id"]:
                return self._member_reject(c, me, "hr.member.create", "", (400, "invalid_field", "工位号不存在或已被占用",
                                                                       [{"field": "seat", "message": "工位号不存在或已被占用"}]))
        now_ms = int(time.time() * 1000)
        state = {}
        try:
            old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
        except Exception:
            old_bytes = None

        def _mut(raw):
            members = raw.get("members")
            if not isinstance(members, list):
                members = copy.deepcopy(DEFAULT_MEMBERS_ALL)
                raw["members"] = members
            depts = raw.get("departments")
            if not isinstance(depts, list):
                depts = []
                raw["departments"] = depts
            uid_new = ""
            for _ in range(8):
                cand = "m" + uuid.uuid4().hex[:6]
                if not any(isinstance(mm, dict) and mm.get("id") == cand for mm in members):
                    uid_new = cand
                    break
            if not uid_new:
                raise _MemberErr(409, "uid_conflict", "成员 ID 生成冲突，请重试")
            seat_final = seat_req or _first_free_slot(c, clean["dept"])
            rec = {"id": uid_new, "name": clean["name"], "alias": clean.get("alias", ""), "role": clean["role"],
                   "dept": clean["dept"], "color": _MEMBER_COLOR_PALETTE[len(members) % len(_MEMBER_COLOR_PALETTE)],
                   "is_boss": False, "perm": clean.get("perm", "partner"), "active": True,
                   "seat": seat_final, "joinedAt": clean.get("joinedAt", ""), "avatar": "", "updatedAt": now_ms}
            boss_idx = next((i for i, mm in enumerate(members) if isinstance(mm, dict) and mm.get("is_boss")), len(members))
            members.insert(boss_idx, rec)
            dep = next((d for d in depts if isinstance(d, dict) and d.get("name") == clean["dept"]), None)
            if dep is None:
                dep = {"name": clean["dept"], "members": []}
                depts.append(dep)
            if isinstance(dep.get("members"), list) and uid_new not in dep["members"]:
                dep["members"].append(uid_new)
            hr = raw.get("hr") if isinstance(raw.get("hr"), dict) else {}
            raw["hr"] = hr
            if clean.get("perm") == "governor":
                for mm in members:
                    if isinstance(mm, dict) and mm.get("id") != uid_new and mm.get("perm") == "governor":
                        mm["perm"] = "partner"
                hr["governor_user_id"] = uid_new
            elif clean.get("perm") == "hrbp":
                for mm in members:
                    if isinstance(mm, dict) and mm.get("id") != uid_new and mm.get("perm") == "hrbp":
                        mm["perm"] = "partner"
                hr["hrbp_user_id"] = uid_new
            state["uid"] = uid_new
            state["seat"] = seat_final

        try:
            _save_members_config(_mut)
        except _MemberErr as e:
            return self._member_reject(c, me, "hr.member.create", "", (e.status, e.code, e.message, e.fields))
        except Exception:
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.create", "member", "", 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存成员失败，请重试", "code": "persist_failed"})
        uid_new = state["uid"]
        seat_final = state["seat"]
        try:
            c.execute("INSERT INTO users(id,name,alias,role,dept,color,is_boss,status,join_at,perm,avatar) VALUES(?,?,?,?,?,?,0,'active',?,?, '')",
                      (uid_new, clean["name"], clean.get("alias", ""), clean["role"], clean["dept"], _member_cfg(uid_new).get("color", "#3a78a8"),
                       clean.get("joinedAt", ""), clean.get("perm", "partner")))
            c.execute("INSERT OR IGNORE INTO status(user_id,value,source,updated_at) VALUES(?,?,?,?)", (uid_new, "", "", ""))
            if seat_final:
                _occupy_slot(c, uid_new, seat_final)
            fields = sorted([k for k in clean.keys()] + (["seat"] if seat_final else []))
            audit(c, me["id"], "hr.member.create", "member", uid_new, 1, "result=ok;fields=%s" % ",".join(fields))
            audit_id = _audit_last_id(c)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.create", "member", "", 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存成员失败，请重试", "code": "persist_failed"})
        _rewrite_roster_cache_after_members()
        return self._send_json(201, {"ok": True, "member": _member_api_item(c, uid_new), "auditId": audit_id})

    def _hr_member_update(self, c, me, uid, body):
        if not me["is_boss"]:
            return self._member_deny(c, me, uid)
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            audit(c, me["id"], "hr.member.update", "member", str(uid or "")[:64], 0, "result=failed;code=member_not_found")
            c.commit()
            return self._send_json(404, {"error": "成员不存在", "code": "member_not_found"})
        cfgm = _member_cfg(uid)
        if not cfgm:
            audit(c, me["id"], "hr.member.update", "member", uid, 0, "result=failed;code=member_not_found")
            c.commit()
            return self._send_json(404, {"error": "成员不存在", "code": "member_not_found"})
        if getattr(self, "_last_body_bad", False):
            return self._member_reject(c, me, "hr.member.update", uid, (400, "invalid_body", "请求体必须是 JSON 对象", []))
        clean, err = _hr_member_validate(body, False, cfgm)
        if err:
            return self._member_reject(c, me, "hr.member.update", uid, err)
        if "perm" in clean and clean["perm"] not in _MEMBER_PERMS and not _dict_role_code_exists(c, clean["perm"]):
            return self._member_reject(c, me, "hr.member.update", uid, (400, "invalid_field", "角色不存在（请先在角色字典创建）",
                                                                       [{"field": "perm", "message": "角色不存在（请先在角色字典创建）"}]))
        # 仅负责人本人不可改 perm；hard/secondary 成员允许改 perm（照常维护 hr.*）
        if "perm" in clean and (u["is_boss"] or uid == "boss"):
            audit(c, me["id"], "hr.member.update", "member", uid, 0, "result=rejected;code=protected_member")
            c.commit()
            return self._send_json(400, {"error": "负责人角色固定为负责人，不可修改角色", "code": "protected_member"})
        old_slot = c.execute("SELECT * FROM slots WHERE user_id=?", (uid,)).fetchone()
        old_slot_id = old_slot["slot_id"] if old_slot else ""
        dept_new = clean.get("dept", cfgm.get("dept") or "")
        seat_change = False
        seat_final = old_slot_id
        if "seat" in clean:
            seat_change = True
            if clean["seat"]:
                sl = c.execute("SELECT * FROM slots WHERE slot_id=?", (clean["seat"],)).fetchone()
                if not sl or (sl["user_id"] and sl["user_id"] != uid):
                    return self._member_reject(c, me, "hr.member.update", uid, (400, "invalid_field", "工位号不存在或已被占用",
                                                                             [{"field": "seat", "message": "工位号不存在或已被占用"}]))
                seat_final = clean["seat"]
            else:
                seat_final = _first_free_slot(c, dept_new)
        elif "dept" in clean and clean["dept"] != (cfgm.get("dept") or ""):
            seat_change = True
            seat_final = _first_free_slot(c, clean["dept"])
        now_ms = int(time.time() * 1000)
        try:
            old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
        except Exception:
            old_bytes = None

        def _mut(raw):
            members = raw.get("members") if isinstance(raw.get("members"), list) else []
            depts = raw.get("departments") if isinstance(raw.get("departments"), list) else []
            raw["members"] = members
            raw["departments"] = depts
            target = next((mm for mm in members if isinstance(mm, dict) and mm.get("id") == uid), None)
            if target is None:
                raise _MemberErr(404, "member_not_found", "成员不存在")
            for k in ("name", "role", "alias", "dept", "perm", "joinedAt"):
                if k in clean:
                    target[k] = clean[k]
            if not target.get("is_boss"):
                if "active" not in target:
                    target["active"] = True
                if "avatar" not in target:
                    target["avatar"] = ""
            target["updatedAt"] = now_ms
            if seat_change:
                target["seat"] = seat_final
            if "dept" in clean:
                new_dept = clean["dept"]
                for d in depts:
                    if isinstance(d, dict) and isinstance(d.get("members"), list):
                        if d.get("name") != new_dept and uid in d["members"]:
                            d["members"] = [x for x in d["members"] if x != uid]
                dep = next((d for d in depts if isinstance(d, dict) and d.get("name") == new_dept), None)
                if dep is None:
                    dep = {"name": new_dept, "members": []}
                    depts.append(dep)
                if isinstance(dep.get("members"), list) and uid not in dep["members"]:
                    dep["members"].append(uid)
            if "perm" in clean:
                hr = raw.get("hr") if isinstance(raw.get("hr"), dict) else {}
                raw["hr"] = hr
                new_perm = clean["perm"]
                if new_perm == "governor":
                    for mm in members:
                        if isinstance(mm, dict) and mm.get("id") != uid and mm.get("perm") == "governor":
                            mm["perm"] = "partner"
                    if hr.get("hrbp_user_id") == uid:
                        hr["hrbp_user_id"] = ""
                    hr["governor_user_id"] = uid
                elif new_perm == "hrbp":
                    for mm in members:
                        if isinstance(mm, dict) and mm.get("id") != uid and mm.get("perm") == "hrbp":
                            mm["perm"] = "partner"
                    if hr.get("governor_user_id") == uid:
                        hr["governor_user_id"] = ""
                    hr["hrbp_user_id"] = uid
                else:
                    if hr.get("governor_user_id") == uid:
                        hr["governor_user_id"] = ""
                    if hr.get("hrbp_user_id") == uid:
                        hr["hrbp_user_id"] = ""

        try:
            _save_members_config(_mut)
        except _MemberErr as e:
            return self._member_reject(c, me, "hr.member.update", uid, (e.status, e.code, e.message, e.fields))
        except Exception:
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.update", "member", uid, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存成员失败，请重试", "code": "persist_failed"})
        target_cfg = _member_cfg(uid)
        try:
            sets, vals = [], []
            for col in ("name", "alias", "role", "dept", "perm"):
                if col in clean:
                    sets.append(col + "=?")
                    vals.append(clean[col])
            if "joinedAt" in clean:
                sets.append("join_at=?")
                vals.append(clean["joinedAt"])
            if sets:
                vals.append(uid)
                c.execute("UPDATE users SET " + ",".join(sets) + " WHERE id=?", vals)
            if seat_change and seat_final != old_slot_id:
                _free_slot(c, uid)
                if seat_final:
                    _occupy_slot(c, uid, seat_final)
            fields = sorted([k for k in clean.keys()] + (["seat"] if seat_change else []))
            audit(c, me["id"], "hr.member.update", "member", uid, 1, "result=ok;fields=%s" % ",".join(fields))
            audit_id = _audit_last_id(c)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.update", "member", uid, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存成员失败，请重试", "code": "persist_failed"})
        _rewrite_roster_cache_after_members()
        cindy_info = {"attempted": False, "ok": False, "skipped": True}
        if any(k in clean for k in ("name", "role", "alias")) and cindy_direct is not None:
            map_row = c.execute("SELECT bot_id FROM cindy_roster_map WHERE uid=?", (uid,)).fetchone()
            bot_id = map_row["bot_id"] if map_row else ""
            final_name = target_cfg.get("name", "")
            final_role = target_cfg.get("role", "")
            final_alias = target_cfg.get("alias", "")
            if not bot_id:
                cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "cindy_not_linked"}
            elif not final_alias:
                cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "alias_empty"}
            elif not _ALIAS_RE.fullmatch(final_alias):
                cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "alias_not_latin",
                              "message": "花名非英文，Cindy 未同步"}
            else:
                try:
                    _enabled, _sw = cindy_direct.write_enabled()
                except Exception:
                    _enabled = False
                if not _enabled:
                    cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "cindy_write_disabled"}
                else:
                    live = cindy_direct.read_roster_rows()
                    row = None
                    if live.get("ok"):
                        row = next((r for r in live.get("items", []) if r.get("bot_id") == bot_id), None)
                    if not row:
                        cindy_info = {"attempted": True, "ok": False, "error": {"code": "roster_not_found", "message": "Cindy 名册未找到对应成员"}}
                        audit(c, me["id"], "roster.writeback.display_name", "member", uid, 0, "result=failed;code=roster_not_found")
                        c.commit()
                    else:
                        compose_fn = getattr(cindy_direct, "compose_display_name", None)
                        dn = compose_fn(final_name, final_role, final_alias) if callable(compose_fn) else ("%s（%s·%s）" % (final_name, final_role, final_alias))
                        clean_dn, verr = cindy_direct.validate_display_name(dn)
                        if verr:
                            cindy_info = {"attempted": True, "ok": False, "error": {"code": verr["code"], "message": verr["message"]}}
                            audit(c, me["id"], "roster.writeback.display_name", "member", uid, 0, "result=failed;code=%s" % verr["code"])
                            c.commit()
                        else:
                            try:
                                res = cindy_direct.rename_display_name(bot_id, clean_dn, int(row.get("current_version") or 0))
                            except Exception as exc:
                                res = {"ok": False, "code": "cindy_write_failed", "error": "写入失败（%s）" % type(exc).__name__}
                            if res.get("ok"):
                                apply_roster_member_from_cindy(c, uid, bot_id, clean_dn)
                                cindy_info = {"attempted": True, "ok": True, "version": res.get("version")}
                                audit(c, me["id"], "roster.writeback.display_name", "member", uid, 1, "result=ok;version=%s" % res.get("version"))
                            else:
                                cindy_info = {"attempted": True, "ok": False,
                                              "error": {"code": res.get("code", "cindy_write_failed"), "message": res.get("error") or "Cindy 写入失败"}}
                                audit(c, me["id"], "roster.writeback.display_name", "member", uid, 0,
                                      "result=failed;code=%s" % (res.get("code") or "cindy_write_failed"))
                            c.commit()
        return self._send_json(200, {"ok": True, "member": _member_api_item(c, uid), "cindy": cindy_info, "auditId": audit_id})

    def _hr_member_deactivate(self, c, me, uid, body):
        if not me["is_boss"]:
            return self._member_deny(c, me, uid)
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            audit(c, me["id"], "hr.member.deactivate", "member", str(uid or "")[:64], 0, "result=failed;code=member_not_found")
            c.commit()
            return self._send_json(404, {"error": "成员不存在", "code": "member_not_found"})
        # 仅负责人本人不可停用；hard/secondary 成员可由负责人停用（照实写 protection_level＋审计）。
        if u["is_boss"] or uid == "boss":
            audit(c, me["id"], "hr.member.deactivate", "member", uid, 0, "result=rejected;code=protected_member")
            c.commit()
            return self._send_json(400, {"error": "负责人不可停用", "code": "protected_member"})
        cfgm = _member_cfg(uid)
        if (_uget(u, "status", "active") or "active") == "left" and cfgm.get("active", True) is False:
            audit(c, me["id"], "hr.member.deactivate", "member", uid, 1, "result=ok;already=true")
            aid = _audit_last_id(c)
            c.commit()
            return self._send_json(200, {"ok": True, "member": _member_api_item(c, uid), "already": True, "auditId": aid})
        now_ms = int(time.time() * 1000)
        ts = iso()
        try:
            old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
        except Exception:
            old_bytes = None

        def _mut(raw):
            members = raw.get("members") if isinstance(raw.get("members"), list) else []
            raw["members"] = members
            target = next((mm for mm in members if isinstance(mm, dict) and mm.get("id") == uid), None)
            if target is None:
                raise _MemberErr(404, "member_not_found", "成员不存在")
            target["active"] = False
            target["updatedAt"] = now_ms
            if target.get("perm") in ("hrbp", "governor"):
                target["perm"] = "partner"
            hr = raw.get("hr") if isinstance(raw.get("hr"), dict) else {}
            raw["hr"] = hr
            if hr.get("governor_user_id") == uid:
                hr["governor_user_id"] = ""
            if hr.get("hrbp_user_id") == uid:
                hr["hrbp_user_id"] = ""

        try:
            _save_members_config(_mut)
        except _MemberErr as e:
            return self._member_reject(c, me, "hr.member.deactivate", uid, (e.status, e.code, e.message, e.fields))
        except Exception:
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.deactivate", "member", uid, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "停用成员失败，请重试", "code": "persist_failed"})
        disp = u["name"] or uid
        slot = c.execute("SELECT * FROM slots WHERE user_id=?", (uid,)).fetchone()
        slot_id = slot["slot_id"] if slot else ""
        slot_dept = slot["dept"] if slot else (u["dept"] or "")
        slot_dept_code = slot["dept_code"] if slot else ""
        slot_seq = slot["seq"] if slot else 0
        day_key = today_day().replace("-", "")
        prefix = "OFF-%s-" % day_key
        last = c.execute("SELECT id FROM hr_offboards WHERE id LIKE ? ORDER BY id DESC LIMIT 1", (prefix + "%",)).fetchone()
        oseq = 1
        if last:
            try:
                oseq = int(str(last["id"]).rsplit("-", 1)[-1]) + 1
            except Exception:
                oseq = 1
        oid = "%s%03d" % (prefix, oseq)
        level = hr_protection_level(u)
        try:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE users SET status='left', left_at=? WHERE id=?", (ts, uid))
            c.execute("UPDATE slots SET kind='reserved', user_id='' WHERE user_id=?", (uid,))
            c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by=? WHERE user_id=? AND revoked_at=''",
                      (ts, "hr.member.deactivate", uid))
            for gm in c.execute("SELECT group_id FROM group_members WHERE user_id=? AND state='active'", (uid,)).fetchall():
                c.execute("UPDATE group_members SET state='left' WHERE group_id=? AND user_id=?", (gm["group_id"], uid))
                sys_msg(c, gm["group_id"], "%s 已停用，自动退出群聊" % disp)
            c.execute(
                "INSERT INTO hr_offboards(id,employee_id,left_at,protection_level,reason,handover_note,left_type,"
                "single_holder_warning,slot_id,slot_dept,slot_dept_code,slot_seq,actor,created_at,cindy_status,cindy_disabled_at,assigned_hrbp) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (oid, uid, ts, level, "网页停用", "", "正式", 0, slot_id, slot_dept, slot_dept_code, slot_seq,
                 me["id"], ts, "待 HRBP/待宿主处理", "", hrbp_user_id()))
            c.execute("INSERT INTO roster_changes(employee_id,action,protection_level,reason,meta_json,actor,created_at) VALUES(?,?,?,?,?,?,?)",
                      (uid, "deactivate", level, "网页停用",
                       json.dumps({"employee_name": disp, "slot_id": slot_id}, ensure_ascii=False), me["id"], ts))
            audit(c, me["id"], "hr.member.deactivate", "member", uid, 1,
                  "result=ok;reason=web_deactivate;protection_level=%s" % level)
            audit_id = _audit_last_id(c)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.deactivate", "member", uid, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "停用成员失败，请重试", "code": "persist_failed"})
        _rewrite_roster_cache_after_members()
        return self._send_json(200, {"ok": True, "member": _member_api_item(c, uid), "auditId": audit_id})

    def _hr_member_avatar_upload(self, c, me, uid, body):
        if not me["is_boss"]:
            return self._member_deny(c, me, uid)
        if not _MEMBER_ID_RE.match(uid or ""):
            return self._member_reject(c, me, "hr.member.avatar", uid, (404, "member_not_found", "成员不存在", []))
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u or not _member_cfg(uid):
            audit(c, me["id"], "hr.member.avatar", "member", str(uid or "")[:64], 0, "result=failed;code=member_not_found")
            c.commit()
            return self._send_json(404, {"error": "成员不存在", "code": "member_not_found"})
        if not isinstance(body, dict):
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "invalid_body", "请求体必须是 JSON 对象", []))
        data_url = body.get("dataUrl")
        m = re.match(r"^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)$", data_url) if isinstance(data_url, str) else None
        if not m:
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_type_invalid", "仅支持 PNG/JPEG/WebP 图片", []))
        ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
        try:
            img = base64.b64decode(re.sub(r"\s+", "", m.group(2)), validate=True)
        except Exception:
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_type_invalid", "图片数据编码不合法", []))
        if len(img) > _AVATAR_MAX_BYTES:
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_too_large", "头像图片不能超过 2MB", []))
        if len(img) < _AVATAR_MIN_BYTES:
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_too_small", "头像图片过小", []))
        magic_ok = (ext == "png" and img[:8] == b"\x89PNG\r\n\x1a\n") or \
                   (ext == "jpg" and img[:3] == b"\xff\xd8\xff") or \
                   (ext == "webp" and img[:4] == b"RIFF" and img[8:12] == b"WEBP")
        if not magic_ok:
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_type_invalid", "图片内容与格式不符", []))
        # 写回 Cindy 只写 PNG——png 原样透传；jpg/webp 用 Pillow 转 PNG（失败 400 avatar_type_invalid）
        png_bytes = img if ext == "png" else b""
        if ext != "png":
            try:
                from PIL import Image as _PILImage
                _im = _PILImage.open(io.BytesIO(img))
                _im.load()
                _buf = io.BytesIO()
                if _im.mode not in ("RGB", "RGBA"):
                    _im = _im.convert("RGBA")
                _im.save(_buf, format="PNG")
                png_bytes = _buf.getvalue()
            except Exception:
                return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_type_invalid", "图片无法解析或转换失败", []))
        if len(png_bytes) < _AVATAR_MIN_BYTES:
            return self._member_reject(c, me, "hr.member.avatar", uid, (400, "avatar_too_small", "头像图片过小", []))
        now_ms = int(time.time() * 1000)
        try:
            old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
        except Exception:
            old_bytes = None
        avatar_dir = _avatars_dir()
        os.makedirs(avatar_dir, exist_ok=True)
        target_path = os.path.join(avatar_dir, "%s.%s" % (uid, ext))

        def _mut(raw):
            members = raw.get("members") if isinstance(raw.get("members"), list) else []
            raw["members"] = members
            target = next((mm for mm in members if isinstance(mm, dict) and mm.get("id") == uid), None)
            if target is None:
                raise _MemberErr(404, "member_not_found", "成员不存在")
            target["avatar"] = ext
            target["updatedAt"] = now_ms

        try:
            _save_members_config(_mut)
        except Exception:
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.avatar", "member", uid, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存头像失败，请重试", "code": "persist_failed"})
        try:
            _backup_existing_avatars(uid)
            fd, tmp = tempfile.mkstemp(prefix=".avatar.", suffix=".tmp", dir=avatar_dir)
            with os.fdopen(fd, "wb") as f:
                f.write(img)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, target_path)
            c.execute("UPDATE users SET avatar=? WHERE id=?", (ext, uid))
            audit(c, me["id"], "hr.member.avatar", "member", uid, 1, "result=ok;ext=%s;bytes=%d" % (ext, len(img)))
            audit_id = _audit_last_id(c)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            try:
                if os.path.isfile(target_path):
                    os.remove(target_path)
            except Exception:
                pass
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "hr.member.avatar", "member", uid, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存头像失败，请重试", "code": "persist_failed"})
        cindy_info = {"attempted": False, "ok": False, "skipped": True}
        png_too_large = len(png_bytes) > 5 * 1024 * 1024
        if png_too_large:
            cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "png_too_large",
                          "error": {"code": "avatar_too_large", "message": "转 PNG 后超过 5MB，未写回 Cindy"}}
            audit(c, me["id"], "roster.writeback.avatar", "member", uid, 0, "result=failed;code=avatar_too_large")
            c.commit()
        elif cindy_direct is not None and hasattr(cindy_direct, "set_bot_avatar"):
            map_row = c.execute("SELECT bot_id FROM cindy_roster_map WHERE uid=?", (uid,)).fetchone()
            bot_id = map_row["bot_id"] if map_row else ""
            if not bot_id:
                cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "cindy_not_linked"}
            else:
                try:
                    _enabled, _sw = cindy_direct.write_enabled()
                except Exception:
                    _enabled = False
                if not _enabled:
                    cindy_info = {"attempted": False, "ok": False, "skipped": True, "reason": "cindy_write_disabled"}
                else:
                    live = cindy_direct.read_roster_rows()
                    row = next((r for r in live.get("items", []) if r.get("bot_id") == bot_id), None) if live.get("ok") else None
                    if not row:
                        cindy_info = {"attempted": True, "ok": False, "error": {"code": "roster_not_found", "message": "Cindy 名册未找到对应成员"}}
                        audit(c, me["id"], "roster.writeback.avatar", "member", uid, 0, "result=failed;code=roster_not_found")
                        c.commit()
                    else:
                        try:
                            # 最终合同签名：set_bot_avatar(bot_id, png_bytes, expected_version, avatar_color=None, …)
                            res = cindy_direct.set_bot_avatar(bot_id, png_bytes, int(row.get("current_version") or 0),
                                                              avatar_color=row.get("avatar_color") or None, run_integrity=True)
                        except Exception as exc:
                            res = {"ok": False, "code": "cindy_write_failed", "error": "写入失败（%s）" % type(exc).__name__}
                        if res.get("ok"):
                            cindy_info = {"attempted": True, "ok": True, "version": res.get("version")}
                            audit(c, me["id"], "roster.writeback.avatar", "member", uid, 1, "result=ok;version=%s" % res.get("version"))
                        else:
                            cindy_info = {"attempted": True, "ok": False,
                                          "error": {"code": res.get("code", "cindy_write_failed"), "message": res.get("error") or "Cindy 写入失败"}}
                            audit(c, me["id"], "roster.writeback.avatar", "member", uid, 0,
                                  "result=failed;code=%s" % (res.get("code") or "cindy_write_failed"))
                        c.commit()
        if png_too_large:
            return self._send_json(413, {"error": "头像转 PNG 后超过 5MB，未写回 Cindy（本地已保存）", "code": "avatar_too_large",
                                         "avatarUrl": avatar_url_for(uid), "cindy": cindy_info, "auditId": audit_id})
        return self._send_json(200, {"ok": True, "avatarUrl": avatar_url_for(uid), "cindy": cindy_info, "auditId": audit_id})

    def _hr_member_avatar_clear(self, c, me, uid):
        if not me["is_boss"]:
            return self._member_deny(c, me, uid)
        if not _MEMBER_ID_RE.match(uid or ""):
            return self._member_reject(c, me, "hr.member.avatar_clear", uid, (404, "member_not_found", "成员不存在", []))
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        cfgm = _member_cfg(uid)
        if not u or not cfgm:
            audit(c, me["id"], "hr.member.avatar_clear", "member", str(uid or "")[:64], 0, "result=failed;code=member_not_found")
            c.commit()
            return self._send_json(404, {"error": "成员不存在", "code": "member_not_found"})
        marker = cfgm.get("avatar") or ""
        changed = (marker != "placeholder")
        now_ms = int(time.time() * 1000)
        if changed:
            try:
                old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
            except Exception:
                old_bytes = None

            def _mut(raw):
                members = raw.get("members") if isinstance(raw.get("members"), list) else []
                target = next((mm for mm in members if isinstance(mm, dict) and mm.get("id") == uid), None)
                if target is not None:
                    target["avatar"] = "placeholder"
                    target["updatedAt"] = now_ms

            try:
                _save_members_config(_mut)
                c.execute("UPDATE users SET avatar='placeholder' WHERE id=?", (uid,))
            except Exception:
                _restore_config_snapshot(old_bytes)
                audit(c, me["id"], "hr.member.avatar_clear", "member", uid, 0, "result=failed;code=persist_failed")
                c.commit()
                return self._send_json(500, {"error": "恢复占位失败，请重试", "code": "persist_failed"})
        audit(c, me["id"], "hr.member.avatar_clear", "member", uid, 1, "result=%s" % ("ok" if changed else "noop"))
        audit_id = _audit_last_id(c)
        c.commit()
        return self._send_json(200, {"ok": True, "avatarUrl": "", "auditId": audit_id})

    def _copy_cindy_avatar_to_local(self, uid, avatar_uri):
        m = re.match(r"^cindy-media://blobs/([0-9a-f]{64})\.(png|jpg|jpeg|webp)$", avatar_uri or "")
        if not m:
            return ""
        h, ext = m.group(1), ("jpg" if m.group(2) == "jpeg" else m.group(2))
        roots = []
        env_dir = (os.environ.get("OFFICE_CINDY_BLOB_DIR") or "").strip()
        if env_dir:
            roots.append(env_dir)
        appdata = os.environ.get("APPDATA") or ""
        if appdata:
            roots.append(os.path.join(appdata, "Cindy", "cindy-media", "blobs"))
        for root in roots:
            src = os.path.join(root, h[:2], h + "." + ext)
            if os.path.isfile(src):
                try:
                    d = _avatars_dir()
                    os.makedirs(d, exist_ok=True)
                    dst = os.path.join(d, "%s.%s" % (uid, ext))
                    with open(src, "rb") as f:
                        data = f.read()
                    if len(data) > _AVATAR_MAX_BYTES:
                        continue
                    if os.path.isfile(dst) and sha256_bytes(data) != sha256_bytes(open(dst, "rb").read()):
                        try:
                            _backup_existing_avatars(uid)
                        except Exception:
                            pass
                    tmp = dst + ".tmp"
                    with open(tmp, "wb") as f:
                        f.write(data)
                    os.replace(tmp, dst)
                    return ext
                except Exception:
                    continue
        return ""

    def _cindy_roster_refresh(self, c, me, body):
        if not me["is_boss"]:
            audit(c, me["id"], "roster.refresh", "roster", "", 0, "result=denied")
            c.commit()
            return self._send_json(403, {"error": "无权限：仅%s可刷新名册同步" % boss_label(), "code": "forbidden"})
        if cindy_direct is None:
            audit(c, me["id"], "roster.refresh", "roster", "", 0, "result=failed;code=cindy_unavailable")
            c.commit()
            return self._send_json(503, {"ok": False, "source": "cindy", "syncedAt": "", "updated": [], "conflicts": [],
                                         "code": "cindy_unavailable", "error": "Cindy 直连模块不可用", "warning": "Cindy 暂不可用"})
        live = cindy_direct.read_roster_rows()
        if not live.get("ok"):
            audit(c, me["id"], "roster.refresh", "roster", "", 0, "result=failed;code=cindy_unavailable")
            c.commit()
            return self._send_json(503, {"ok": False, "source": "cindy", "syncedAt": "", "updated": [], "conflicts": [],
                                         "code": "cindy_unavailable", "error": live.get("error") or "Cindy 活动库暂不可用",
                                         "warning": "Cindy 活动库暂不可用"})
        rows_by_bot = {r.get("bot_id"): r for r in live.get("items", [])}
        members_now = _LOADED_CONFIG.get("members") or []
        partners = [m for m in members_now if isinstance(m, dict) and not m.get("is_boss")]
        map_rows = {r["uid"]: r["bot_id"] for r in c.execute("SELECT uid, bot_id FROM cindy_roster_map").fetchall()}
        changed_cfg = {}
        updated = []
        conflicts = []
        write_enabled = False
        try:
            write_enabled, _sw = cindy_direct.write_enabled()
        except Exception:
            write_enabled = False
        for m in partners:
            uid = m.get("id", "")
            bot_id = map_rows.get(uid, "")
            if not bot_id:
                for bid, rw in rows_by_bot.items():
                    if _match_bot_member(rw.get("display_name", ""), [m]) == uid:
                        bot_id = bid
                        break
            if not bot_id or bot_id not in rows_by_bot:
                continue
            row = rows_by_bot[bot_id]
            try:
                c_upd = int(row.get("updated_at") or 0)
            except Exception:
                c_upd = 0
            l_upd = int(m.get("updatedAt") or 0)
            parts = parse_display_name_parts(row.get("display_name") or "")
            avatar_uri = row.get("avatar") or ""
            avatar_color = row.get("avatar_color") or ""
            c_status = row.get("status") or ""
            try:
                c_ver = int(row.get("current_version") or 0)
            except Exception:
                c_ver = 0
            # legacy 成员保护：无 updatedAt 且本地有 <uid>.jpg（avatar 字段缺失/空）→
            # 解析一致整条 skip（不拷头像、不 patch、不进 updated）；不一致记 legacy_diff 不覆盖；
            # 仅 avatar=="placeholder" 或本地无任何头像文件才按 Cindy 更晚拷 blob 并 patch avatar。
            if l_upd == 0 and not (m.get("avatar") or "") and os.path.isfile(os.path.join(_avatars_dir(), "%s.jpg" % uid)):
                same = parts is not None and (parts[0], parts[1], parts[2]) == (m.get("name", ""), m.get("role", ""), m.get("alias", ""))
                if same:
                    continue
                conflicts.append({"uid": uid, "winner": "local", "reason": "legacy_diff"})
                audit(c, me["id"], "roster.refresh", "member", uid, 1, "result=ok;winner=local;reason=legacy_diff")
                continue
            if l_upd > c_upd and l_upd > 0:
                reason = "local_newer"
                if parts is not None and (parts[0], parts[1], parts[2]) != (m.get("name", ""), m.get("role", ""), m.get("alias", "")):
                    reason = "parse_diff"
                    alias_local = m.get("alias", "")
                    if write_enabled and alias_local and _ALIAS_RE.fullmatch(alias_local):
                        dn = "%s（%s·%s）" % (m.get("name", ""), m.get("role", ""), alias_local)
                        try:
                            res = cindy_direct.rename_display_name(bot_id, dn, c_ver)
                        except Exception as exc:
                            res = {"ok": False, "code": "cindy_write_failed", "error": str(exc)[:80]}
                        if res.get("ok"):
                            audit(c, me["id"], "roster.writeback.display_name", "member", uid, 1, "result=ok;source=refresh;version=%s" % res.get("version"))
                        else:
                            audit(c, me["id"], "roster.writeback.display_name", "member", uid, 0,
                                  "result=failed;source=refresh;code=%s" % (res.get("code") or "failed"))
                conflicts.append({"uid": uid, "winner": "local", "reason": reason})
                audit(c, me["id"], "roster.refresh", "member", uid, 1, "result=ok;winner=local;reason=%s" % reason)
                continue
            patch = {}
            if parts is not None and (parts[0], parts[1], parts[2]) != (m.get("name", ""), m.get("role", ""), m.get("alias", "")):
                patch["name"], patch["role"], patch["alias"] = parts[0], parts[1], parts[2]
            copied_ext = ""
            if avatar_uri and avatar_uri != (m.get("cindyAvatar") or ""):
                copied_ext = self._copy_cindy_avatar_to_local(uid, avatar_uri)
            if copied_ext:
                patch["avatar"] = copied_ext
            if (m.get("cindyAvatar") or "") != avatar_uri or (m.get("cindyAvatarColor") or "") != avatar_color \
                    or int(m.get("cindyVersion") or 0) != c_ver or (m.get("cindyStatus") or "") != c_status:
                patch["cindyAvatar"] = avatar_uri
                patch["cindyAvatarColor"] = avatar_color
                patch["cindyVersion"] = c_ver
                patch["cindyStatus"] = c_status
            if patch:
                changed_cfg[uid] = patch
                updated.append(uid)
                if any(k in patch for k in ("name", "role", "alias")):
                    c.execute(
                        "INSERT INTO cindy_roster_map(uid,bot_id,display_name,updated_at) VALUES(?,?,?,?) "
                        "ON CONFLICT(uid) DO UPDATE SET bot_id=excluded.bot_id, display_name=excluded.display_name, updated_at=excluded.updated_at",
                        (uid, bot_id, row.get("display_name") or "", iso()))
                audit(c, me["id"], "roster.refresh", "member", uid, 1,
                      "result=ok;winner=cindy" + (";avatar_copied=%s" % copied_ext if copied_ext else ""))
        if changed_cfg:
            try:
                old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
            except Exception:
                old_bytes = None

            def _mut(raw):
                members = raw.get("members") if isinstance(raw.get("members"), list) else []
                raw["members"] = members
                for mm in members:
                    if isinstance(mm, dict) and mm.get("id") in changed_cfg:
                        mm.update(changed_cfg[mm["id"]])

            try:
                _save_members_config(_mut)
            except Exception:
                _restore_config_snapshot(old_bytes)
                audit(c, me["id"], "roster.refresh", "roster", "", 0, "result=failed;code=persist_failed")
                c.commit()
                return self._send_json(500, {"error": "同步名册落盘失败，请重试", "code": "persist_failed"})
            for uid2, patch in changed_cfg.items():
                if "name" in patch:
                    c.execute("UPDATE users SET name=?, role=?, alias=? WHERE id=?",
                              (patch["name"], patch["role"], patch["alias"], uid2))
        synced_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        global ROSTER_SYNC
        ROSTER_SYNC = {"ok": True, "source": "cindy", "updated": updated, "warning": ""}
        try:
            _write_roster_cache({"schema": 1, "source": "cindy", "synced_at": synced_at, "refreshed_by": "manual",
                                 "roles": {mm["id"]: mm.get("role", "") for mm in (_LOADED_CONFIG.get("members") or []) if isinstance(mm, dict) and not mm.get("is_boss")},
                                 "members": {mm["id"]: {"name": mm.get("name", ""), "alias": mm.get("alias", ""), "role": mm.get("role", "")}
                                             for mm in (_LOADED_CONFIG.get("members") or []) if isinstance(mm, dict) and not mm.get("is_boss")}})
        except Exception:
            pass
        audit(c, me["id"], "roster.refresh", "roster", "", 1, "result=ok;updated=%d;conflicts=%d" % (len(updated), len(conflicts)))
        c.commit()
        return self._send_json(200, {"ok": True, "source": "cindy", "syncedAt": synced_at, "updated": updated,
                                     "conflicts": conflicts, "warning": ""})

    # ---- R-404：成员管理「部门 / 角色」字典（仅 boss；审计；改部门级联引用；被引用不可删） ----
    def _dict_deny(self, c, me, action):
        audit(c, me["id"], action, "member_dict", "", 0, "forbidden")
        c.commit()
        return self._send_json(403, {"error": "只有%s可以维护部门与角色字典" % boss_label(), "code": "forbidden"})

    def _member_dicts_get(self, c, me):
        if not me["is_boss"]:
            audit(c, me["id"], "member_dict.view", "member_dict", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以查看部门与角色字典" % boss_label(), "code": "forbidden"})
        dept_counts, role_counts = _dict_member_counts()
        depts = []
        seen_dept = set()
        for r in _dict_dept_rows(c):
            nm = r.get("name") or ""
            depts.append({"name": nm, "count": int(dept_counts.get(nm, 0)), "sort": int(r.get("sort") or 0),
                          "fixed": nm == _DEPT_FIXED})
            seen_dept.add(nm)
        if _DEPT_FIXED not in seen_dept:
            depts.insert(0, {"name": _DEPT_FIXED, "count": int(dept_counts.get(_DEPT_FIXED, 0)), "sort": -1, "fixed": True})
        roles = [{"code": _ROLE_FIXED_CODE, "label": _ROLE_FIXED_LABEL, "perm": "boss", "count": 1, "sort": -1,
                  "builtin": True, "fixed": True}]
        for r in _dict_role_rows(c):
            code = r.get("code") or ""
            roles.append({"code": code, "label": r.get("label") or "", "perm": r.get("perm") or "",
                          "count": int(role_counts.get(code, 0)), "sort": int(r.get("sort") or 0),
                          "builtin": code in _MEMBER_PERMS, "fixed": False})
        return self._send_json(200, {"ok": True, "depts": depts, "roles": roles})

    @staticmethod
    def _dict_name_error(raw, what):
        """校验字典名称：返回 (clean, err)；err=(status, code, message)。"""
        if not isinstance(raw, str) or not raw.strip():
            return "", (400, "missing_field", "请填写%s名称" % what)
        v = raw.strip()
        if len(v) > 20 or _has_control_chars(v):
            return "", (400, "invalid_field", "%s名称须为 1–20 字" % what)
        return v, None

    def _member_dict_dept_create(self, c, me, body):
        if not me["is_boss"]:
            return self._dict_deny(c, me, "dept_dict.create")
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False):
            audit(c, me["id"], "dept_dict.create", "member_dict", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field"})
        if any(k not in ("name",) for k in body.keys()):
            audit(c, me["id"], "dept_dict.create", "member_dict", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field"})
        name, err = self._dict_name_error(body.get("name"), "部门")
        if err:
            audit(c, me["id"], "dept_dict.create", "member_dict", "", 0, "code=" + err[1])
            c.commit()
            return self._send_json(err[0], {"error": err[2], "code": err[1]})
        if name == _DEPT_FIXED:
            audit(c, me["id"], "dept_dict.create", "member_dict", name, 0, "code=fixed_dict")
            c.commit()
            return self._send_json(400, {"error": "系统默认项不可重复新增", "code": "fixed_dict"})
        try:
            row = c.execute("SELECT 1 FROM dept_dict WHERE name=?", (name,)).fetchone()
        except sqlite3.Error:
            row = None
        if row:
            audit(c, me["id"], "dept_dict.create", "member_dict", name, 0, "code=duplicate_dict")
            c.commit()
            return self._send_json(400, {"error": "已有同名部门", "code": "duplicate_dict"})
        mx = c.execute("SELECT COALESCE(MAX(sort),0) AS m FROM dept_dict").fetchone()["m"] or 0
        sort = int(mx) + 10
        c.execute("INSERT INTO dept_dict(name,sort,created_at,created_by) VALUES(?,?,?,?)", (name, sort, iso(), me["id"]))
        audit(c, me["id"], "dept_dict.create", "member_dict", name, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(201, {"ok": True, "item": {"name": name, "count": 0, "sort": sort, "fixed": False}, "auditId": aid})

    def _member_dict_dept_rename(self, c, me, old, body):
        if not me["is_boss"]:
            return self._dict_deny(c, me, "dept_dict.rename")
        old = (old or "").strip()
        if old == _DEPT_FIXED:
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 0, "code=fixed_dict")
            c.commit()
            return self._send_json(400, {"error": "系统默认项不可重命名", "code": "fixed_dict"})
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False) or any(k not in ("name",) for k in body.keys()):
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field"})
        new, err = self._dict_name_error(body.get("name"), "部门")
        if err:
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 0, "code=" + err[1])
            c.commit()
            return self._send_json(err[0], {"error": err[2], "code": err[1]})
        row = c.execute("SELECT * FROM dept_dict WHERE name=?", (old,)).fetchone()
        if not row:
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 0, "code=dict_not_found")
            c.commit()
            return self._send_json(404, {"error": "部门不存在", "code": "dict_not_found"})
        if new == old:
            c.commit()
            return self._send_json(200, {"ok": True, "changed": False, "item": {"oldName": old, "name": old, "sort": int(row["sort"] or 0), "updatedMembers": 0}})
        if new == _DEPT_FIXED or c.execute("SELECT 1 FROM dept_dict WHERE name=?", (new,)).fetchone():
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 0, "code=duplicate_dict")
            c.commit()
            return self._send_json(400, {"error": "已有同名部门", "code": "duplicate_dict"})
        try:
            old_bytes = open(CONFIG_PATH, "rb").read() if os.path.isfile(CONFIG_PATH) else None
        except Exception:
            old_bytes = None
        state = {"updated": 0}

        def _mut(raw):
            members = raw.get("members") if isinstance(raw.get("members"), list) else []
            raw["members"] = members
            cnt = 0
            for mm in members:
                if isinstance(mm, dict) and (mm.get("dept") or "") == old:
                    mm["dept"] = new
                    cnt += 1
            depts = raw.get("departments") if isinstance(raw.get("departments"), list) else []
            raw["departments"] = depts
            for d in depts:
                if isinstance(d, dict) and d.get("name") == old:
                    d["name"] = new
            state["updated"] = cnt

        try:
            _save_members_config(_mut)
            c.execute("UPDATE dept_dict SET name=? WHERE name=?", (new, old))
            c.execute("UPDATE users SET dept=? WHERE dept=?", (new, old))
            c.execute("UPDATE slots SET dept=? WHERE dept=?", (new, old))
            cnt = int(state.get("updated") or 0)
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 1, "result=ok;updated_members=%d" % cnt)
            aid = _audit_last_id(c)
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass
            _restore_config_snapshot(old_bytes)
            audit(c, me["id"], "dept_dict.rename", "member_dict", old, 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "保存部门字典失败，请重试", "code": "persist_failed"})
        _rewrite_roster_cache_after_members()
        dc, _rc = _dict_member_counts()
        return self._send_json(200, {"ok": True, "changed": True, "item": {"oldName": old, "name": new, "count": int(dc.get(new, 0)),
                                                                        "sort": int(row["sort"] or 0), "updatedMembers": cnt}, "auditId": aid})

    def _member_dict_dept_delete(self, c, me, name):
        if not me["is_boss"]:
            return self._dict_deny(c, me, "dept_dict.delete")
        name = (name or "").strip()
        if name == _DEPT_FIXED:
            audit(c, me["id"], "dept_dict.delete", "member_dict", name, 0, "code=fixed_dict")
            c.commit()
            return self._send_json(400, {"error": "系统默认项不可删除", "code": "fixed_dict"})
        row = c.execute("SELECT * FROM dept_dict WHERE name=?", (name,)).fetchone()
        if not row:
            audit(c, me["id"], "dept_dict.delete", "member_dict", name, 0, "code=dict_not_found")
            c.commit()
            return self._send_json(404, {"error": "部门不存在", "code": "dict_not_found"})
        dc, _rc = _dict_member_counts()
        cnt = int(dc.get(name, 0))
        if cnt > 0:
            audit(c, me["id"], "dept_dict.delete", "member_dict", name, 0, "code=dict_in_use;count=%d" % cnt)
            c.commit()
            return self._send_json(409, {"ok": False, "code": "dict_in_use", "count": cnt,
                                         "error": "该部门仍被 %d 位成员使用，请先迁移这些人后再删除。" % cnt})
        c.execute("DELETE FROM dept_dict WHERE name=?", (name,))
        audit(c, me["id"], "dept_dict.delete", "member_dict", name, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(200, {"ok": True, "deleted": True, "name": name, "auditId": aid})

    def _member_dict_role_create(self, c, me, body):
        if not me["is_boss"]:
            return self._dict_deny(c, me, "role_dict.create")
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False) or any(k not in ("label",) for k in body.keys()):
            audit(c, me["id"], "role_dict.create", "member_dict", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field"})
        label, err = self._dict_name_error(body.get("label"), "角色")
        if err:
            audit(c, me["id"], "role_dict.create", "member_dict", "", 0, "code=" + err[1])
            c.commit()
            return self._send_json(err[0], {"error": err[2], "code": err[1]})
        if label == _ROLE_FIXED_LABEL or c.execute("SELECT 1 FROM role_dict WHERE label=?", (label,)).fetchone():
            audit(c, me["id"], "role_dict.create", "member_dict", label, 0, "code=duplicate_dict")
            c.commit()
            return self._send_json(400, {"error": "已有同名角色", "code": "duplicate_dict"})
        code = ""
        used = set(r["code"] for r in _dict_role_rows(c)) | set(_MEMBER_PERMS) | {_ROLE_FIXED_CODE}
        for _ in range(20):
            cand = "r-" + uuid.uuid4().hex[:4]
            if cand not in used:
                code = cand
                break
        if not code:
            audit(c, me["id"], "role_dict.create", "member_dict", "", 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "角色编码生成失败，请重试", "code": "persist_failed"})
        mx = c.execute("SELECT COALESCE(MAX(sort),0) AS m FROM role_dict").fetchone()["m"] or 0
        sort = int(mx) + 10
        c.execute("INSERT INTO role_dict(code,label,perm,sort,created_at,created_by) VALUES(?,?,?,?,?,?)",
                  (code, label, "", sort, iso(), me["id"]))
        audit(c, me["id"], "role_dict.create", "member_dict", code, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(201, {"ok": True, "item": {"code": code, "label": label, "perm": "", "count": 0, "sort": sort,
                                                          "builtin": False, "fixed": False}, "auditId": aid})

    def _member_dict_role_rename(self, c, me, code, body):
        if not me["is_boss"]:
            return self._dict_deny(c, me, "role_dict.rename")
        code = (code or "").strip()
        if code == _ROLE_FIXED_CODE:
            audit(c, me["id"], "role_dict.rename", "member_dict", code, 0, "code=fixed_dict")
            c.commit()
            return self._send_json(400, {"error": "系统固定角色不可重命名", "code": "fixed_dict"})
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False) or any(k not in ("label",) for k in body.keys()):
            audit(c, me["id"], "role_dict.rename", "member_dict", code, 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field"})
        label, err = self._dict_name_error(body.get("label"), "角色")
        if err:
            audit(c, me["id"], "role_dict.rename", "member_dict", code, 0, "code=" + err[1])
            c.commit()
            return self._send_json(err[0], {"error": err[2], "code": err[1]})
        row = c.execute("SELECT * FROM role_dict WHERE code=?", (code,)).fetchone()
        if not row:
            audit(c, me["id"], "role_dict.rename", "member_dict", code, 0, "code=dict_not_found")
            c.commit()
            return self._send_json(404, {"error": "角色不存在", "code": "dict_not_found"})
        if label != row["label"] and (label == _ROLE_FIXED_LABEL or c.execute("SELECT 1 FROM role_dict WHERE label=? AND code!=?", (label, code)).fetchone()):
            audit(c, me["id"], "role_dict.rename", "member_dict", code, 0, "code=duplicate_dict")
            c.commit()
            return self._send_json(400, {"error": "已有同名角色", "code": "duplicate_dict"})
        c.execute("UPDATE role_dict SET label=? WHERE code=?", (label, code))
        audit(c, me["id"], "role_dict.rename", "member_dict", code, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        _dc, rc = _dict_member_counts()
        return self._send_json(200, {"ok": True, "item": {"code": code, "label": label, "perm": row["perm"] or "",
                                                          "count": int(rc.get(code, 0)), "builtin": code in _MEMBER_PERMS}, "auditId": aid})

    def _member_dict_role_delete(self, c, me, code):
        if not me["is_boss"]:
            return self._dict_deny(c, me, "role_dict.delete")
        code = (code or "").strip()
        if code in _MEMBER_PERMS or code == _ROLE_FIXED_CODE:
            audit(c, me["id"], "role_dict.delete", "member_dict", code, 0, "code=fixed_dict")
            c.commit()
            return self._send_json(400, {"error": "系统角色不可删除", "code": "fixed_dict"})
        row = c.execute("SELECT * FROM role_dict WHERE code=?", (code,)).fetchone()
        if not row:
            audit(c, me["id"], "role_dict.delete", "member_dict", code, 0, "code=dict_not_found")
            c.commit()
            return self._send_json(404, {"error": "角色不存在", "code": "dict_not_found"})
        _dc, rc = _dict_member_counts()
        cnt = int(rc.get(code, 0))
        if cnt > 0:
            audit(c, me["id"], "role_dict.delete", "member_dict", code, 0, "code=dict_in_use;count=%d" % cnt)
            c.commit()
            return self._send_json(409, {"ok": False, "code": "dict_in_use", "count": cnt,
                                         "error": "该角色仍被 %d 位成员使用，请先迁移这些人后再删除。" % cnt})
        c.execute("DELETE FROM role_dict WHERE code=?", (code,))
        audit(c, me["id"], "role_dict.delete", "member_dict", code, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(200, {"ok": True, "deleted": True, "code": code, "auditId": aid})

    # ---- R-357：需求页可创建可操作（仅负责人；DB 叠层三表；不改 requirements.json；空表输出与原来一致） ----
    def _projects_create(self, c, me, body):
        if not me["is_boss"]:
            audit(c, me["id"], "project.create", "project", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以创建项目" % boss_label(), "code": "forbidden"})
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False):
            audit(c, me["id"], "project.create", "project", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                         "fields": [{"field": "", "message": "请求体应为对象"}]})
        extra = [k for k in body.keys() if k not in ("name", "description")]
        if extra:
            fields = [{"field": str(k), "message": "不支持该字段"} for k in extra]
            audit(c, me["id"], "project.create", "project", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field", "fields": fields})
        raw_name = body.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            audit(c, me["id"], "project.create", "project", "", 0, "code=missing_field")
            c.commit()
            return self._send_json(400, {"error": "请填写项目名称", "code": "missing_field",
                                         "fields": [{"field": "name", "message": "请填写项目名称"}]})
        name = raw_name.strip()
        if len(name) > 60 or _has_control_chars(name):
            audit(c, me["id"], "project.create", "project", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "项目名称不合法", "code": "invalid_field",
                                         "fields": [{"field": "name", "message": "项目名称须非空且不超过 60 字"}]})
        desc = body.get("description", "")
        if desc is None:
            desc = ""
        if not isinstance(desc, str) or len(desc.strip()) > 500 or _has_control_chars(desc):
            audit(c, me["id"], "project.create", "project", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "项目简介不合法", "code": "invalid_field",
                                         "fields": [{"field": "description", "message": "项目简介不超过 500 字"}]})
        desc = desc.strip()
        base = _requirements_base_locked(c)
        projects = base.get("projects") if isinstance(base.get("projects"), list) else []
        for p in projects:
            if isinstance(p, dict) and str(p.get("name") or "").strip() == name:
                audit(c, me["id"], "project.create", "project", "", 0, "code=duplicate_project")
                c.commit()
                return self._send_json(400, {"error": "已有同名项目", "code": "duplicate_project",
                                             "fields": [{"field": "name", "message": "已有同名项目"}]})
        existing_ids = set(p.get("id") for p in projects if isinstance(p, dict))
        existing_ids.update(("office-platform", "tbd"))
        pid = ""
        for _ in range(20):
            cand = "p-" + uuid.uuid4().hex[:4]
            if cand not in existing_ids:
                pid = cand
                break
        if not pid:
            audit(c, me["id"], "project.create", "project", "", 0, "result=failed;code=persist_failed")
            c.commit()
            return self._send_json(500, {"error": "项目 ID 生成失败，请重试", "code": "persist_failed"})
        created_at = iso8()
        c.execute("INSERT INTO req_projects(id,name,description,created_at,created_by) VALUES(?,?,?,?,?)",
                  (pid, name, desc, created_at, me["id"]))
        audit(c, me["id"], "project.create", "project", pid, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(201, {"ok": True, "project": {"id": pid, "name": name, "shortName": name, "description": desc}, "auditId": aid})

    def _requirements_create(self, c, me, body):
        if not me["is_boss"]:
            audit(c, me["id"], "requirement.create", "requirement", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以创建需求" % boss_label(), "code": "forbidden"})
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False):
            audit(c, me["id"], "requirement.create", "requirement", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field",
                                         "fields": [{"field": "", "message": "请求体应为对象"}]})
        extra = [k for k in body.keys() if k not in _REQUIREMENT_CREATE_FIELDS]
        if extra:
            fields = [{"field": str(k), "message": "不支持该字段"} for k in extra]
            audit(c, me["id"], "requirement.create", "requirement", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "请求参数不合法", "code": "invalid_field", "fields": fields})
        base = _requirements_base_locked(c)
        projects = base.get("projects") if isinstance(base.get("projects"), list) else []
        pids = set(p.get("id") for p in projects if isinstance(p, dict))
        errs = []  # (code, field, message)
        # title
        raw_title = body.get("title")
        if not isinstance(raw_title, str) or not raw_title.strip():
            errs.append(("missing_field", "title", "请填写需求标题"))
            title = ""
        else:
            title = raw_title.strip()
            if len(title) > REQUIREMENT_SAFE_TEXT_MAX or _has_control_chars(title):
                errs.append(("invalid_title", "title", "标题过长或含控制字符"))
        # projectId
        project_id = body.get("projectId")
        if not isinstance(project_id, str) or not project_id.strip():
            errs.append(("missing_field", "projectId", "请选择所属项目"))
            project_id = ""
        else:
            project_id = project_id.strip()
            if project_id not in pids:
                errs.append(("invalid_project", "projectId", "所属项目不存在"))
        # summary
        summary = body.get("summary", "")
        if summary is None:
            summary = ""
        if not isinstance(summary, str) or len(summary) > REQUIREMENT_SAFE_TEXT_MAX:
            errs.append(("invalid_field", "summary", "摘要须为不超过 %d 字的文本" % REQUIREMENT_SAFE_TEXT_MAX))
            summary = ""
        # category
        category = body.get("category", "其他")
        if category is None:
            category = "其他"
        if not isinstance(category, str) or not category.strip() or len(category.strip()) > 30 or _has_control_chars(category):
            errs.append(("invalid_category", "category", "分类须为 1–30 字文本"))
            category = "其他"
        else:
            category = category.strip()
        # priority（R-408：只接受 "" 或 P0–P5；其余 400 invalid_field「等级须为 P0–P5」）
        priority = body.get("priority", "")
        if priority is None:
            priority = ""
        if not isinstance(priority, str) or not (priority == "" or priority in REQUIREMENT_EDIT_PRIORITIES):
            errs.append(("invalid_field", "priority", "等级须为 P0–P5"))
            priority = ""
        # owners
        owners = body.get("owners", [])
        if owners is None:
            owners = []
        names = []
        if not isinstance(owners, list):
            errs.append(("invalid_owner", "owners", "负责人须为名字数组"))
        else:
            bad_owner = False
            for ow in owners:
                if not isinstance(ow, str):
                    bad_owner = True
                    break
                nm = ow.strip()
                if not nm:
                    continue
                if _has_control_chars(nm) or len(nm) > 40:
                    bad_owner = True
                    break
                if nm not in names:
                    names.append(nm)
            owner_str = "、".join(names)
            if bad_owner or len(owner_str) > 200:
                errs.append(("invalid_owner", "owners", "负责人不合法"))
                owner_str = ""
        # batch
        batch = body.get("batch", "")
        if batch is None:
            batch = ""
        if not isinstance(batch, str) or len(batch) > 60:
            errs.append(("invalid_field", "batch", "批次须为不超过 60 字的文本"))
            batch = ""
        # dueDate
        due_date = body.get("dueDate", "")
        if due_date is None:
            due_date = ""
        if not isinstance(due_date, str) or (due_date != "" and not _req_valid_date(due_date)):
            errs.append(("invalid_date", "dueDate", "截止日期须为 YYYY-MM-DD 或空"))
            due_date = ""
        if errs:
            top_code = "missing_field" if any(e[0] == "missing_field" for e in errs) else errs[0][0]
            fields = [{"field": e[1], "message": e[2]} for e in errs]
            audit(c, me["id"], "requirement.create", "requirement", "", 0, "code=" + top_code)
            c.commit()
            return self._send_json(400, {"error": "需求字段校验未通过", "code": top_code, "fields": fields})
        # 编号：R-序号（3 位补零，超 999 自然增位）= max(纯数字后缀 over file∪custom∪overrides∪archived)+1，LOCK 内计算并防御式跳号
        used = set()
        for r in base.get("requirements") or []:
            if isinstance(r, dict) and isinstance(r.get("id"), str):
                used.add(r["id"])
        try:
            used.update(_req_archived_ids(c))
        except Exception:
            pass
        try:
            used.update(_requirement_override_rows(c).keys())
        except Exception:
            pass
        max_n = 0
        for rid in used:
            mm = re.match(r"^R-(\d+)$", rid)
            if mm:
                max_n = max(max_n, int(mm.group(1)))
        n = max_n + 1
        while True:
            cand = "R-%03d" % n
            if cand not in used:
                break
            n += 1
        rid = cand
        now8 = iso8()
        item = {"id": rid, "title": title, "projectId": project_id, "category": category,
                "tags": [category], "priority": priority, "status": _REQUIREMENT_ARCHIVE_DEFAULT_STATUS,
                "owner": owner_str, "collaborators": [], "proposer": boss_label(),
                "dueDate": due_date, "batch": batch, "summary": summary, "acceptance": "",
                "blockers": "", "docs": [], "latestUpdate": "", "isMajor": False,
                "updatedAt": now8, "createdAt": now8, "startedAt": "", "completedAt": "", "closedAt": "",
                "source": "web", "createdBy": me["id"]}
        c.execute("INSERT INTO req_custom_requirements(id,data_json,created_at,updated_at,created_by) VALUES(?,?,?,?,?)",
                  (rid, json.dumps(item, ensure_ascii=False), now8, now8, me["id"]))
        audit(c, me["id"], "requirement.create", "requirement", rid, 1, "result=ok;project=%s" % str(project_id)[:40])
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(201, {"ok": True, "requirement": item, "auditId": aid})

    def _requirements_archive(self, c, me, req_id, body):
        rid = str(req_id or "").strip()
        if not me["is_boss"]:
            audit(c, me["id"], "requirement.archive", "requirement", rid[:64], 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以删除需求" % boss_label(), "code": "forbidden"})
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False) or body.get("confirm") is not True:
            audit(c, me["id"], "requirement.archive", "requirement", rid[:64], 0, "code=confirm_required")
            c.commit()
            return self._send_json(400, {"error": "请确认删除需求", "code": "confirm_required"})
        if not rid:
            audit(c, me["id"], "requirement.archive", "requirement", "", 0, "code=requirement_not_found")
            c.commit()
            return self._send_json(404, {"error": "需求不存在", "code": "requirement_not_found"})
        if rid in _req_archived_ids(c):
            audit(c, me["id"], "requirement.archive", "requirement", rid, 1, "result=ok;already=true")
            aid = _audit_last_id(c)
            c.commit()
            return self._send_json(200, {"ok": True, "archived": True, "already": True, "id": rid, "auditId": aid})
        base = _requirements_base_locked(c)
        exists = any(isinstance(r, dict) and r.get("id") == rid for r in (base.get("requirements") or []))
        if not exists:
            audit(c, me["id"], "requirement.archive", "requirement", rid[:64], 0, "code=requirement_not_found")
            c.commit()
            return self._send_json(404, {"error": "需求不存在", "code": "requirement_not_found"})
        c.execute("INSERT OR IGNORE INTO req_archived(req_id,archived_at,archived_by) VALUES(?,?,?)", (rid, iso(), me["id"]))
        audit(c, me["id"], "requirement.archive", "requirement", rid, 1, "result=ok")
        aid = _audit_last_id(c)
        c.commit()
        return self._send_json(200, {"ok": True, "archived": True, "id": rid, "auditId": aid})

    # ---- R-348/R-357：负责人端需求全字段修改 PUT /api/requirements/<id>（仅负责人；白名单字段；overrides 落库不改源文件；已归档视为不存在 404） ----
    def _requirements_update(self, c, me, req_id, body):
        if not me["is_boss"]:
            audit(c, me["id"], "requirement.update", "requirement", str(req_id or "")[:64], 0, "forbidden")
            c.commit()
            return 403, {"error": "只有%s可以修改需求数据" % boss_label(), "code": "forbidden"}
        if not isinstance(body, dict) or getattr(self, "_last_body_bad", False):
            audit(c, me["id"], "requirement.update", "requirement", str(req_id or "")[:64], 0, "code=invalid_field")
            c.commit()
            return 400, {"error": "需求字段校验未通过", "code": "invalid_field",
                         "fields": [{"field": "", "message": "请求体应为对象"}]}
        # 已归档（软删除）id 一律按不存在处理（不可改已归档项）
        if str(req_id or "") in _req_archived_ids(c):
            audit(c, me["id"], "requirement.update", "requirement", str(req_id or "")[:64], 0, "code=requirement_not_found")
            c.commit()
            return 404, {"error": "需求不存在", "code": "requirement_not_found"}
        normalized = {}
        errors = []
        for field, val in body.items():
            msg = _req_validate_field(field, val)
            if msg:
                errors.append({"field": field, "message": msg})
            else:
                normalized[field] = _req_normalize_value(field, val)
        if errors:
            audit(c, me["id"], "requirement.update", "requirement", str(req_id or "")[:64], 0, "code=invalid_field")
            c.commit()
            return 400, {"error": "需求字段校验未通过", "code": "invalid_field", "fields": errors}

        base_payload = _requirements_base_locked(c)
        base = None
        for r in (base_payload.get("requirements") or []):
            if isinstance(r, dict) and r.get("id") == req_id:
                base = r
                break
        if base is None:
            audit(c, me["id"], "requirement.update", "requirement", str(req_id or "")[:64], 0, "not_found")
            c.commit()
            return 404, {"error": "需求不存在", "code": "requirement_not_found"}

        existing = _requirement_override_rows(c).get(req_id)
        current = _requirement_with_override(base, existing) if existing else copy.deepcopy(base)
        changed = [k for k in normalized if current.get(k) != normalized[k]]
        if not changed:
            return 200, {"ok": True, "requirement": current, "changed": False}

        # R-408：状态迁移时由服务端管理 startedAt/completedAt/closedAt（状态未变不动，保护回填值）
        managed_updates = {}
        if "status" in changed:
            old_status = current.get("status", "")
            new_status = normalized["status"]
            if old_status != new_status:
                now8 = iso8()
                cur_started = current.get("startedAt", "")
                if new_status in _REQUIREMENT_DEV_STATUSES:
                    if not (isinstance(cur_started, str) and cur_started.strip()):
                        managed_updates["startedAt"] = now8
                elif new_status == "待开始":
                    managed_updates["startedAt"] = ""
                # 新 status=已取消：保留 startedAt 原值不动
                if old_status != "已完成" and new_status == "已完成":
                    managed_updates["completedAt"] = now8
                    managed_updates["closedAt"] = ""
                elif old_status == "已完成" and new_status != "已完成":
                    managed_updates["completedAt"] = ""
                if old_status != "已取消" and new_status == "已取消":
                    managed_updates["closedAt"] = now8
                    managed_updates["completedAt"] = ""
                elif old_status == "已取消" and new_status != "已取消":
                    managed_updates["closedAt"] = ""

        custom_ids = set(r.get("id") for r in _req_db_customs(c) if isinstance(r, dict))
        merged = dict(existing[0]) if existing else {}
        for k in changed:
            merged[k] = normalized[k]
        base_for_resp = base
        if req_id in custom_ids:
            if managed_updates:
                new_base = copy.deepcopy(base)
                new_base.update(managed_updates)
                base_for_resp = new_base
                c.execute("UPDATE req_custom_requirements SET data_json=? WHERE id=?",
                          (json.dumps(new_base, ensure_ascii=False), req_id))
        else:
            merged.update(managed_updates)
        updated_at = iso()
        c.execute(
            "INSERT INTO requirement_overrides(req_id,fields_json,updated_at,updated_by) VALUES(?,?,?,?) "
            "ON CONFLICT(req_id) DO UPDATE SET fields_json=excluded.fields_json, "
            "updated_at=excluded.updated_at, updated_by=excluded.updated_by",
            (req_id, json.dumps(merged, ensure_ascii=False), updated_at, me["id"]),
        )
        audit(c, me["id"], "requirement.update", "requirement", req_id, 1, "fields=" + ",".join(sorted(changed)))
        c.commit()
        updated = _requirement_with_override(base_for_resp, (merged, updated_at))
        return 200, {"ok": True, "requirement": updated, "changed": True}

    def _config_update_all(self, c, me, body):
        """R-328 PUT /api/config（接口契约）：嵌套 company/platform/hr.protection 可编辑字段更新，仅负责人；逐字段 400 fields[field,message] 不落盘。"""
        if not me["is_boss"]:
            audit(c, me["id"], "config.update", "config", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以修改系统配置" % boss_label()})
        if not isinstance(body, dict):
            audit(c, me["id"], "config.update", "config", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "配置校验未通过", "code": "invalid_field", "fields": []})
        b_company = ("name", "nameEn", "shortName")
        b_platform = ("title", "edition", "seal", "bossLabel")
        hr_fields = ("protection.hard_uids", "protection.second_uids")
        unexpected = []
        present_set = set()
        raw_vals = {}
        for top, val in body.items():
            if top in ("company", "platform"):
                if not isinstance(val, dict):
                    unexpected.append({"field": top, "message": "格式不正确（应为对象）"})
                    continue
                allowed = b_company if top == "company" else b_platform
                for kk, vv in val.items():
                    if kk not in allowed:
                        unexpected.append({"field": "%s.%s" % (top, kk), "message": "不支持修改该配置项"})
                    else:
                        present_set.add((top, kk)); raw_vals[(top, kk)] = vv
            elif top == "hr":
                if not isinstance(val, dict):
                    unexpected.append({"field": "hr", "message": "格式不正确（应为对象）"})
                    continue
                for kk, vv in val.items():
                    if kk != "protection":
                        unexpected.append({"field": "hr.%s" % kk, "message": "不支持修改该配置项"})
                        continue
                    if not isinstance(vv, dict):
                        unexpected.append({"field": "hr.protection", "message": "格式不正确（应为对象）"})
                        continue
                    for pk, pv in vv.items():
                        if pk not in ("hard_uids", "second_uids"):
                            unexpected.append({"field": "hr.protection.%s" % pk, "message": "不支持修改该配置项"})
                        else:
                            present_set.add(("hr", "protection." + pk)); raw_vals[("hr", "protection." + pk)] = pv
            else:
                unexpected.append({"field": str(top), "message": "不支持修改该配置项"})
        all_fields = [(s_, k_) for s_, k_ in EDITABLE_CONFIG_FIELDS] + [("hr", "protection.hard_uids"), ("hr", "protection.second_uids")]
        present = [(s_, k_) for s_, k_ in all_fields if (s_, k_) in present_set]
        if not present and not unexpected:
            audit(c, me["id"], "config.update", "config", "", 0, "no_fields")
            c.commit()
            return self._send_json(400, {"error": "请至少提交一项可修改的配置", "code": "no_fields", "fields": []})
        defaults = _load_install_defaults()
        errors = list(unexpected)
        updates = {}
        hr_submitted = {}
        for sec, key in present:
            if sec == "hr":
                continue
            rv = raw_vals[(sec, key)]
            if (sec, key) == ("platform", "edition") and isinstance(rv, str) and rv.strip() == "":
                rv = defaults["platform"]["edition"]  # edition 空串归一为安装默认
            clean, err = _validate_config_field(sec, key, rv)
            if err:
                errors.append({"field": err["field"], "message": err["message"]})
            else:
                updates[(sec, key)] = clean
        if ("hr", "protection.hard_uids") in present or ("hr", "protection.second_uids") in present:
            cur_prot = (_LOADED_CONFIG.get("hr") or {}).get("protection") or _default_hr_protection([m for m in USERS if not m[6]])
            cur_hard = cur_prot.get("hard_uids") or []
            cur_second = cur_prot.get("second_uids") or []
            raw_hard = raw_vals.get(("hr", "protection.hard_uids"))
            raw_second = raw_vals.get(("hr", "protection.second_uids"))
            sub_hard = ("hr", "protection.hard_uids") in present
            sub_second = ("hr", "protection.second_uids") in present
            hard_list, hard_err = (_clean_uid_list(raw_hard) if sub_hard else (list(cur_hard), None))
            second_list, second_err = (_clean_uid_list(raw_second) if sub_second else (list(cur_second), None))
            hr_errors = []
            if sub_hard and hard_err:
                hr_errors.append({"field": HR_HARD_FIELD, "message": hard_err})
            if sub_second and second_err:
                hr_errors.append({"field": HR_SECOND_FIELD, "message": second_err})
            if hard_err is None and second_err is None:
                valid_ids = {x["id"] for x in _protection_candidates(c)}
                if not hard_list:
                    hr_errors.append({"field": HR_HARD_FIELD, "message": "硬锁名单不能为空"})
                if not second_list:
                    hr_errors.append({"field": HR_SECOND_FIELD, "message": "二级保护名单不能为空"})
                overlap = set(hard_list) & set(second_list)
                if overlap:
                    if sub_hard:
                        hr_errors.append({"field": HR_HARD_FIELD, "message": "硬锁与二级保护名单不能重叠"})
                    if sub_second or not sub_hard:
                        hr_errors.append({"field": HR_SECOND_FIELD, "message": "硬锁与二级保护名单不能重叠"})
                bad_hard = any(u not in valid_ids for u in hard_list)
                bad_second = any(u not in valid_ids for u in second_list)
                if bad_hard or bad_second:
                    if sub_hard and bad_hard:
                        hr_errors.append({"field": HR_HARD_FIELD, "message": "只能选择在岗成员"})
                    if sub_second and bad_second:
                        hr_errors.append({"field": HR_SECOND_FIELD, "message": "只能选择在岗成员"})
                    if not sub_hard and bad_hard:
                        hr_errors.append({"field": HR_HARD_FIELD, "message": "只能选择在岗成员"})
                    if not sub_second and bad_second:
                        hr_errors.append({"field": HR_SECOND_FIELD, "message": "只能选择在岗成员"})
            if hr_errors:
                errors.extend(hr_errors)
            else:
                # 保存时整组写入合并后的两组，保证配置文件中 hr.protection 结构完整可持久化（审计仍只记提交字段名）
                hr_submitted = {"hard_uids": hard_list, "second_uids": second_list}
        if errors:
            audit(c, me["id"], "config.update", "config", "", 0, "code=invalid_field")
            c.commit()
            return self._send_json(400, {"error": "配置校验未通过", "code": "invalid_field", "fields": errors})
        fields_str = ",".join("%s.%s" % (x, y) for x, y in present)
        if hr_submitted:
            updates[("hr", "protection", "hard_uids")] = hr_submitted["hard_uids"]
            updates[("hr", "protection", "second_uids")] = hr_submitted["second_uids"]
        try:
            _save_config_updates(updates)
        except Exception:
            audit(c, me["id"], "config.update", "config", "", 0, "write_failed")
            c.commit()
            return self._send_json(500, {"error": "保存配置失败，请检查配置文件是否可写"})
        audit(c, me["id"], "config.update", "config", "", 1, "fields=%s" % fields_str)
        c.commit()
        return self._send_json(200, _config_payload(c))

    def _config_reset(self, c, me):
        """R-328 POST /api/config/reset：恢复安装默认 7 字段并持久化（仅负责人）；审计 config.update success=1 detail=reset=1;fields=<7字段>。"""
        if not me["is_boss"]:
            audit(c, me["id"], "config.update", "config", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以恢复默认配置" % boss_label()})
        defaults = _load_install_defaults()
        updates = {}
        for sec, key in EDITABLE_CONFIG_FIELDS:
            clean, err = _validate_config_field(sec, key, defaults[sec][key])
            if err:
                audit(c, me["id"], "config.update", "config", "", 0, "invalid_defaults")
                c.commit()
                return self._send_json(500, {"error": "默认配置不可用，请联系管理员"})
            updates[(sec, key)] = clean
        try:
            _save_config_updates(updates)
        except Exception:
            audit(c, me["id"], "config.update", "config", "", 0, "write_failed")
            c.commit()
            return self._send_json(500, {"error": "保存配置失败，请检查配置文件是否可写"})
        fields_str = ",".join("%s.%s" % (x, y) for x, y in EDITABLE_CONFIG_FIELDS)
        audit(c, me["id"], "config.update", "config", "", 1, "reset=1;fields=%s" % fields_str)
        c.commit()
        return self._send_json(200, _config_payload(c))

    def _config_update(self, c, me, body):
        if not me["is_boss"]:
            audit(c, me["id"], "config.update", "config", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有%s可以修改公司配置" % boss_label()})
        name, code, err = _validate_company_name(body.get("name"))
        if code:
            audit(c, me["id"], "config.update", "config", "", 0, code)
            c.commit()
            return self._send_json(400, {"error": err, "code": code})
        try:
            _save_company_name(name)
        except Exception:
            audit(c, me["id"], "config.update", "config", "", 0, "write_failed")
            c.commit()
            return self._send_json(500, {"error": "保存配置失败，请检查配置文件是否可写"})
        audit(c, me["id"], "config.update", "config", "", 1, "field=company.name")
        c.commit()
        return self._send_json(200, _config_payload(c))

    # ---- 私聊写操作 ----
    def _pm_read(self, c, me, emp_id):
        emp = self._pm_emp_row(c, emp_id)
        if not emp:
            audit(c, me["id"], "pm.read", "pm", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "会话不存在", "code": "not_found"})
        if not (me["is_boss"] or me["id"] == emp_id):
            audit(c, me["id"], "pm.read", "pm", emp_id, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权访问该会话", "code": "forbidden"})
        if me["is_boss"]:
            c.execute("UPDATE dm_messages SET read_by_boss=1 WHERE emp_id=? AND sender_id!='boss' AND read_by_boss=0", (emp_id,))
        else:
            c.execute("UPDATE dm_messages SET read_by_emp=1 WHERE emp_id=? AND sender_id='boss' AND read_by_emp=0", (emp_id,))
        audit(c, me["id"], "pm.read", "pm", emp_id, 1)
        c.commit()
        return self._send_json(200, {"ok": True, "nav": nav_counts(c, me)})

    def _pm_send(self, c, me, emp_id, body):
        emp = self._pm_emp_row(c, emp_id)
        if not emp:
            audit(c, me["id"], "pm.send", "pm", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "会话不存在", "code": "not_found"})
        if not (me["is_boss"] or me["id"] == emp_id):
            audit(c, me["id"], "pm.send", "pm", emp_id, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权向该会话发送消息", "code": "forbidden"})
        if (_uget(emp, "status", "active") or "active") == "left":
            # R-329 H4：已离职伙伴的历史会话只读保留（仍可读，不再可发）
            audit(c, me["id"], "pm.send", "pm", emp_id, 0, "offboarded")
            c.commit()
            return self._send_json(403, {"error": "该伙伴已离职，历史会话只读", "code": "offboarded"})
        content = str(body.get("content", "")).strip()
        if not content:
            return self._send_json(400, {"error": "请先写点内容", "code": "content_required"})
        if len(content) > MAX_TEXT:
            return self._send_json(400, {"error": "内容过长（不超过 %d 字）" % MAX_TEXT, "code": "too_long"})
        if me["is_boss"]:
            sender = "boss"
            rb, re_ = 1, 0
        else:
            sender = me["id"]
            rb, re_ = 0, 1
        ts = iso()
        cur = c.execute(
            "INSERT INTO dm_messages(emp_id,sender_id,content,created_at,read_by_boss,read_by_emp) VALUES(?,?,?,?,?,?)",
            (emp_id, sender, content, ts, rb, re_),
        )
        msg_id = cur.lastrowid
        audit(c, me["id"], "pm.send", "pm", emp_id, 1)
        c.commit()
        return self._send_json(200, {"ok": True, "id": msg_id, "created_at": ts})

    # ---- 群组写操作 ----
    def _clean_member_ids(self, c, raw, allow_boss=False):
        if not isinstance(raw, list):
            return []
        ids = []
        for x in raw:
            if not isinstance(x, str):
                continue
            if x == "boss":
                if allow_boss:
                    ids.append(x)
                continue
            row = c.execute("SELECT id FROM users WHERE id=? AND is_boss=0", (x,)).fetchone()
            if row and row["id"] not in ids:
                ids.append(row["id"])
        return ids

    def _group_create(self, c, me, body):
        # R-320：负责人可创建群聊并成为群主（原「负责人账号不创建项目群」规则已废止）
        raw_name = body.get("name", "")
        name = raw_name.strip() if isinstance(raw_name, str) else ""
        raw_purpose = body.get("purpose", "")
        purpose = raw_purpose.strip() if isinstance(raw_purpose, str) else ""
        if not name or len(name) > 30:
            audit(c, me["id"], "group.create", "group", "", 0, "invalid_name")
            c.commit()
            return self._send_json(400, {"error": "请填写群名（1–30 字）"})
        if purpose not in PURPOSES:
            audit(c, me["id"], "group.create", "group", "", 0, "invalid_purpose")
            c.commit()
            return self._send_json(400, {"error": "请选择用途：讨论 或 汇报"})
        raw_ids = body.get("member_ids", [])
        if isinstance(raw_ids, list) and "boss" in raw_ids and not me["is_boss"]:
            audit(c, me["id"], "group.create", "group", "", 0, "boss_in_members")
            c.commit()
            return self._send_json(400, {"error": "建群时不自动邀请%s；可在群内由群主单独邀请%s" % (boss_label(), boss_label())})
        member_ids = [x for x in self._clean_member_ids(c, raw_ids) if x != me["id"]]
        gid = "g" + uuid.uuid4().hex[:10]
        ts = iso()
        c.execute("INSERT INTO groups(id,name,purpose,owner_id,status,created_at) VALUES(?,?,?,?,?,?)",
                  (gid, name, purpose, me["id"], "active", ts))
        c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (gid, me["id"], "owner", "active", ts))
        names = []
        for uid in member_ids:
            c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (gid, uid, "member", "active", ts))
            u = c.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()
            names.append(u["name"])
        text = "%s 创建了项目群「%s」" % (member_display_name(me), name)
        if names:
            text += "，邀请 %s 加入" % "、".join(names)
        text += "。本群为工作群，群聊记录对群成员、%s和%s可见" % (boss_label(), governor_ref())
        sys_msg(c, gid, text)
        audit(c, me["id"], "group.create", "group", gid, 1)
        c.commit()
        return self._send_json(200, {"id": gid})

    def _group_member_ctx(self, c, me, gid, action):
        """返回 (group, mem) 或 None（已发送错误响应）。"""
        audit_action = "group.msg" if action == "messages" else ("group." + action)
        if not safe_id(GROUP_RE, gid):
            audit(c, me["id"], audit_action, "group", "", 0, "not_found")
            c.commit()
            self._send_json(404, {"error": "群聊不存在", "code": "not_found"})
            return None
        g = c.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        if not g or g["status"] == "archived":
            audit(c, me["id"], audit_action, "group", gid, 0, "not_found")
            c.commit()
            self._send_json(404, {"error": "群聊不存在或已解散", "code": "not_found"})
            return None
        mem = group_member(c, gid, me["id"])
        if not mem or mem["state"] != "active":
            audit(c, me["id"], audit_action, "group", gid, 0, "forbidden")
            c.commit()
            err = "%s未加入该群，仅可只读查看；接受群主邀请后可成为成员并发言" % boss_label() if me["is_boss"] else "无权操作该群聊"
            self._send_json(403, {"error": err, "code": "forbidden"})
            return None
        return g, mem

    def _group_action(self, c, me, gid, action, body):
        ctx = self._group_member_ctx(c, me, gid, action)
        if not ctx:
            return
        g, mem = ctx
        if action == "messages":
            if g["status"] != "active":
                audit(c, me["id"], "group.msg", "group", gid, 0, "disabled")
                c.commit()
                return self._send_json(400, {"error": "该群聊已被停用，暂不能发言", "code": "group_disabled"})
            content = str(body.get("content", "")).strip()
            if not content:
                audit(c, me["id"], "group.msg", "group", gid, 0, "empty")
                c.commit()
                return self._send_json(400, {"error": "请先写点内容", "code": "empty"})
            if len(content) > MAX_TEXT:
                audit(c, me["id"], "group.msg", "group", gid, 0, "too_long")
                c.commit()
                return self._send_json(400, {"error": "内容过长（不超过 %d 字）" % MAX_TEXT, "code": "too_long"})
            cur = c.execute("INSERT INTO group_messages(group_id,sender_id,kind,content,created_at) VALUES(?,?,?,?,?)",
                            (gid, me["id"], "msg", content, iso()))
            mid = cur.lastrowid
            audit(c, me["id"], "group.msg", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True, "id": mid})

        # 方式 A 口径：个人令牌开放建群/邀请/发言/汇报，不开放改名、移除、邀请负责人、解散、退群等群管理动作；
        # token_forbidden 先于群主/停用等业务判断（群主与非群主令牌一律 403 token_forbidden）
        if action in ("rename", "remove", "invite-boss") and getattr(self, "_auth_via", "") == "token":
            audit(c, me["id"], "group." + action, "group", gid, 0, "token_forbidden")
            c.commit()
            return self._send_json(403, {"error": "个人令牌通道不开放群管理操作（改名/移除/解散/退群/邀请%s），请在本机网页端操作" % boss_label(), "code": "token_forbidden"})
        if action in ("invite", "remove", "rename", "invite-boss"):
            if mem["role"] != "owner":
                audit(c, me["id"], "group." + action, "group", gid, 0, "forbidden")
                c.commit()
                return self._send_json(403, {"error": "只有群主可以执行该操作", "code": "forbidden"})
            if g["status"] != "active":
                audit(c, me["id"], "group." + action, "group", gid, 0, "disabled")
                c.commit()
                return self._send_json(400, {"error": "该群聊已被停用，暂不能操作", "code": "group_disabled"})

        if action == "invite":
            ids = self._clean_member_ids(c, body.get("member_ids", []))
            added = []
            for uid in ids:
                if uid == me["id"]:
                    continue
                exists = group_member(c, gid, uid)
                if exists and exists["state"] == "active":
                    continue
                if exists:
                    c.execute("UPDATE group_members SET state='active', role='member', joined_at=? WHERE group_id=? AND user_id=?", (iso(), gid, uid))
                else:
                    c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (gid, uid, "member", "active", iso()))
                u = c.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()
                added.append(u["name"])
            if not added:
                audit(c, me["id"], "group.invite", "group", gid, 0, "no_new_members")
                c.commit()
                return self._send_json(400, {"error": "请选择要邀请的伙伴", "code": "no_new_members"})
            sys_msg(c, gid, "%s 邀请 %s 加入群聊" % (member_display_name(me), "、".join(added)))
            audit(c, me["id"], "group.invite", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True, "invited": added})

        if action == "invite-boss":
            bm = group_member(c, gid, "boss")
            if bm and bm["state"] == "active":
                audit(c, me["id"], "group.invite_boss", "group", gid, 0, "already_member")
                c.commit()
                return self._send_json(400, {"error": "%s已在群内" % boss_label()})
            if bm and bm["state"] == "invited":
                audit(c, me["id"], "group.invite_boss", "group", gid, 0, "already_invited")
                c.commit()
                return self._send_json(400, {"error": "已邀请%s，等待%s确认" % (boss_label(), boss_label())})
            if bm:
                c.execute("UPDATE group_members SET state='invited', joined_at=? WHERE group_id=? AND user_id='boss'", (iso(), gid))
            else:
                c.execute("INSERT INTO group_members VALUES(?,?,?,?,?)", (gid, "boss", "member", "invited", iso()))
            sys_msg(c, gid, "%s 邀请%s加入群聊，等待%s确认" % (me["name"], boss_label(), boss_label()))
            audit(c, me["id"], "group.invite_boss", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True})

        if action == "rename":
            raw_name = body.get("name", "")
            name = raw_name.strip() if isinstance(raw_name, str) else ""
            if not name or len(name) > 30:
                audit(c, me["id"], "group.rename", "group", gid, 0, "invalid_name")
                c.commit()
                return self._send_json(400, {"error": "请填写群名（1–30 字）"})
            old = g["name"]
            c.execute("UPDATE groups SET name=? WHERE id=?", (name, gid))
            sys_msg(c, gid, "%s 将群名「%s」改为「%s」" % (member_display_name(me), old, name))
            audit(c, me["id"], "group.rename", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True})

        if action == "remove":
            uid = str(body.get("user_id", "")).strip()
            if uid == me["id"]:
                audit(c, me["id"], "group.remove", "group", gid, 0, "remove_self")
                c.commit()
                return self._send_json(400, {"error": "群主不能移除自己"})
            target = group_member(c, gid, uid)
            if not uid or not target or target["state"] != "active":
                audit(c, me["id"], "group.remove", "group", gid, 0, "member_not_found")
                c.commit()
                return self._send_json(404, {"error": "该成员不在群内"})
            tname = c.execute("SELECT name, is_boss FROM users WHERE id=?", (uid,)).fetchone()
            c.execute("UPDATE group_members SET state='removed' WHERE group_id=? AND user_id=?", (gid, uid))
            sys_msg(c, gid, "%s 将 %s 移出群聊" % (member_display_name(me), member_display_name(tname) if tname else uid))
            audit(c, me["id"], "group.remove", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True})
        return self._send_json(404, {"error": "接口不存在"})

    def _group_respond(self, c, me, gid, body):
        """契约 v1.1：回应群聊邀请——按当前身份 me["id"] 处理（不写死负责人），仅被邀请本人可回应。"""
        if not safe_id(GROUP_RE, gid):
            return self._send_json(404, {"error": "群聊不存在", "code": "not_found"})
        g = c.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        if not g or g["status"] != "active":
            return self._send_json(404, {"error": "群聊不存在或已解散", "code": "not_found"})
        mem = group_member(c, gid, me["id"])
        state = mem["state"] if mem else ""
        accept = bool(body.get("accept"))
        if state == "active" and accept:
            # 幂等：群主邀请员工时已直接 active，本人令牌再次 respond accept → 成功不改库、不重复写系统消息
            return self._send_json(200, {"ok": True})
        if state != "invited":
            audit(c, me["id"], "group.respond", "group", gid, 0, "no_pending_invite")
            c.commit()
            return self._send_json(400, {"error": "没有待确认的邀请", "code": "no_pending_invite"})
        nm = member_display_name(me)
        if accept:
            c.execute("UPDATE group_members SET state='active', joined_at=? WHERE group_id=? AND user_id=?", (iso(), gid, me["id"]))
            sys_msg(c, gid, "%s已加入群聊" % nm)
            audit(c, me["id"], "group.accept", "group", gid, 1)
        else:
            c.execute("UPDATE group_members SET state='declined' WHERE group_id=? AND user_id=?", (gid, me["id"]))
            sys_msg(c, gid, "%s婉拒了加入邀请" % nm)
            audit(c, me["id"], "group.decline", "group", gid, 1)
        c.commit()
        return self._send_json(200, {"ok": True})

    def _group_leave(self, c, me, gid):
        ctx = self._group_member_ctx(c, me, gid, "leave")
        if not ctx:
            return
        g, mem = ctx
        # 方式 A 口径：个人令牌不开放退群等群管理动作（先于群主/停用等业务判断，群主与非群主令牌一律 token_forbidden）
        if getattr(self, "_auth_via", "") == "token":
            audit(c, me["id"], "group.leave", "group", gid, 0, "token_forbidden")
            c.commit()
            return self._send_json(403, {"error": "个人令牌通道不开放群管理操作（改名/移除/解散/退群/邀请%s），请在本机网页端操作" % boss_label(), "code": "token_forbidden"})
        if mem["role"] == "owner":
            return self._send_json(400, {"error": "群主不能退出群聊，可选择解散群聊"})
        if g["status"] != "active":
            audit(c, me["id"], "group.leave", "group", gid, 0, "disabled")
            c.commit()
            return self._send_json(400, {"error": "该群聊已停用，暂不能操作"})
        c.execute("UPDATE group_members SET state='left' WHERE group_id=? AND user_id=?", (gid, me["id"]))
        sys_msg(c, gid, "%s 退出了群聊" % member_display_name(me))
        audit(c, me["id"], "group.leave", "group", gid, 1)
        c.commit()
        return self._send_json(200, {"ok": True})

    def _group_dissolve(self, c, me, gid):
        ctx = self._group_member_ctx(c, me, gid, "dissolve")
        if not ctx:
            return
        g, mem = ctx
        # 方式 A 口径：个人令牌不开放解散群聊等群管理动作（先于群主判断，非群主令牌同样 token_forbidden）
        if getattr(self, "_auth_via", "") == "token":
            audit(c, me["id"], "group.dissolve", "group", gid, 0, "token_forbidden")
            c.commit()
            return self._send_json(403, {"error": "个人令牌通道不开放群管理操作（改名/移除/解散/退群/邀请%s），请在本机网页端操作" % boss_label(), "code": "token_forbidden"})
        if mem["role"] != "owner":
            audit(c, me["id"], "group.dissolve", "group", gid, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有群主可以解散群聊"})
        c.execute("UPDATE groups SET status='archived', archived_at=? WHERE id=?", (iso(), gid))
        audit(c, me["id"], "group.dissolve", "group", gid, 1)
        c.commit()
        return self._send_json(200, {"ok": True})

    # ---- 汇报卡 ----
    def _report_create(self, c, me, body):
        if me["is_boss"]:
            audit(c, me["id"], "report.send", "report", "", 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "%s账号不发送汇报卡" % boss_label(), "code": "forbidden"})
        gid = str(body.get("group_id", "")).strip()
        if not safe_id(GROUP_RE, gid):
            return self._send_json(400, {"error": "请选择来源群聊", "code": "invalid_params"})
        g = c.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        if not g or g["status"] == "archived":
            return self._send_json(404, {"error": "群聊不存在或已解散", "code": "not_found"})
        mem = group_member(c, gid, me["id"])
        if not mem or mem["state"] != "active":
            audit(c, me["id"], "report.send", "group", gid, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只有群成员可以向%s汇报" % boss_label(), "code": "forbidden"})
        if g["status"] != "active":
            return self._send_json(400, {"error": "该群聊已被停用，暂不能向%s汇报" % boss_label(), "code": "group_disabled"})
        conclusion = str(body.get("conclusion", "")).strip()
        decision = str(body.get("decision", "")).strip()
        next_step = str(body.get("next_step", "")).strip()
        if not conclusion:
            return self._send_json(400, {"error": "请先写清结论", "code": "conclusion_required"})
        for label, val in (("结论", conclusion), ("待%s决定" % boss_label(), decision), ("下一步", next_step)):
            if len(val) > 600:
                return self._send_json(400, {"error": "%s过长（不超过 600 字）" % label, "code": "too_long"})
        rid = "r" + uuid.uuid4().hex[:10]
        c.execute("INSERT INTO owner_reports(id,group_id,sender_id,conclusion,decision,next_step,created_at,read_at) VALUES(?,?,?,?,?,?,?,?)",
                  (rid, gid, me["id"], conclusion, decision, next_step, iso(), ""))
        sys_msg(c, gid, "%s 向%s发送了汇报卡" % (me["name"], boss_label()))
        audit(c, me["id"], "report.send", "report", rid, 1)
        c.commit()
        return self._send_json(200, {"id": rid})

    def _report_from_message(self, c, me, gid, mid):
        """群成员把群内一条发言标为「汇报」发给负责人；同一内容不重复推送。"""
        if me["is_boss"]:
            audit(c, me["id"], "report.mark", "group", safe_id(GROUP_RE, gid), 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "%s账号不发送汇报卡" % boss_label(), "code": "forbidden"})
        ctx = self._group_member_ctx(c, me, gid, "report.mark")
        if not ctx:
            return
        g, mem = ctx
        if g["status"] != "active":
            return self._send_json(400, {"error": "该群聊已被停用，暂不能向%s汇报" % boss_label(), "code": "group_disabled"})
        msg = c.execute("SELECT * FROM group_messages WHERE id=? AND group_id=?", (mid, gid)).fetchone()
        if not msg:
            return self._send_json(404, {"error": "消息不存在", "code": "not_found"})
        if msg["kind"] != "msg":
            return self._send_json(400, {"error": "系统消息不能标为汇报", "code": "not_reportable"})
        content = (msg["content"] or "").strip()
        dup = c.execute(
            "SELECT id FROM owner_reports WHERE group_id=? AND (msg_id=? OR conclusion=?)",
            (gid, str(mid), content[:600]),
        ).fetchone()
        if dup:
            return self._send_json(400, {"error": "这条内容已经汇报过%s，不重复推送" % boss_label(), "code": "already_reported"})
        conclusion = content if len(content) <= 600 else content[:597] + "…"
        rid = "r" + uuid.uuid4().hex[:10]
        c.execute(
            "INSERT INTO owner_reports(id,group_id,sender_id,conclusion,decision,next_step,created_at,read_at,msg_id,kind,source_author_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (rid, gid, me["id"], conclusion, "", "", iso(), "", str(mid), "msg_report", msg["sender_id"]),
        )
        sys_msg(c, gid, "%s 把群里的一条发言标为汇报，发给%s" % (me["name"], boss_label()))
        audit(c, me["id"], "report.mark", "report", rid, 1)
        c.commit()
        return self._send_json(200, {"ok": True, "id": rid})

    def _report_read(self, c, me, rid):
        if not me["is_boss"]:
            audit(c, me["id"], "report.read", "report", safe_id(REPORT_RE, rid), 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权限"})
        if not safe_id(REPORT_RE, rid):
            return self._send_json(404, {"error": "汇报卡不存在"})
        row = c.execute("SELECT * FROM owner_reports WHERE id=?", (rid,)).fetchone()
        if not row:
            return self._send_json(404, {"error": "汇报卡不存在"})
        if not row["read_at"]:
            c.execute("UPDATE owner_reports SET read_at=? WHERE id=?", (iso(), rid))
        audit(c, me["id"], "report.read", "report", rid, 1)
        c.commit()
        return self._send_json(200, {"ok": True})

    # ---- 群治理：查看某个群的群聊记录（治理员专用，查看留痕） ----
    def _gov_group_messages(self, c, me, gid):
        if not safe_id(GROUP_RE, gid):
            audit(c, me["id"], "governance.view_messages", "group", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "群聊不存在"})
        g = c.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        if not g:
            audit(c, me["id"], "governance.view_messages", "group", gid, 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "群聊不存在"})
        um = users_map(c)
        owner = um.get(g["owner_id"])
        members = []
        for r in c.execute(
            "SELECT u.*, gm.role AS m_role FROM group_members gm JOIN users u ON u.id=gm.user_id "
            "WHERE gm.group_id=? AND gm.state='active' ORDER BY (gm.role='owner') DESC, gm.rowid", (gid,)
        ).fetchall():
            m = user_public(r)
            m["member_role"] = r["m_role"]
            members.append(m)
        reported_ids = set(str(x["msg_id"]) for x in c.execute(
            "SELECT msg_id FROM owner_reports WHERE group_id=? AND msg_id!=''", (gid,)).fetchall())
        msgs = []
        for r in c.execute("SELECT * FROM group_messages WHERE group_id=? ORDER BY id ASC", (gid,)).fetchall():
            sender = um.get(r["sender_id"])
            msgs.append({
                "id": r["id"], "sender_id": r["sender_id"], "kind": r["kind"], "content": r["content"],
                "created_at": r["created_at"],
                "sender_name": member_display_name(sender) if sender else "", "sender_alias": sender["alias"] if sender else "",
                "sender_role": sender["role"] if sender else "", "sender_color": sender["color"] if sender else "",
                "reported": str(r["id"]) in reported_ids,
            })
        audit(c, me["id"], "governance.view_messages", "group", gid, 1)
        c.commit()
        return self._send_json(200, {
            "group": {"id": g["id"], "name": g["name"], "purpose": g["purpose"], "status": g["status"],
                      "owner_name": member_display_name(owner) if owner else "", "created_at": g["created_at"],
                      "disabled_note": g["disabled_note"], "archived_at": g["archived_at"]},
            "members": members, "messages": msgs, "readonly": True,
        })

    # ---- 群治理 ----
    def _gov_action(self, c, me, gid, action, body):
        if not is_governor(me):
            audit(c, me["id"], "governance." + action, "group", safe_id(GROUP_RE, gid), 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权限：仅群聊治理负责人可操作"})
        if not safe_id(GROUP_RE, gid):
            audit(c, me["id"], "governance." + action, "group", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "群聊不存在"})
        g = c.execute("SELECT * FROM groups WHERE id=?", (gid,)).fetchone()
        if not g:
            audit(c, me["id"], "governance." + action, "group", gid, 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "群聊不存在"})
        if action == "disable":
            if g["status"] == "archived":
                return self._send_json(400, {"error": "已归档的群聊不能停用"})
            note = str(body.get("note", "")).strip()[:100]
            c.execute("UPDATE groups SET status='disabled', disabled_at=?, disabled_by=?, disabled_note=? WHERE id=?",
                      (iso(), me["id"], note, gid))
            sys_msg(c, gid, "%s（群治理）已停用该群聊%s" % (me["name"], ("：" + note) if note else "，待整改"))
            audit(c, me["id"], "governance.disable", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True})
        if action == "restore":
            if g["status"] != "disabled":
                return self._send_json(400, {"error": "该群聊当前不是停用状态"})
            c.execute("UPDATE groups SET status='active', disabled_at='', disabled_by='', disabled_note='' WHERE id=?", (gid,))
            sys_msg(c, gid, "%s（群治理）已恢复该群聊正常使用" % me["name"])
            audit(c, me["id"], "governance.restore", "group", gid, 1)
            c.commit()
            return self._send_json(200, {"ok": True})
        return self._send_json(404, {"error": "接口不存在"})

    # ---------------- MCP 个人令牌与工具 ----------------
    def _mcp_auth(self, c):
        h = self.headers.get("Authorization", "")
        if not h.startswith("Bearer "):
            audit(c, "anonymous", "mcp.auth", "mcp", "", 0, "missing_token")
            c.commit()
            return None, None
        raw = h[7:].strip()
        if not raw:
            audit(c, "anonymous", "mcp.auth", "mcp", "", 0, "missing_token")
            c.commit()
            return None, None
        th = hash_mcp_token(raw)
        row = c.execute("SELECT * FROM mcp_tokens WHERE token_hash=?", (th,)).fetchone()
        if not row:
            audit(c, "anonymous", "mcp.auth", "mcp", "", 0, "invalid_token")
            c.commit()
            return None, None
        if row["revoked_at"]:
            audit(c, row["user_id"], "mcp.auth", "mcp_token", row["token_id"], 0, "revoked")
            c.commit()
            return None, None
        u = c.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
        if not u:
            audit(c, "anonymous", "mcp.auth", "mcp_token", row["token_id"], 0, "user_not_found")
            c.commit()
            return None, None
        ts = iso()
        if not row["bound_at"]:
            c.execute("UPDATE mcp_tokens SET bound_at=?, last_used_at=? WHERE token_id=?", (ts, ts, row["token_id"]))
        else:
            c.execute("UPDATE mcp_tokens SET last_used_at=? WHERE token_id=?", (ts, row["token_id"]))
        c.commit()
        row = c.execute("SELECT * FROM mcp_tokens WHERE token_id=?", (row["token_id"],)).fetchone()
        return row, u

    def _handle_mcp_tool(self, path, body):
        m = re.match(r"^/api/mcp/tools/([A-Za-z0-9_]+)$", path)
        name = m.group(1) if m else ""
        with LOCK:
            c = conn()
            try:
                token_row, me = self._mcp_auth(c)
                if not token_row or not me:
                    body401 = {"error": "MCP 令牌无效或已撤销"}
                    if hr_m23 is not None and hr_m23.is_tool(name):
                        body401["code"] = "auth.required"
                    return self._send_json(401, body401)
                if not name or name not in MCP_TOOL_PARAMS:
                    safe_name = name if re.fullmatch(r"[A-Za-z0-9_]{1,40}", name or "") else ""
                    audit(c, me["id"], "mcp.tool", "mcp_tool", safe_name, 0, "unknown_tool")
                    c.commit()
                    return self._send_json(404, {"error": "工具不存在"})
                allowed = MCP_TOOL_PARAMS[name]
                unknown = sorted(set(body.keys()) - set(allowed))
                if unknown:
                    action = MCP_TOOL_ACTIONS.get(name, "mcp.read")
                    bad_code = "unknown_field" if (hr_m23 is not None and hr_m23.is_tool(name)) else "invalid_params"
                    audit(c, me["id"], action, "mcp_tool", name, 0, "channel=mcp;" + bad_code)
                    c.commit()
                    return self._send_json(400, {"error": "包含不允许的参数", "code": bad_code})
                return self._dispatch_mcp_tool(c, token_row, me, name, body)
            finally:
                c.close()

    def _dispatch_mcp_tool(self, c, token_row, me, name, body):
        code, obj = self._mcp_call(c, token_row, me, name, body)
        return self._send_json(code, obj)

    def _mcp_call(self, c, token_row, me, name, body):
        def reject(action, target_type, target_id, reason, status, message):
            audit(c, me["id"], action, target_type, target_id, 0, "channel=mcp;" + reason)
            c.commit()
            return (status, {"error": message})

        if hr_m23 is not None and hr_m23.is_tool(name):
            _AUDIT_TOOL_CTX.tool = name
            try:
                return hr_m23.mcp_call(c, me, name, body)
            finally:
                _AUDIT_TOOL_CTX.tool = ""

        if name == "office_me":
            st = c.execute("SELECT * FROM status WHERE user_id=?", (me["id"],)).fetchone()
            info = {
                "user": user_public(me),
                "user_id": me["id"],
                "name": member_display_name(me),
                "alias": me["alias"],
                "role": me["role"],
                "dept": me["dept"],
                "desk_id": desk_id_for(me["id"]),
                "avatar_url": avatar_url_for(me["id"]),
                "binding": {
                    "token_id": token_row["token_id"],
                    "bound_at": token_row["bound_at"] or "",
                    "last_used_at": token_row["last_used_at"] or "",
                    "active": True,
                },
                "status": status_info(st),
                "available_tools": mcp_available_tools(me),
            }
            audit(c, me["id"], "mcp.read", "mcp", me["id"], 1, "channel=mcp;tool=office_me")
            c.commit()
            return (200, info)

        if name == "office_set_status":
            if me["is_boss"]:
                return reject("status.set", "status", me["id"], "forbidden", 403, "%s令牌无写权限" % boss_label())
            val = body.get("value")
            if not isinstance(val, str) or val not in ("工作中", "休息", "离开"):
                return reject("status.set", "status", me["id"], "invalid_value", 400, "状态只能是 工作中、休息 或 离开")
            c.execute(
                "INSERT INTO status VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
                "value=excluded.value,source=excluded.source,updated_at=excluded.updated_at",
                (me["id"], val, MCP_SOURCE, iso()),
            )
            audit(c, me["id"], "status.set", "status", me["id"], 1, "channel=mcp")
            c.commit()
            st = c.execute("SELECT * FROM status WHERE user_id=?", (me["id"],)).fetchone()
            return (200, {"status": status_info(st)})

        if name == "office_get_daily":
            d = None if me["is_boss"] else c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today_day())).fetchone()
            audit(c, me["id"], "mcp.read", "daily", me["id"], 1, "channel=mcp;tool=office_get_daily")
            c.commit()
            return (200, {"daily": dict(d) if d else None})

        if name == "office_save_daily":
            if me["is_boss"]:
                return reject("daily.draft", "daily", me["id"], "forbidden", 403, "%s账号不填写日报" % boss_label())
            done = body.get("done")
            if not isinstance(done, str) or not done.strip():
                return reject("daily.draft", "daily", me["id"], "done_required", 400, "请填写 done")
            done = done.strip()
            if len(done) > MCP_MAX_TEXT:
                return reject("daily.draft", "daily", me["id"], "too_long", 400, "内容过长")
            block = body.get("block", "")
            nxt = body.get("next", "")
            if not isinstance(block, str) or not isinstance(nxt, str):
                return reject("daily.draft", "daily", me["id"], "invalid_value", 400, "block 和 next 必须是文本")
            block = block.strip()
            nxt = nxt.strip()
            if len(block) > MCP_MAX_TEXT or len(nxt) > MCP_MAX_TEXT:
                return reject("daily.draft", "daily", me["id"], "too_long", 400, "内容过长")
            today = today_day()
            existing = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today)).fetchone()
            if existing and existing["state"] == "submitted":
                return reject("daily.draft", "daily", me["id"], "already_submitted", 409, "日报已确认提交，不能覆盖草稿")
            c.execute(
                "INSERT INTO daily(user_id,day,done,block,next,state,updated_at,source) VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(user_id,day) DO UPDATE SET done=excluded.done,block=excluded.block,next=excluded.next,"
                "state='draft',updated_at=excluded.updated_at,source=excluded.source",
                (me["id"], today, done, block, nxt, "draft", iso(), MCP_SOURCE),
            )
            audit(c, me["id"], "daily.draft", "daily", me["id"], 1, "channel=mcp")
            c.commit()
            d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today)).fetchone()
            return (200, {"daily": dict(d)})

        if name == "office_confirm_daily":
            if me["is_boss"]:
                return reject("daily.submit", "daily", me["id"], "forbidden", 403, "%s账号不填写日报" % boss_label())
            if body.get("confirm") is not True:
                return reject("daily.submit", "daily", me["id"], "confirm_required", 400, "必须由本人显式传入 confirm: true 才能提交日报")
            today = today_day()
            d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today)).fetchone()
            if not d:
                return reject("daily.submit", "daily", me["id"], "no_draft", 400, "没有可确认提交的日报草稿")
            if d["state"] == "submitted":
                return reject("daily.submit", "daily", me["id"], "already_submitted", 409, "日报已经确认提交")
            c.execute("UPDATE daily SET state='submitted', updated_at=?, source=? WHERE user_id=? AND day=?", (iso(), MCP_SOURCE, me["id"], today))
            audit(c, me["id"], "daily.submit", "daily", me["id"], 1, "channel=mcp")
            c.commit()
            d = c.execute("SELECT * FROM daily WHERE user_id=? AND day=?", (me["id"], today)).fetchone()
            return (200, {"daily": dict(d)})

        if name == "office_list_ideas":
            rows = c.execute("SELECT * FROM ideas WHERE author_id=? ORDER BY updated_at DESC", (me["id"],)).fetchall()
            audit(c, me["id"], "mcp.read", "idea", me["id"], 1, "channel=mcp;tool=office_list_ideas")
            c.commit()
            return (200, {"ideas": [dict(r) for r in rows]})

        if name == "office_submit_idea":
            if me["is_boss"]:
                return reject("idea.submit", "ideas", me["id"], "forbidden", 403, "%s账号只读" % boss_label())
            text_val = body.get("text")
            if not isinstance(text_val, str) or not text_val.strip():
                return reject("idea.submit", "idea", "", "text_required", 400, "请填写 text")
            text_val = text_val.strip()
            if len(text_val) > MCP_MAX_TEXT:
                return reject("idea.submit", "idea", "", "too_long", 400, "内容过长")
            vis = body.get("visibility")
            if vis not in ("wang", "self"):
                return reject("idea.submit", "idea", "", "visibility_required", 400, "必须明确选择 visibility：wang 或 self")
            iid = "i" + uuid.uuid4().hex[:10]
            ts = iso()
            c.execute("INSERT INTO ideas VALUES(?,?,?,?,?,?,?)", (iid, me["id"], text_val, vis, "submitted", ts, ts))
            audit(c, me["id"], "idea.submit", "idea", iid, 1, "channel=mcp")
            c.commit()
            return (200, {"id": iid, "visibility": vis, "state": "submitted", "created_at": ts, "updated_at": ts})

        # ---------------- R-313 方式 A：收件箱/群聊/群汇报 11 个伙伴自助工具 ----------------
        # 口径：docs/技术/20261217-R-313-MCP工具口径一页清单-20261217.md
        # 1:1 复用既有 _pm_*/_group_*/_report_* 处理函数（同一权限矩阵、同一返回体、同一审计 action）。
        def reject_t(action, target_type, target_id, reason, status, message):
            audit(c, me["id"], action, target_type, target_id, 0, "channel=mcp;tool=%s;%s" % (name, reason))
            c.commit()
            return (status, {"error": message, "code": reason})

        def call_existing(fn, *args):
            """捕获既有 HTTP 处理函数 _send_json 的 (code, obj)；audit 自动带 channel=mcp;tool=<name>。"""
            box = {}
            orig_send = self._send_json

            def _cap(code, obj):
                box["code"] = code
                box["obj"] = obj
                return None

            self._send_json = _cap
            _AUDIT_TOOL_CTX.tool = name
            try:
                fn(*args)
            finally:
                _AUDIT_TOOL_CTX.tool = ""
                self._send_json = orig_send
            if "code" not in box:
                return (500, {"error": "内部错误", "code": "internal_error"})
            return (box["code"], box["obj"])

        # 冻结契约 v1.1＋技术负责人 10:40 口径（方案 A）：私聊 3 工具带可选 emp_id——员工省略=本人、传他人 403 forbidden；
        # 负责人令牌必传 emp_id（缺 400 emp_id_required，查无此人 404）；5 个群工具用 gid；汇报卡用 group_id
        def resolve_pm_emp_id(action):
            raw = body.get("emp_id", None)
            if raw is not None and not isinstance(raw, str):
                return None, reject_t(action, "pm", "", "invalid_params", 400, "emp_id 必须是字符串")
            emp = (raw or "").strip()
            if me["is_boss"]:
                if not emp:
                    return None, reject_t(action, "pm", "", "emp_id_required", 400, "%s令牌必须传入 emp_id" % boss_label())
                return emp, None
            if emp and emp != me["id"]:
                return None, reject_t(action, "pm", emp[:64], "forbidden", 403, "无权访问该会话")
            return me["id"], None

        if name == "office_list_pm":
            emp_id, err = resolve_pm_emp_id("pm.read")
            if err:
                return err
            return call_existing(self._pm_get, c, me, emp_id)

        if name == "office_send_pm":
            emp_id, err = resolve_pm_emp_id("pm.send")
            if err:
                return err
            content = body.get("content")
            if not isinstance(content, str) or not content.strip():
                return reject_t("pm.send", "pm", emp_id, "content_required", 400, "请先写点内容")
            if len(content.strip()) > MAX_TEXT:
                return reject_t("pm.send", "pm", emp_id, "too_long", 400, "内容过长（不超过 %d 字）" % MAX_TEXT)
            return call_existing(self._pm_send, c, me, emp_id, {"content": content})

        if name == "office_mark_pm_read":
            emp_id, err = resolve_pm_emp_id("pm.read")
            if err:
                return err
            return call_existing(self._pm_read, c, me, emp_id)

        if name == "office_list_groups":
            return call_existing(self._groups_list, c, me)

        if name == "office_get_group":
            gid = body.get("gid")
            if not isinstance(gid, str) or not gid.strip():
                return reject_t("group.read", "group", "", "invalid_params", 400, "缺少 gid")
            return call_existing(self._group_get, c, me, gid.strip())

        if name == "office_create_group":
            mids = body.get("member_ids", [])
            if mids is not None and not isinstance(mids, list):
                return reject_t("group.create", "group", "", "invalid_params", 400, "member_ids 必须是字符串数组")
            payload = {"name": body.get("name"), "purpose": body.get("purpose"), "member_ids": mids or []}
            rcode, robj = call_existing(self._group_create, c, me, payload)
            if rcode >= 400 and isinstance(robj, dict) and "code" not in robj:
                # 既有 HTTP 错误体结构保持 {"error"} 不变（R-334 响应结构门禁），MCP 侧补稳定 code
                msg = str(robj.get("error") or "")
                if "群名" in msg:
                    robj["code"] = "invalid_name"
                elif "用途" in msg:
                    robj["code"] = "invalid_purpose"
                elif "建群时不自动邀请" in msg:
                    robj["code"] = "boss_in_members"
            return rcode, robj

        if name == "office_invite_group":
            gid = body.get("gid")
            if not isinstance(gid, str) or not gid.strip():
                return reject_t("group.invite", "group", "", "invalid_params", 400, "缺少 gid")
            mids = body.get("member_ids")
            if not isinstance(mids, list):
                return reject_t("group.invite", "group", safe_id(GROUP_RE, gid.strip()), "invalid_params", 400, "member_ids 必须是字符串数组")
            return call_existing(self._group_action, c, me, gid.strip(), "invite", {"member_ids": mids})

        if name == "office_respond_group_invite":
            gid = body.get("gid")
            if not isinstance(gid, str) or not gid.strip():
                return reject_t("group.respond", "group", "", "invalid_params", 400, "缺少 gid")
            accept = body.get("accept")
            if type(accept) is not bool:
                return reject_t("group.respond", "group", safe_id(GROUP_RE, gid.strip()), "invalid_params", 400, "accept 必须是布尔值 true 或 false")
            return call_existing(self._group_respond, c, me, gid.strip(), {"accept": accept})

        if name == "office_send_group_message":
            gid = body.get("gid")
            if not isinstance(gid, str) or not gid.strip():
                return reject_t("group.msg", "group", "", "invalid_params", 400, "缺少 gid")
            content = body.get("content")
            if not isinstance(content, str) or not content.strip():
                return reject_t("group.msg", "group", safe_id(GROUP_RE, gid.strip()), "empty", 400, "请先写点内容")
            if len(content.strip()) > MAX_TEXT:
                return reject_t("group.msg", "group", safe_id(GROUP_RE, gid.strip()), "too_long", 400, "内容过长（不超过 %d 字）" % MAX_TEXT)
            return call_existing(self._group_action, c, me, gid.strip(), "messages", {"content": content})

        if name == "office_report_group_message":
            gid = body.get("gid")
            if not isinstance(gid, str) or not gid.strip():
                return reject_t("report.mark", "group", "", "invalid_params", 400, "缺少 gid")
            mid = body.get("message_id")
            if type(mid) is not int or mid <= 0:
                return reject_t("report.mark", "group", safe_id(GROUP_RE, gid.strip()), "invalid_params", 400, "message_id 必须为正整数")
            return call_existing(self._report_from_message, c, me, gid.strip(), mid)

        if name == "office_submit_report":
            gid = body.get("group_id")
            if not isinstance(gid, str) or not gid.strip():
                return reject_t("report.send", "group", "", "invalid_params", 400, "缺少 group_id")
            conclusion = body.get("conclusion")
            if not isinstance(conclusion, str) or not conclusion.strip():
                return reject_t("report.send", "group", safe_id(GROUP_RE, gid.strip()), "conclusion_required", 400, "请先写清结论")
            decision = body.get("decision", "")
            next_step = body.get("next_step", "")
            if not isinstance(decision, str) or not isinstance(next_step, str):
                return reject_t("report.send", "group", safe_id(GROUP_RE, gid.strip()), "invalid_params", 400, "decision/next_step 必须是文本")
            return call_existing(self._report_create, c, me, {"group_id": gid.strip(), "conclusion": conclusion,
                                                               "decision": decision, "next_step": next_step})

        return reject("mcp.tool", "mcp_tool", name, "unknown_tool", 404, "工具不存在")


    # ---------------- R-309 平台本机 HTTP MCP 端点（POST /mcp） ----------------
    def _handle_mcp_http(self):
        body = self._read_json()
        req_id = body.get("id", None) if isinstance(body, dict) else None
        method = body.get("method", "") if isinstance(body, dict) else ""
        params = body.get("params") if isinstance(body, dict) and isinstance(body.get("params"), dict) else {}

        def respond(obj, code=200):
            accept = self.headers.get("Accept") or ""
            if "text/event-stream" in accept and "application/json" not in accept:
                data = ("event: message\ndata: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self._send_json(code, obj)

        def rpc_result(result):
            return {"jsonrpc": "2.0", "id": req_id, "result": result}

        def rpc_error(code, message):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

        if not isinstance(body, dict) or not body or not method:
            return respond(rpc_error(-32700, "Parse error"), 400)
        with LOCK:
            c = conn()
            try:
                token_row, me = self._mcp_auth(c)
                if not token_row or not me:
                    return respond({"error": "MCP 令牌无效或已撤销"}, 401)
                if method == "initialize":
                    if req_id is None:
                        return respond({}, 202)
                    return respond(rpc_result({
                        "protocolVersion": str(params.get("protocolVersion") or "2025-03-26"),
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "opc-office-local", "version": APP_VERSION},
                    }))
                if isinstance(method, str) and method.startswith("notifications/"):
                    return respond({}, 202)
                if req_id is None:
                    return respond({}, 202)
                if method == "ping":
                    return respond(rpc_result({}))
                if method == "tools/list":
                    # R-313：按令牌身份返回可用工具（员工 18 个 / 负责人 12 个，与 office_me.available_tools 一致）
                    avail = set(mcp_available_tools(me))
                    defs = mcp_tool_defs()
                    return respond(rpc_result({"tools": [d for d in defs if d["name"] in avail]}))
                if method == "tools/call":
                    name = params.get("name")
                    args = params.get("arguments")
                    if args is None:
                        args = {}
                    if not isinstance(name, str) or not isinstance(args, dict):
                        return respond(rpc_result({"content": [{"type": "text", "text": json.dumps({"error": "参数不合法"}, ensure_ascii=False)}], "isError": True}))
                    if name not in MCP_TOOL_PARAMS:
                        safe_name = name if re.fullmatch(r"[A-Za-z0-9_]{1,40}", name) else ""
                        audit(c, me["id"], "mcp.tool", "mcp_tool", safe_name, 0, "unknown_tool")
                        c.commit()
                        return respond(rpc_result({"content": [{"type": "text", "text": json.dumps({"error": "工具不存在"}, ensure_ascii=False)}], "isError": True}))
                    allowed = MCP_TOOL_PARAMS[name]
                    unknown = sorted(set(args.keys()) - set(allowed))
                    if unknown:
                        action = MCP_TOOL_ACTIONS.get(name, "mcp.read")
                        bad_code = "unknown_field" if (hr_m23 is not None and hr_m23.is_tool(name)) else "invalid_params"
                        audit(c, me["id"], action, "mcp_tool", name, 0, "channel=mcp;" + bad_code)
                        c.commit()
                        return respond(rpc_result({"content": [{"type": "text", "text": json.dumps({"error": "包含不允许的参数", "code": bad_code}, ensure_ascii=False)}], "isError": True}))
                    code, obj = self._mcp_call(c, token_row, me, name, args)
                    text = json.dumps(obj, ensure_ascii=False)
                    return respond(rpc_result({"content": [{"type": "text", "text": text}], "isError": code >= 400}))
                return respond(rpc_error(-32601, "Method not found"))
            finally:
                c.close()

    def _revoke_mcp_binding(self, c, me, token_id):
        if not re.fullmatch(r"mt_[0-9a-f]{6,32}", token_id or ""):
            audit(c, me["id"], "mcp.token.revoke", "mcp_token", "", 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "绑定不存在"})
        row = c.execute("SELECT * FROM mcp_tokens WHERE token_id=?", (token_id,)).fetchone()
        if not row:
            audit(c, me["id"], "mcp.token.revoke", "mcp_token", token_id, 0, "not_found")
            c.commit()
            return self._send_json(404, {"error": "绑定不存在"})
        if not (me["id"] == row["user_id"] or is_governor(me) or me["is_boss"]):
            audit(c, me["id"], "mcp.token.revoke", "mcp_token", token_id, 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "只能撤销本人令牌"})
        if row["revoked_at"]:
            audit(c, me["id"], "mcp.token.revoke", "mcp_token", token_id, 1, "already_revoked")
            c.commit()
            return self._send_json(200, {"ok": True, "token_id": token_id, "revoked_at": row["revoked_at"]})
        ts = iso()
        c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by=? WHERE token_id=?", (ts, me["id"], token_id))
        audit(c, me["id"], "mcp.token.revoke", "mcp_token", token_id, 1, "channel=web")
        c.commit()
        return self._send_json(200, {"ok": True, "token_id": token_id, "revoked_at": ts})

    # ---------------- PATCH / DELETE（沿用 v0.2 的想法栏能力） ----------------
    def _api_patch(self, path):
        body = self._read_json()
        tok, me = self._auth()
        if not me:
            return self._deny_anon(path)
        if getattr(self, "_auth_via", "") == "token":
            return self._deny_token_path(me)
        m_hr_patch = re.match(r"^/api/hr/members/([^/]+)$", path)
        if m_hr_patch:
            with LOCK:
                c = conn()
                try:
                    return self._hr_member_update(c, me, unquote(m_hr_patch.group(1)), body)
                finally:
                    c.close()
        m_md_patch = re.match(r"^/api/member-dicts/(depts|roles)/([^/]+)$", path)
        if m_md_patch:
            with LOCK:
                c = conn()
                try:
                    if m_md_patch.group(1) == "depts":
                        return self._member_dict_dept_rename(c, me, unquote(m_md_patch.group(2)), body)
                    return self._member_dict_role_rename(c, me, unquote(m_md_patch.group(2)), body)
                finally:
                    c.close()
        if not path.startswith("/api/ideas/"):
            return self._send_json(404, {"error": "接口不存在"})
        iid = path.split("/")[-1]
        with LOCK:
            c = conn()
            try:
                row = c.execute("SELECT * FROM ideas WHERE id=?", (iid,)).fetchone()
                if not row:
                    return self._send_json(404, {"error": "记录不存在"})
                if me["is_boss"] or row["author_id"] != me["id"]:
                    audit(c, me["id"], "idea.share", "idea", safe_id(IDEA_RE, iid), 0, "forbidden")
                    c.commit()
                    return self._send_json(403, {"error": "无权操作该记录"})
                vis = str(body.get("visibility", ""))
                if vis not in ("wang", "self"):
                    return self._send_json(400, {"error": "可见范围不合法"})
                if row["state"] == "draft":
                    if bool(body.get("submit")):
                        c.execute("UPDATE ideas SET state='submitted', visibility=?, updated_at=? WHERE id=?", (vis, iso(), iid))
                        audit(c, me["id"], "idea.submit", "idea", iid, 1)
                else:
                    c.execute("UPDATE ideas SET visibility=?, updated_at=? WHERE id=?", (vis, iso(), iid))
                    audit(c, me["id"], "idea.share", "idea", iid, 1)
                c.commit()
                return self._send_json(200, {"ok": True})
            finally:
                c.close()

    def _owner_idea_action(self, c, me, iid, action):
        row = c.execute("SELECT * FROM ideas WHERE id=?", (iid,)).fetchone()
        if not row:
            return self._send_json(404, {"error": "记录不存在"})
        if me["is_boss"] or row["author_id"] != me["id"]:
            audit(c, me["id"], "idea." + action, "idea", safe_id(IDEA_RE, iid), 0, "forbidden")
            c.commit()
            return self._send_json(403, {"error": "无权操作该记录"})
        c.execute("UPDATE ideas SET state='draft', visibility='self', updated_at=? WHERE id=?", (iso(), iid))
        audit(c, me["id"], "idea.withdraw", "idea", iid, 1)
        c.commit()
        return self._send_json(200, {"ok": True})

    def _api_delete(self, path):
        tok, me = self._auth()
        if not me:
            return self._deny_anon(path)
        if getattr(self, "_auth_via", "") == "token":
            return self._deny_token_path(me)
        m_hr_av_del = re.match(r"^/api/hr/members/([^/]+)/avatar$", path)
        if m_hr_av_del:
            with LOCK:
                c = conn()
                try:
                    return self._hr_member_avatar_clear(c, me, unquote(m_hr_av_del.group(1)))
                finally:
                    c.close()
        m_md_del = re.match(r"^/api/member-dicts/(depts|roles)/([^/]+)$", path)
        if m_md_del:
            with LOCK:
                c = conn()
                try:
                    if m_md_del.group(1) == "depts":
                        return self._member_dict_dept_delete(c, me, unquote(m_md_del.group(2)))
                    return self._member_dict_role_delete(c, me, unquote(m_md_del.group(2)))
                finally:
                    c.close()
        if not path.startswith("/api/ideas/"):
            return self._send_json(404, {"error": "接口不存在"})
        iid = path.split("/")[-1]
        with LOCK:
            c = conn()
            try:
                row = c.execute("SELECT * FROM ideas WHERE id=?", (iid,)).fetchone()
                if not row:
                    return self._send_json(404, {"error": "记录不存在"})
                if me["is_boss"] or row["author_id"] != me["id"]:
                    audit(c, me["id"], "idea.delete", "idea", safe_id(IDEA_RE, iid), 0, "forbidden")
                    c.commit()
                    return self._send_json(403, {"error": "无权操作该记录"})
                if row["state"] != "draft":
                    return self._send_json(400, {"error": "已提交的想法请用撤回"})
                c.execute("DELETE FROM ideas WHERE id=?", (iid,))
                audit(c, me["id"], "idea.delete", "idea", iid, 1)
                c.commit()
                return self._send_json(200, {"ok": True})
            finally:
                c.close()


def _neg_ts(ts):
    """把 ISO 时间转成可排序的负数（空值排最后）。"""
    if not ts:
        return 0
    try:
        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return -dt.timestamp()
    except Exception:
        return 0


# ---------------- R-332 系统状态与备份卡（GET /api/system/status、POST /api/backup） ----------------
SERVER_STARTED_AT = datetime.now(timezone.utc)


def _backup_dir_path():
    return os.path.join(os.path.dirname(DB_PATH), "backups")


def _backup_stem_name():
    return os.path.splitext(os.path.basename(DB_PATH))[0]


def _auto_backup_rx(stem):
    return re.compile(r"^%s-\d{8}-\d{6}(-\d+)?\.db$" % re.escape(stem))


def _manual_backup_rx(stem):
    return re.compile(r"^%s-manual-\d{8}-\d{6}(-\d+)?\.db$" % re.escape(stem))


def _list_db_backups():
    """返回 (auto, manual)：[(name, fullpath, mtime_epoch)]，严格匹配本库 stem；手动备份不参与自动轮转。"""
    bdir = _backup_dir_path()
    stem = _backup_stem_name()
    auto_rx, manual_rx = _auto_backup_rx(stem), _manual_backup_rx(stem)
    auto, manual = [], []
    if os.path.isdir(bdir):
        try:
            names = os.listdir(bdir)
        except OSError:
            names = []
        for nm in names:
            fp = os.path.join(bdir, nm)
            if not os.path.isfile(fp):
                continue
            try:
                mt = os.stat(fp).st_mtime
            except OSError:
                continue
            if manual_rx.match(nm):
                manual.append((nm, fp, mt))
            elif auto_rx.match(nm):
                auto.append((nm, fp, mt))
    auto.sort(key=lambda x: (x[2], x[0]))
    manual.sort(key=lambda x: (x[2], x[0]))
    return auto, manual


def _sqlite_online_backup(dst_path):
    """sqlite3 在线 backup API：只读源连接 → 同目录 .tmp → os.replace；不拷运行库、不停服。"""
    tmp = dst_path + ".tmp"
    src = None
    dcon = None
    try:
        src = sqlite3.connect("file:%s?mode=ro" % DB_PATH.replace("\\", "/"), uri=True)
        dcon = sqlite3.connect(tmp)
        src.backup(dcon)
    except Exception:
        try:
            if dcon is not None:
                dcon.close()
        except Exception:
            pass
        dcon = None
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise
    finally:
        try:
            if dcon is not None:
                dcon.close()
        except Exception:
            pass
        try:
            if src is not None:
                src.close()
        except Exception:
            pass
    os.replace(tmp, dst_path)


def _backup_db_file(manual=False):
    """备份当前库到 backups/，返回 (file_name, size_bytes, created_iso)。调用方需持 LOCK。"""
    bdir = _backup_dir_path()
    os.makedirs(bdir, exist_ok=True)
    stem = _backup_stem_name()
    base = datetime.now()
    n = 0
    while True:
        dt = base + timedelta(seconds=n)
        ts = dt.strftime("%Y%m%d-%H%M%S")
        name = ("%s-manual-%s.db" % (stem, ts)) if manual else ("%s-%s.db" % (stem, ts))
        dst = os.path.join(bdir, name)
        if not os.path.exists(dst):
            break
        n += 1
    _sqlite_online_backup(dst)
    size = os.path.getsize(dst)
    return name, size, iso(now_utc())


def _prune_auto_backups(keep=7):
    """只对自动备份轮转：保留最近 keep 份，旧自动备份删除；手动备份不参与、永不自动删除。"""
    auto, _manual = _list_db_backups()
    if len(auto) > keep:
        for _nm, fp, _mt in auto[:-keep]:
            try:
                os.remove(fp)
            except OSError:
                pass


def _iso_from_mtime(mt):
    try:
        return iso(datetime.fromtimestamp(mt, tz=timezone.utc))
    except Exception:
        return None


def _backup_db_on_start():
    """启动前本机备份（仅正式模式）：sqlite3 在线 backup API 备份到同目录 backups/，自动备份保留最近 7 份（手动备份不参与轮转）；失败不阻塞启动。"""
    if OFFICE_DEMO_SEED:
        return
    try:
        if not (os.path.isfile(DB_PATH) and os.path.getsize(DB_PATH) > 0):
            return
        with LOCK:
            _backup_db_file(manual=False)
            _prune_auto_backups(7)
    except Exception:
        pass

def _start_cindy_read_worker():
    """R-336：后台水位增量同步只读工作内容（不阻塞 HTTP 请求链路；cindy_read 模块存在时启用）。"""
    global _CINDY_READ_THREAD_STARTED
    mod = _cindy_read_module()
    if mod is None or not hasattr(mod, "sync_once") or _CINDY_READ_THREAD_STARTED:
        return
    _CINDY_READ_THREAD_STARTED = True
    try:
        interval = max(5, int(_env_first("OFFICE_CINDY_SYNC_INTERVAL") or "60"))
    except ValueError:
        interval = 60

    def _loop():
        while True:
            try:
                _cpath, _csrc = _resolve_cindy_db()
                with LOCK:
                    c = conn()
                    try:
                        if hasattr(mod, "ensure_tables"):
                            mod.ensure_tables(c)
                        mod.sync_once(c, force=False, cindy_path=(_cpath or None))
                    finally:
                        c.close()
            except Exception:
                pass
            time.sleep(interval)

    threading.Thread(target=_loop, daemon=True, name="cindy-read-sync").start()


def main():
    for _w in _CONFIG_WARNINGS:
        print("[config] WARN %s" % _w, flush=True)
    _backup_db_on_start()
    init_db()
    try:
        _start_cindy_read_worker()
    except Exception:
        pass
    print("[roster] ok=%s source=%s updated=%d warning=%s" % (
        ROSTER_SYNC["ok"], ROSTER_SYNC["source"], len(ROSTER_SYNC["updated"]), ROSTER_SYNC["warning"] or "-"), flush=True)
    _brand = "%s · %s %s" % (_LOADED_CONFIG["company"]["name"], _LOADED_CONFIG["platform"]["title"],
                             _LOADED_CONFIG["platform"]["edition"])
    try:
        srv = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as exc:
        print("%s 启动失败：无法监听 %s:%d（%s）。" % (_brand, HOST, PORT, exc), flush=True)
        print("端口可能已被占用；请先退出占用程序，或设置 OFFICE_V10_PORT 换一个端口。", flush=True)
        raise SystemExit(1)
    print("%s 已启动：http://%s:%d  （仅监听 %s，数据文件：%s，配置文件：%s）" % (_brand, HOST, PORT, HOST, DB_PATH, CONFIG_PATH), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if hr_m23 is not None:
    hr_m23.bind(globals())


if __name__ == "__main__":
    main()
