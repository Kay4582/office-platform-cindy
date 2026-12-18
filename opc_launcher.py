#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OPC 办公平台 正式版 本机启动器（一键启动 / 退出 / 重置本机数据）。

只用 Python 标准库；由同目录的「OPC 办公平台 正式版 *.bat」双击调用，也可直接运行：
    python opc_launcher.py              # 启动本机服务（已在运行则复用并打开页面）
    python opc_launcher.py --stop       # 退出本机正式版服务
    python opc_launcher.py --reset      # 停止服务并清空本机数据文件（需二次确认；下次启动重新初始化）

默认值（不占用旧预览端口 8790 / 8791）：
    端口      8792，仅监听 127.0.0.1
    数据文件  <工程目录>/app/office_prod.db
    日志      <数据文件>.log
    PID 文件  <数据文件>.pid

环境变量（环境变量优先；兼容旧变量名 OFFICE_V03_*，两者都设时 OFFICE_V10_* 优先）：
    OFFICE_V10_PORT / OFFICE_V03_PORT   端口
    OFFICE_V10_DB   / OFFICE_V03_DB     数据文件路径（相对路径按工程根目录解析）
也支持在工程根目录放一个可选的 opc_launcher.env（KEY=VALUE 文本，适合隔离副本里直接双击）；
进程环境变量优先于 opc_launcher.env，opc_launcher.env 优先于默认值。
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(ROOT, "app", "server.py")
DEFAULT_PORT = 8792
DEFAULT_DB = os.path.join(ROOT, "app", "office_prod.db")
ENV_FILE = os.path.join(ROOT, "opc_launcher.env")
SERVICE = "opc-office-local"
APP_VERSION = "1.1"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _brand_title():
    """运行品牌：读运行配置 company.name（缺省 OPC；不写死公司名），返回「<公司名> · 办公平台 正式版」。"""
    name = ""
    try:
        cfg_path = (os.environ.get("OFFICE_CONFIG") or "").strip() or os.path.join(ROOT, "app", "office.config.json")
        if os.path.isfile(cfg_path):
            with open(cfg_path, "r", encoding="utf-8-sig") as fh:
                cfg = json.load(fh)
            co = cfg.get("company") or {}
            name = str(co.get("name") or "").strip()
    except Exception:
        name = ""
    if not name:
        name = "OPC"
    return "%s · 办公平台 正式版" % name


BRAND = _brand_title()


def _read_env_file():
    values = {}
    if not os.path.isfile(ENV_FILE):
        return values
    try:
        with open(ENV_FILE, "r", encoding="utf-8-sig", errors="replace") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key:
                    values[key] = val
    except OSError:
        pass
    return values


def _config_value(*names):
    """按「进程环境变量（V10 优先） > opc_launcher.env（V10 优先） > 空」取值。"""
    v10, v03 = names
    for key in (v10, v03):
        val = (os.environ.get(key) or "").strip()
        if val:
            return val
    file_vals = _read_env_file()
    for key in (v10, v03):
        val = (file_vals.get(key) or "").strip()
        if val:
            return val
    return ""


def get_port():
    raw = _config_value("OFFICE_V10_PORT", "OFFICE_V03_PORT")
    if not raw:
        return DEFAULT_PORT
    try:
        port = int(raw)
    except ValueError:
        port = 0
    if not (1 <= port <= 65535):
        raise SystemExit("端口配置不合法：%r（OFFICE_V10_PORT / OFFICE_V03_PORT 需为 1-65535 的整数）" % raw)
    return port


def get_db_path():
    raw = _config_value("OFFICE_V10_DB", "OFFICE_V03_DB")
    if not raw:
        raw = DEFAULT_DB
    if not os.path.isabs(raw):
        raw = os.path.join(ROOT, raw)
    return os.path.abspath(raw)


def health(port, timeout=1.5):
    url = "http://127.0.0.1:%d/api/health" % port
    try:
        with OPENER.open(url, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, dict) else None
    except urllib.error.HTTPError:
        return None
    except Exception:
        return None


def _same_path(a, b):
    try:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
    except Exception:
        return False


