#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
G7615（中兴原厂固件）开启并固定 Telnet 的一键脚本。

依赖同目录的 zteOnu.exe（Septrum101/zteOnu v0.1.3）。

流程：
  1. 校验 zteOnu.exe；
  2. 探测光猫管理页端口（8080 / 80）；
  3. 执行 zteOnu --telnet，先开临时 Telnet 并验证；
  4. 验证通过后写入永久 Telnet：root / Zte521；
  5. 如果 --telnet 失败，自动改用 --telnet-restart 重启生效；
  6. 检查 23 端口是否已开。

说明：
  - 本脚本只适用于原厂固件，不适用于已刷 ZWRT / Syzygy 的系统；
  - 默认工厂账号 telecomadmin / nE7jA%5m；
  - 连续 3 次登录失败后，光猫可能锁定 Web 登录约 60 秒。
"""
import argparse
import hashlib
import os
import socket
import subprocess
import sys
import time

DEFAULT_EXE = "zteOnu.exe"
ZTEONU_SHA256 = "a8e6cd7b113428a6043ec5e8c065a06222140fda9616c2708d254643fa40492a"
DEFAULT_IP = "192.168.1.1"
DEFAULT_USER = "telecomadmin"
DEFAULT_PASS = "nE7jA%5m"


def sha256_file(path):
    """计算文件 SHA256。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def port_open(ip, port, timeout=1.0):
    """检查 TCP 端口是否开放。"""
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((ip, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def pick_web_port(ip, forced=None):
    """探测光猫 Web 管理端口：优先 8080，再 80。"""
    if forced:
        return forced
    for p in (8080, 80):
        if port_open(ip, p):
            return p
    return 8080


def run_zteonu(exe, args):
    """运行 zteOnu.exe 并返回 (退出码, 输出文本)。"""
    cmd = [exe] + args
    print("执行:", " ".join(cmd))
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    print(p.stdout)
    return p.returncode, p.stdout


def main():
    ap = argparse.ArgumentParser(description="G7615 原厂固件开启并固定 Telnet")
    ap.add_argument("--exe", default=DEFAULT_EXE, help="zteOnu.exe 路径，默认同目录 zteOnu.exe")
    ap.add_argument("--ip", default=DEFAULT_IP, help="光猫地址，默认 192.168.1.1")
    ap.add_argument("--port", type=int, default=None, help="光猫 Web 端口，默认自动探测 8080/80")
    ap.add_argument("--user", default=DEFAULT_USER, help="工厂登录账号，默认 telecomadmin")
    ap.add_argument("--password", default=DEFAULT_PASS, help="工厂登录密码，默认 nE7jA%%5m")
    ap.add_argument("--iface", default=None, help="指定网卡名，默认自动探测路由网卡")
    ap.add_argument("--mac", default=None, help="指定客户端 MAC，例如 00:07:29:55:35:57")
    ap.add_argument("--tp", type=int, default=23, help="Telnet 端口，默认 23")
    ap.add_argument("--restart", action="store_true", help="使用 --telnet-restart，写配置后重启生效")
    ap.add_argument("--yes", action="store_true", help="跳过交互确认")
    args = ap.parse_args()

    exe = os.path.abspath(args.exe)
    if not os.path.isfile(exe):
        raise SystemExit("找不到 zteOnu.exe：%s" % exe)

    digest = sha256_file(exe)
    print("zteOnu :", exe)
    print("SHA256 :", digest)
    if digest.lower() != ZTEONU_SHA256:
        print("[!] zteOnu.exe 的 SHA256 与文档记录不一致")
        if not args.yes:
            raise SystemExit("未加 --yes，拒绝继续。")

    if not port_open(args.ip, args.tp):
        print("[*] 当前 Telnet 端口未开，准备开启...")
    else:
        print("[*] Telnet 端口已开，仍会执行一次固定配置。")

    port = pick_web_port(args.ip, args.port)
    print("光猫地址:", args.ip)
    print("Web 端口:", port)

    if not args.yes:
        input("按回车继续，Ctrl+C 取消... ")

    # 公共参数
    common = ["-i", args.ip, "--port", str(port), "--tp", str(args.tp)]
    if args.user:
        common += ["-u", args.user]
    if args.password:
        common += ["-p", args.password]
    if args.iface:
        common += ["--iface", args.iface]
    if args.mac:
        common += ["--mac", args.mac]

    # 第一遍：优先使用 --telnet（不重启，直接重启 telnetd）
    if args.restart:
        rc, out = run_zteonu(exe, common + ["--telnet-restart"])
    else:
        rc, out = run_zteonu(exe, common + ["--telnet"])

    # 等待端口生效
    time.sleep(1)
    if not port_open(args.ip, args.tp) and not args.restart:
        print("[!] --telnet 后 Telnet 端口仍未开，改用 --telnet-restart 重试...")
        rc, out = run_zteonu(exe, common + ["--telnet-restart"])
        time.sleep(2)

    if port_open(args.ip, args.tp):
        print("[+] Telnet 已开启：%s:%d" % (args.ip, args.tp))
        print("[+] 永久账号：root / Zte521")
        print("[+] 验证：telnet %s %d" % (args.ip, args.tp))
        return 0

    print("[!] Telnet 端口仍未开。检查账号密码、MAC、Web 端口，或等待 60 秒后重试。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
