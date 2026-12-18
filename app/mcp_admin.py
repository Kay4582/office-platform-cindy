#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OPC 办公平台 MCP 个人令牌管理（签发 / 查看 / 撤销 / 写入本人工作区 / 核验）。
明文 token 只在 issue 时输出一次，不写入日志、仓库或 UI。
默认读写 1.1 数据文件 app/office_prod.db；可用 OFFICE_V10_DB（或旧变量 OFFICE_V03_DB）指定。
用法：
    python app/mcp_admin.py issue --user partner1 --label "示例本机工作区"
    python app/mcp_admin.py provision --user partner1 --workspace <伙伴本机工作区> [--label ...] [--force]
    python app/mcp_admin.py status --workspace <伙伴本机工作区>
    python app/mcp_admin.py list --user partner1
    python app/mcp_admin.py revoke --token-id mt_xxx
    python app/mcp_admin.py revoke --user partner1
"""
import argparse
import hashlib
import json
import os

import server


def _token_file_path(args):
    """provision / status 的令牌文件路径：--file 优先；否则 <workspace>/.cindy/settings/office_mcp_token。"""
    if getattr(args, "file", ""):
        return os.path.abspath(args.file)
    ws = (getattr(args, "workspace", "") or "").strip()
    if not ws:
        return ""
    return os.path.abspath(os.path.join(ws, ".cindy", "settings", "office_mcp_token"))


def _write_token_file(path, token):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write((token + "\n").encode("utf-8"))  # UTF-8 无 BOM，单行 + 换行
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)  # Windows 下为尽力而为
    except OSError:
        pass


def main():
    parser = argparse.ArgumentParser(description="OPC 办公平台 1.1 MCP 个人令牌管理")
    sub = parser.add_subparsers(dest="command", required=True)

    p_issue = sub.add_parser("issue", help="为指定账号签发个人令牌")
    p_issue.add_argument("--user", required=True, help="账号 user_id，如 partner1")
    p_issue.add_argument("--label", default="", help="可选备注，不写令牌内容")

    p_prov = sub.add_parser("provision", help="为指定账号签发个人令牌并写入该伙伴本人工作区的私有令牌文件（stdout 不输出明文）")
    p_prov.add_argument("--user", required=True, help="账号 user_id，如 partner1")
    p_prov.add_argument("--workspace", default="", help="该伙伴本机工作区路径（默认写入 <workspace>/.cindy/settings/office_mcp_token）")
    p_prov.add_argument("--file", default="", help="可选：直接指定令牌文件路径（覆盖 --workspace 默认位置）")
    p_prov.add_argument("--label", default="", help="可选备注，不写令牌内容")
    p_prov.add_argument("--force", action="store_true", help="若该账号已有有效令牌，先撤销旧令牌再签发并覆盖令牌文件")

    p_status = sub.add_parser("status", help="只读检查工作区令牌文件是否存在、对应哪个账号/令牌（不打印令牌/哈希）")
    p_status.add_argument("--workspace", default="", help="该伙伴本机工作区路径")
    p_status.add_argument("--file", default="", help="可选：直接指定令牌文件路径")

    p_list = sub.add_parser("list", help="查看令牌元数据（不显示 token/hash）")
    p_list.add_argument("--user", help="只查看某个账号")

    p_revoke = sub.add_parser("revoke", help="撤销令牌")
    p_revoke.add_argument("--token-id", help="要撤销的 token_id")
    p_revoke.add_argument("--user", help="撤销该用户全部有效令牌")

    args = parser.parse_args()
    server.init_db(sync_roster=False)  # R-326-B：CLI 不做名册同步、不按 config 覆盖既有 users.role
    c = server.conn()
    try:
        if args.command == "issue":
            row = c.execute("SELECT * FROM users WHERE id=?", (args.user,)).fetchone()
            if not row:
                print(json.dumps({"ok": False, "error": "账号不存在"}, ensure_ascii=False))
                return 1
            issued = server.issue_mcp_token(c, args.user, args.label)
            c.commit()
            out = dict(issued)
            out["ok"] = True
            out["warning"] = "token 明文只显示一次；只写入本人工作区 OFFICE_MCP_TOKEN，不要写入仓库、示例、日志或群消息"
            print(json.dumps(out, ensure_ascii=False))
            return 0

        if args.command == "provision":
            path = _token_file_path(args)
            if not path:
                print(json.dumps({"ok": False, "error": "请提供 --workspace 或 --file"}, ensure_ascii=False))
                return 1
            ws = (args.workspace or "").strip()
            if ws and not args.file and not os.path.isdir(os.path.abspath(ws)):
                print(json.dumps({"ok": False, "error": "工作区路径不存在或不是目录"}, ensure_ascii=False))
                return 1
            row = c.execute("SELECT * FROM users WHERE id=?", (args.user,)).fetchone()
            if not row:
                print(json.dumps({"ok": False, "error": "账号不存在"}, ensure_ascii=False))
                return 1
            cols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
            if "state" in cols and (row["state"] or "active") != "active":
                print(json.dumps({"ok": False, "error": "该账号已离职，不能签发令牌"}, ensure_ascii=False))
                return 1
            active = c.execute(
                "SELECT token_id FROM mcp_tokens WHERE user_id=? AND revoked_at='' ORDER BY created_at DESC", (args.user,)
            ).fetchall()
            if active and not args.force:
                print(json.dumps({
                    "ok": False,
                    "error": "该账号已有有效令牌；如需重新签发并覆盖工作区令牌文件，请加 --force（会先撤销现有令牌）",
                    "active_token_ids": [r["token_id"] for r in active],
                }, ensure_ascii=False))
                return 1
            ts = server.iso()
            revoked = []
            if args.force:
                for r in active:
                    c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by='admin' WHERE token_id=?", (ts, r["token_id"]))
                    server.audit(c, "admin", "mcp.token.revoke", "mcp_token", r["token_id"], 1, "channel=cli;user=" + args.user)
                    revoked.append(r["token_id"])
            label = args.label or "本机工作区"
            issued = server.issue_mcp_token(c, args.user, label)
            token = issued["token"]
            try:
                _write_token_file(path, token)
            except Exception:
                c.rollback()
                print(json.dumps({"ok": False, "error": "写入工作区令牌文件失败，本次签发已回滚"}, ensure_ascii=False))
                return 1
            c.commit()
            out = {
                "ok": True,
                "user_id": args.user,
                "token_id": issued["token_id"],
                "label": issued["label"],
                "written_to": path,
                "bytes": len((token + "\n").encode("utf-8")),
                "revoked_previous": revoked,
                "note": "令牌明文只写入该伙伴本人工作区私有文件，未输出到 stdout/日志；不要提交到仓库或发到群聊",
            }
            print(json.dumps(out, ensure_ascii=False))
            return 0

        if args.command == "status":
            path = _token_file_path(args)
            if not path:
                print(json.dumps({"ok": False, "error": "请提供 --workspace 或 --file"}, ensure_ascii=False))
                return 1
            if not os.path.isfile(path):
                print(json.dumps({"ok": True, "exists": False, "path": path}, ensure_ascii=False))
                return 0
            st = os.stat(path)
            raw = open(path, "rb").read()
            token = raw.decode("utf-8", "replace").strip()
            th = hashlib.sha256(token.encode("utf-8")).hexdigest()
            trow = c.execute("SELECT * FROM mcp_tokens WHERE token_hash=?", (th,)).fetchone()
            out = {"ok": True, "exists": True, "path": path, "size": st.st_size}
            if trow:
                out.update({
                    "matched": True, "user_id": trow["user_id"], "token_id": trow["token_id"],
                    "revoked": bool(trow["revoked_at"]), "active": not trow["revoked_at"],
                    "label": trow["label"] or "", "created_at": trow["created_at"],
                })
            else:
                out.update({"matched": False, "note": "文件内容与当前数据库中的任何令牌都不匹配"})
            print(json.dumps(out, ensure_ascii=False))
            return 0

        if args.command == "list":
            if args.user:
                rows = c.execute("SELECT * FROM mcp_tokens WHERE user_id=? ORDER BY created_at DESC", (args.user,)).fetchall()
            else:
                rows = c.execute("SELECT * FROM mcp_tokens ORDER BY created_at DESC").fetchall()
            tokens = []
            for row in rows:
                item = dict(server.mcp_token_public(row))
                item["revoked_at"] = row["revoked_at"] or ""
                item["revoked_by"] = row["revoked_by"] or ""
                tokens.append(item)
            print(json.dumps({"ok": True, "tokens": tokens}, ensure_ascii=False))
            return 0

        if args.command == "revoke":
            ts = server.iso()
            if args.token_id:
                row = c.execute("SELECT * FROM mcp_tokens WHERE token_id=?", (args.token_id,)).fetchone()
                if not row:
                    server.audit(c, "admin", "mcp.token.revoke", "mcp_token", args.token_id, 0, "not_found;channel=cli")
                    c.commit()
                    print(json.dumps({"ok": False, "error": "token_id 不存在"}, ensure_ascii=False))
                    return 1
                if row["revoked_at"]:
                    print(json.dumps({"ok": True, "revoked": [], "already_revoked": args.token_id, "revoked_at": row["revoked_at"]}, ensure_ascii=False))
                    return 0
                c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by='admin' WHERE token_id=?", (ts, args.token_id))
                server.audit(c, "admin", "mcp.token.revoke", "mcp_token", args.token_id, 1, "channel=cli;user=" + row["user_id"])
                c.commit()
                print(json.dumps({"ok": True, "revoked": [args.token_id], "revoked_at": ts}, ensure_ascii=False))
                return 0
            if args.user:
                rows = c.execute("SELECT token_id FROM mcp_tokens WHERE user_id=? AND revoked_at=''", (args.user,)).fetchall()
                ids = [r["token_id"] for r in rows]
                for tid in ids:
                    c.execute("UPDATE mcp_tokens SET revoked_at=?, revoked_by='admin' WHERE token_id=?", (ts, tid))
                    server.audit(c, "admin", "mcp.token.revoke", "mcp_token", tid, 1, "channel=cli;user=" + args.user)
                c.commit()
                print(json.dumps({"ok": True, "revoked": ids, "revoked_at": ts}, ensure_ascii=False))
                return 0
            print(json.dumps({"ok": False, "error": "请提供 --token-id 或 --user"}, ensure_ascii=False))
            return 1
    finally:
        c.close()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