def classify(port, db_path):
    """检查端口上当前是什么服务。

    返回 (state, health_dict)：
      ours    = 运行着 OPC 办公平台 正式版，且使用同一数据文件（可直接复用）
      other10 = 运行着正式版，但数据文件不同（明确提示，不冲突启动）
      foreign = 被其他服务/版本占用（例如 8791 上的旧预览服务）（明确提示，不冲突启动）
      free    = 没有 /api/health 响应（视为空闲，可启动）
    """
    info = health(port)
    if not info:
        return "free", None
    if info.get("service") == SERVICE and str(info.get("version")) == APP_VERSION:
        if _same_path(info.get("data_file") or "", db_path):
            return "ours", info
        return "other10", info
    return "foreign", info


def _pid_path(db_path):
    return db_path + ".pid"


def _log_path(db_path):
    return db_path + ".log"


def _write_pid(db_path, pid, port):
    try:
        with open(_pid_path(db_path), "w", encoding="utf-8") as fh:
            json.dump({"pid": pid, "port": port, "data_file": db_path}, fh, ensure_ascii=False)
    except OSError:
        pass


def _remove_pid(db_path):
    try:
        os.remove(_pid_path(db_path))
    except OSError:
        pass


def _terminate(pid):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


def _open_browser(url, args):
    if getattr(args, "no_browser", False) or os.environ.get("OFFICE_V10_NO_BROWSER") == "1":
        print("（已按 --no-browser 跳过打开浏览器，请手动访问：%s）" % url)
        return
    try:
        opened = webbrowser.open(url)
        if not opened:
            print("未能自动打开默认浏览器，请手动访问：%s" % url)
    except Exception:
        print("未能自动打开默认浏览器，请手动访问：%s" % url)


