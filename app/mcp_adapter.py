#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OPC 办公平台 1.0 伙伴本地 stdio MCP 适配器。
只把 MCP 工具调用转发到本机 HTTP 服务；不读取 SQLite，不输出个人令牌。
默认转发到 http://127.0.0.1:8792（1.0 默认端口）；可用 OFFICE_PLATFORM_URL 覆盖，
未设置 OFFICE_PLATFORM_URL 时也认 OFFICE_V10_PORT / OFFICE_V03_PORT。
启动：设置 OFFICE_MCP_TOKEN 后运行 python app/mcp_adapter.py
"""
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import quote

DEFAULT_BASE = "http://127.0.0.1:8792"
COMMON_NOTE = " 状态、日报、想法操作前先向本人确认；不读取或推断聊天正文；不替本人确认日报。"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _default_base():
    port = (os.environ.get("OFFICE_V10_PORT") or os.environ.get("OFFICE_V03_PORT") or "").strip()
    if port.isdigit() and 1 <= int(port) <= 65535:
        return "http://127.0.0.1:%d" % int(port)
    return DEFAULT_BASE


def _tool(name, description, properties, required):
    return {
        "name": name,
        "description": description + COMMON_NOTE,
        "inputSchema": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool(
        "office_me",
        "获取本人绑定信息与当前工位状态（姓名、花名、岗位、部门、工位号、头像路径、绑定时间、状态）；只读本人，不返回令牌或哈希。",
        {},
        [],
    ),
    _tool(
        "office_set_status",
        "设置本人当前工位状态（工作中/休息/离开），来源记「MCP（本人授权）」；不接受 user_id，不能写他人；负责人令牌无写权限。",
        {"value": {"type": "string", "enum": ["工作中", "休息", "离开"], "description": "本人状态"}},
        ["value"],
    ),
    _tool(
        "office_get_daily",
        "读取本人日报草稿或已确认内容、状态、来源、更新时间；只读本人。",
        {},
        [],
    ),
    _tool(
        "office_save_daily",
        "只保存本人日报草稿（state=draft），不会提交，不会覆盖已提交日报；本人确认提交请单独调用 office_confirm_daily(confirm:true)。",
        {
            "done": {"type": "string", "description": "今天完成了什么"},
            "block": {"type": "string", "description": "卡点或需要协助的事"},
            "next": {"type": "string", "description": "下一步"},
        },
        ["done"],
    ),
    _tool(
        "office_confirm_daily",
        "把本人已有日报草稿确认为本人提交（state=submitted），必须显式传 confirm:true；没有草稿会拒绝；工具不得在后台自动调用。",
        {"confirm": {"type": "boolean", "const": True, "description": "仅本人明确确认后显式传 true"}},
        ["confirm"],
    ),
    _tool(
        "office_list_ideas",
        "返回本人想法（含生活/感受/情绪类，均按本人权限；含草稿/已提交、可见范围、时间）；只返回本人想法，不提供删除。",
        {},
        [],
    ),
    _tool(
        "office_submit_idea",
        "提交想法——不只聊工作：生活相关内容、在公司的真实体会和感受、情绪与吐槽/建议都行（不要求是工作建议）；以本人身份提交，必须明确传 visibility=wang（对负责人可见）或 self（仅自己可见），无默认值；不提供删除，不能读改他人。",
        {
            "text": {"type": "string", "description": "想法内容"},
            "visibility": {"type": "string", "enum": ["wang", "self"], "description": "可见范围：wang 或 self，必须由本人明确选择"},
        },
        ["text", "visibility"],
    ),
    # ---- R-313 方式 A：收件箱/群聊/群汇报 11 个伙伴自助工具（只操作本人会话/本人所在群；发送前先向本人确认） ----
    # 参数名按冻结契约 v1.1：私聊 3 工具只服务本人令牌（无 emp_id）；5 个群工具用 gid；汇报卡用 group_id
    _tool(
        "office_list_pm",
        "读取本人与负责人的私聊记录（只读，不标已读）；员工省略 emp_id＝本人，不能读他人；负责人令牌须传 emp_id。",
        {"emp_id": {"type": "string", "description": "员工省略＝本人；负责人令牌必填"}},
        [],
    ),
    _tool(
        "office_send_pm",
        "以本人身份向负责人发私聊（仅本人会话，不能发他人会话）；发送前先向本人确认；负责人令牌须传 emp_id。",
        {
            "content": {"type": "string", "description": "私聊内容（1–1000 字）"},
            "emp_id": {"type": "string", "description": "员工省略＝本人；负责人令牌必填"},
        },
        ["content"],
    ),
    _tool(
        "office_mark_pm_read",
        "把本人与负责人私聊中对方发来的未读消息标为已读（只操作本人会话）；负责人令牌须传 emp_id。",
        {"emp_id": {"type": "string", "description": "员工省略＝本人；负责人令牌必填"}},
        [],
    ),
    _tool(
        "office_list_groups",
        "列出本人所在群聊（员工）或全部平台群聊与邀请（负责人）；只读。",
        {},
        [],
    ),
    _tool(
        "office_get_group",
        "读取群聊详情与消息（仅群成员，非成员 403；负责人可只读查看）；活跃成员打开即标本人已读。",
        {"gid": {"type": "string", "description": "群聊 id"}},
        ["gid"],
    ),
    _tool(
        "office_create_group",
        "以本人身份创建项目群并成为群主（员工建群不含负责人）；创建前先向本人确认。",
        {
            "name": {"type": "string", "description": "群名（1–30 字）"},
            "purpose": {"type": "string", "enum": ["讨论", "汇报"], "description": "群用途：讨论 或 汇报"},
            "member_ids": {"type": "array", "items": {"type": "string"}, "description": "初始成员 user_id 列表"},
        },
        ["name", "purpose"],
    ),
    _tool(
        "office_invite_group",
        "邀请成员加入本人担任群主的群聊（仅群主可邀请；先向本人确认）。",
        {
            "gid": {"type": "string", "description": "群聊 id"},
            "member_ids": {"type": "array", "items": {"type": "string"}, "description": "要邀请的成员 user_id 列表"},
        },
        ["gid", "member_ids"],
    ),
    _tool(
        "office_respond_group_invite",
        "回应群聊邀请（accept=true 接受 / false 婉拒）；仅被邀请本人可用。",
        {
            "gid": {"type": "string", "description": "群聊 id"},
            "accept": {"type": "boolean", "description": "true 接受 / false 婉拒"},
        },
        ["gid", "accept"],
    ),
    _tool(
        "office_send_group_message",
        "在本人已加入的群聊里发言（仅本人所在群；非成员 403；发送前先向本人确认）。",
        {
            "gid": {"type": "string", "description": "群聊 id"},
            "content": {"type": "string", "description": "发言内容（1–1000 字）"},
        },
        ["gid", "content"],
    ),
    _tool(
        "office_report_group_message",
        "把群内一条发言标为汇报发给负责人（仅本人所在群、活跃成员、非负责人；先向本人确认）。",
        {
            "gid": {"type": "string", "description": "群聊 id"},
            "message_id": {"type": "integer", "description": "群消息 id（正整数）"},
        },
        ["gid", "message_id"],
    ),
    _tool(
        "office_submit_report",
        "在本人所在群向负责人发汇报卡（结论必填，待负责人决定/下一步选填；仅本人所在群、非负责人；先向本人确认）。",
        {
            "group_id": {"type": "string", "description": "群聊 id"},
            "conclusion": {"type": "string", "description": "结论（必填，≤600 字）"},
            "decision": {"type": "string", "description": "待负责人决定（选填，≤600 字）"},
            "next_step": {"type": "string", "description": "下一步（选填，≤600 字）"},
        },
        ["group_id", "conclusion"],
    ),
    # R-329 M2/M3：HRBP 本人令牌专用 5 个 hr_* 回执工具（非 HRBP 调用返回 403 hr_tool_forbidden）
    {
        "name": "hr_list_requests",
        "description": "HRBP 列出分配给自己的招聘配置单与离职待办（仅 HRBP 本人令牌；只读，提交回执前先向本人确认）。",
        "inputSchema": {"type": "object", "properties": {
            "type": {"type": "string", "enum": ["hire", "offboard"], "description": "选填：hire 或 offboard"},
            "status": {"type": "string", "description": "选填：按状态过滤"}},
            "required": [], "additionalProperties": False},
    },
    {
        "name": "hr_get_request",
        "description": "HRBP 读取单张招聘配置单或离职单详情与回执版本（仅 HRBP 本人令牌；不存在或未分配返回 403 not_assigned；只读，提交回执前先向本人确认）。",
        "inputSchema": {"type": "object", "properties": {
            "id": {"type": "string", "description": "HR-… 或 OFF-…"}},
            "required": ["id"], "additionalProperties": False},
    },
    {
        "name": "hr_submit_setup",
        "description": "HRBP 保存配置进度或提交配置完成回执（配置中/退回补正/配置完成待培训）；配置完成待培训须 personal-master 与岗位专属 Skill 已配且已验证；相同内容重复提交幂等（already_applied=true）；提交回执前先向本人确认。",
        "inputSchema": {"type": "object", "properties": {
            "hire_id": {"type": "string"},
            "result": {"type": "string", "enum": ["配置中", "退回补正", "配置完成待培训"]},
            "config_version": {"type": "integer"}, "accepted_at": {"type": "string"},
            "receipt_at": {"type": "string"},
            "cindy": {"type": "object"}, "model_permission_result": {"type": "string"},
            "skills": {"type": "array", "items": {"type": "object"}},
            "training": {"type": "object"}, "avatar_compliant": {"type": "object"},
            "seat_actual": {"type": "string"}, "start_date": {"type": "string"},
            "diff_note": {"type": "string"}, "return_reason": {"type": "string"},
            "notes": {"type": "string"}},
            "required": ["hire_id", "result"], "additionalProperties": False},
    },
    {
        "name": "hr_confirm_training",
        "description": "HRBP 提交培训结果（培训通过/培训不通过）；培训通过须附知晓记录与考核通过，平台同事务自动入职（占预留工位/roster.hire 审计/provision 令牌）；相同内容重复提交幂等；提交回执前先向本人确认。",
        "inputSchema": {"type": "object", "properties": {
            "hire_id": {"type": "string"},
            "result": {"type": "string", "enum": ["培训通过", "培训不通过"]},
            "training": {"type": "object"}, "receipt_at": {"type": "string"},
            "avatar_compliant": {"type": "object"},
            "return_reason": {"type": "string"}, "notes": {"type": "string"}},
            "required": ["hire_id", "result", "training"], "additionalProperties": False},
    },
    {
        "name": "hr_submit_offboard_receipt",
        "description": "HRBP 提交离职单的 Cindy 停用回执（服务端按事实派生结果与同步状态，receipt_by 记服务端身份，版本只追加，仅 HRBP 本人令牌；提交回执前先向本人确认）。",
        "inputSchema": {"type": "object", "properties": {
            "offboard_id": {"type": "string"}, "receipt_at": {"type": "string"},
            "actions": {"type": "array", "items": {"type": "string"}},
            "cindy": {"type": "object"}, "receipt_no": {"type": "string"},
            "notes": {"type": "string"}, "result": {"type": "string"}},
            "required": ["offboard_id"], "additionalProperties": False},
    },
]
TOOL_NAMES = {tool["name"] for tool in TOOLS}


def _write(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _error(msg_id, code, message):
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _call_tool(name, arguments):
    token = (os.environ.get("OFFICE_MCP_TOKEN") or "").strip()
    if not token:
        return {
            "content": [{"type": "text", "text": "未配置个人令牌 OFFICE_MCP_TOKEN，请先在本人工作区配置后再试。"}],
            "isError": True,
        }
    base = (os.environ.get("OFFICE_PLATFORM_URL") or _default_base()).rstrip("/")
    url = base + "/api/mcp/tools/" + quote(name, safe="")
    body = json.dumps(arguments if isinstance(arguments, dict) else {}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
        },
    )
    try:
        with OPENER.open(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"raw": raw}
            return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "isError": False}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        message = "HTTP %d" % exc.code
        try:
            payload = json.loads(raw)
            if isinstance(payload, dict) and payload.get("error"):
                message = str(payload.get("error"))
        except Exception:
            pass
        return {"content": [{"type": "text", "text": "MCP 请求失败（%d）：%s" % (exc.code, message)}], "isError": True}
    except Exception:
        return {"content": [{"type": "text", "text": "无法连接办公平台本地服务（%s）" % base}], "isError": True}


def handle_message(msg):
    if not isinstance(msg, dict):
        return _error(None, -32600, "Invalid Request")
    method = msg.get("method")
    has_id = "id" in msg
    msg_id = msg.get("id")
    params = msg.get("params")

    if method == "initialize":
        protocol = "2024-11-05"
        if isinstance(params, dict) and isinstance(params.get("protocolVersion"), str):
            protocol = params["protocolVersion"]
        result = {
            "protocolVersion": protocol,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "opc-office-mcp", "version": "1.0.0"},
        }
        return {"jsonrpc": "2.0", "id": msg_id, "result": result} if has_id else None

    if method in ("notifications/initialized", "notifications/cancelled"):
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}} if has_id else None

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}} if has_id else None

    if method == "tools/call":
        if not isinstance(params, dict):
            return _error(msg_id, -32602, "Invalid params") if has_id else None
        name = params.get("name")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(name, str) or name not in TOOL_NAMES:
            return _error(msg_id, -32602, "未知工具") if has_id else None
        if not isinstance(arguments, dict):
            return _error(msg_id, -32602, "工具参数必须是对象") if has_id else None
        return {"jsonrpc": "2.0", "id": msg_id, "result": _call_tool(name, arguments)} if has_id else None

    if not has_id:
        return None
    return _error(msg_id, -32601, "Method not found")


def main():
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            _write(_error(None, -32700, "Parse error"))
            continue
        try:
            response = handle_message(msg)
        except Exception:
            msg_id = msg.get("id") if isinstance(msg, dict) else None
            response = _error(msg_id, -32603, "Internal error")
        if response is not None:
            _write(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