def cmd_start(args):
    port = get_port()
    db_path = get_db_path()
    url = "http://127.0.0.1:%d/" % port
    state, info = classify(port, db_path)

    if state == "ours":
        pid = info.get("pid") or 0
        _write_pid(db_path, pid, port)
        print(BRAND + " 已在运行（端口 %d，PID %s），直接打开页面：%s" % (port, pid, url))
        _open_browser(url, args)
        return 0
    if state == "other10":
        print("端口 %d 已被另一个" % port + BRAND + (" 实例占用（数据文件：%s），与当前配置的数据文件不同：" % info.get("data_file")))
        print("  %s" % db_path)
        print("为避免冲突未启动新进程。请先退出那个实例，或用 OFFICE_V10_PORT / OFFICE_V10_DB 指定独立端口和数据文件。")
        return 1
    if state == "foreign":
        print("端口 %d 已被其他服务占用（service=%s，version=%s），不是本数据文件的" % (
            port, info.get("service"), info.get("version")) + BRAND + "：")
        print("为避免冲突未启动。请关闭占用程序，或用 OFFICE_V10_PORT / OFFICE_V10_DB 指定独立端口和数据文件。")
        return 1

    if not os.path.isfile(SERVER):
        print("找不到服务端文件：%s（请在完整工程目录中运行本启动器）" % SERVER)
        return 1
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    env = os.environ.copy()
    env["OFFICE_V10_PORT"] = str(port)
    env["OFFICE_V10_DB"] = db_path
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    log_path = _log_path(db_path)
    kwargs = {"cwd": ROOT, "env": env, "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
    else:
        kwargs["start_new_session"] = True
    log_fh = open(log_path, "ab")
    try:
        proc = subprocess.Popen([sys.executable, SERVER], stdout=log_fh, stderr=subprocess.STDOUT, **kwargs)
    finally:
        log_fh.close()

    deadline = time.time() + 12
    info = None
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        info = health(port)
        if (info and info.get("service") == SERVICE and str(info.get("version")) == APP_VERSION
                and _same_path(info.get("data_file") or "", db_path)):
            break
        info = None
        time.sleep(0.15)

    if not info:
        print("启动失败：" + BRAND + " 未能在端口 %d 就绪。" % port)
        print("日志文件：%s" % log_path)
        try:
            with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
                tail = "".join(fh.readlines()[-12:]).strip()
            if tail:
                print("---- 日志末尾 ----")
                print(tail)
        except OSError:
            pass
        return 1

    pid = info.get("pid") or proc.pid
    _write_pid(db_path, pid, port)
    print(BRAND + " 已启动：%s" % url)
    print("端口：%d（仅监听 127.0.0.1）｜PID：%s｜数据文件：%s" % (port, pid, db_path))
    print("退出：双击「OPC 办公平台 正式版 退出.bat」；数据仅存本机，启动时自动备份至 app/backups（保留近 7 份）。")
    print("本窗口可关闭，服务会在后台继续运行。")
    _open_browser(url, args)
    return 0


def cmd_stop(args):
    port = get_port()
    db_path = get_db_path()
    state, info = classify(port, db_path)
    if state == "free":
        _remove_pid(db_path)
        print(BRAND + " 当前未在运行（端口 %d 没有正式版服务）。" % port)
        return 0
    if state in ("other10", "foreign"):
        print("端口 %d 上运行的不是当前配置的" % port + BRAND + ("（当前数据文件：%s），未做任何操作。" % db_path))
        if info:
            print("该端口上的服务：service=%s，version=%s，data_file=%s" % (
                info.get("service"), info.get("version"), info.get("data_file")))
        print("如需退出另一个实例，请用它的端口/数据文件设置 OFFICE_V10_PORT / OFFICE_V10_DB 后再运行退出。")
        return 1
    pid = info.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        print("服务未返回有效 PID，无法自动退出；请在任务管理器结束占用端口 %d 的 python 进程。" % port)
        return 1
    _terminate(pid)
    deadline = time.time() + 6
    while time.time() < deadline:
        if not health(port):
            break
        time.sleep(0.15)
    if health(port):
        print("服务未能在 6 秒内退出（PID %d），请稍后重试，或在任务管理器结束该进程。" % pid)
        return 1
    _remove_pid(db_path)
    print(BRAND + " 已退出（PID %d，端口 %d）。数据已保存在：%s" % (pid, port, db_path))
    return 0


def cmd_reset(args):
    port = get_port()
    db_path = get_db_path()
    if not getattr(args, "yes", False):
        sys.stdout.write("将停止该数据文件上运行的" + BRAND + "（如正在运行），并清空本机数据文件：\n")
        sys.stdout.write("  %s\n" % db_path)
        sys.stdout.write("（连同 .log / .pid / -wal / -shm；下次启动会重新初始化本机库：仅真实组织基础与 21 槽位，数据仅存本机）\n")
        sys.stdout.write("输入 y 回车确认重置（其他输入取消）：")
        sys.stdout.flush()
        answer = sys.stdin.readline().strip().lower()
        if answer not in ("y", "yes"):
            print("已取消重置，数据未改动。")
            return 0

    state, info = classify(port, db_path)
    if state == "ours":
        pid = info.get("pid")
        if not isinstance(pid, int) or pid <= 0:
            print("无法停止正在运行的正式版服务（未返回 PID），请先手动退出后再重置。")
            return 1
        _terminate(pid)
        deadline = time.time() + 6
        while time.time() < deadline and health(port):
            time.sleep(0.15)
        if health(port):
            print("正在运行的正式版服务未能停止，请先退出后再重置。")
            return 1
        print("已停止正在运行的" + BRAND + "（PID %d）。" % pid)
    elif state in ("other10", "foreign"):
        print("提示：端口 %d 上运行着其他实例/服务（version=%s，data_file=%s），不是当前数据文件对应的正式版服务；" % (
            port, info.get("version") if info else "", info.get("data_file") if info else ""))
        print("不会停止它，仅删除当前配置的数据文件。")

    removed = []
    for path in (db_path, db_path + "-wal", db_path + "-shm", _pid_path(db_path), _log_path(db_path)):
        if os.path.isfile(path):
            try:
                os.remove(path)
                removed.append(path)
            except OSError as exc:
                print("删除失败：%s（%s）" % (path, exc))
                return 1
    if removed:
        print("本机数据已重置，删除的文件：")
        for path in removed:
            print("  - %s" % path)
    else:
        print("本机数据文件原本不存在（%s），无需删除。" % db_path)
    print("下次启动「" + BRAND + "」时会重新初始化本机库（按运行配置的组织基础：负责人＋成员名册与工位槽位）。")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description=BRAND + " 本机启动器（默认端口 8792，数据文件 app/office_prod.db）")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--stop", action="store_true", help="退出正在运行的 1.1 服务")
    group.add_argument("--reset", action="store_true", help="（仅 CLI 运维）停止服务并清空本机数据文件，需二次确认；不提供 bat 入口")
    parser.add_argument("--yes", action="store_true", help="重置时跳过 y 确认（自动化脚本用）")
    parser.add_argument("--no-browser", action="store_true", help="启动/复用后不打开默认浏览器（自动化测试用）")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.reset:
        return cmd_reset(args)
    if args.stop:
        return cmd_stop(args)
    return cmd_start(args)


if __name__ == "__main__":
    raise SystemExit(main())
