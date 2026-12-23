#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
G7615 V1（ZX279132）Syzygy M6.19-OPEN U-Boot 一键安装脚本

功能：
  1. 校验本地的 g7615-install-uboot-20261222 安装器；
  2. 在本机启动临时 HTTP 服务，供光猫下载安装器；
  3. 通过 Telnet 登录原厂固件（默认 192.168.1.1:23，root / Zte521）；
  4. 在光猫上执行 wget、chmod、安装器 check；
  5. check 输出 DRY-RUN PASSED 后，执行 --flash --reboot 写入双槽 U-Boot。

说明：
  - 本脚本只安装 U-Boot，不刷写任何固件；
  - 只依赖 Python 标准库；
  - 使用 telnetlib，适用 Python 3.10–3.12（Python 3.13 已移除 telnetlib）。
"""
import argparse
import hashlib
import http.server
import os
import socket
import sys
import threading
import time

# 默认安装器文件名
DEFAULT_INSTALLER = "g7615-install-uboot-20261222"
# 官方 M6.19-OPEN 安装器的 SHA256，用于防止下载到错误文件
INSTALLER_SHA256 = "c9fe0c473b9aa334bb09214a4545d339030b681c8d0fb55001b67cf5db74dee5"
# 原厂固件默认地址
DEFAULT_HOST = "192.168.1.1"
# Syzygy U-Boot 默认恢复地址
DEFAULT_UBOOT_IP = "192.168.113.1"
# 原厂 Telnet 默认账号
DEFAULT_USER = "root"
DEFAULT_PASS = "Zte521"


def sha256_file(path):
    """计算文件 SHA256，分块读取，避免大文件占内存。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def local_ip_for(host):
    """获取本机访问目标地址时使用的网卡 IP。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # 只做路由查询，不发送真实数据包
        s.connect((host, 80))
        return s.getsockname()[0]
    finally:
        s.close()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """静默 HTTP 处理器：不打印每个请求的访问日志。"""

    def log_message(self, fmt, *args):
        pass


def start_http_server(directory, port):
    """在 0.0.0.0:port 启动临时 HTTP 服务，目录为安装器所在目录。"""
    handler = lambda *a, **kw: QuietHandler(*a, directory=directory, **kw)
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def telnet_exec(host, user, password, commands, port=23, timeout=20):
    """Telnet 登录原厂系统并依次执行命令，返回设备回显。"""
    try:
        import telnetlib
    except ImportError:
        raise SystemExit("Python 3.13 已移除 telnetlib，请使用 Python 3.10–3.12。")

    tn = telnetlib.Telnet(host, port, timeout)
    try:
        tn.read_until(b"login:", 5)
        tn.write(user.encode() + b"\r")
        tn.read_until(b"Password:", 5)
        tn.write(password.encode() + b"\r")
        tn.read_until(b"#", 5)

        out = b""
        for cmd in commands:
            tn.write(cmd.encode() + b"\r")
            time.sleep(0.8)
            out += tn.read_very_eager()
        return out.decode("utf-8", "replace")
    finally:
        try:
            tn.close()
        except Exception:
            pass


def main():
    # 解析命令行参数
    ap = argparse.ArgumentParser(description="G7615 V1 Syzygy M6.19-OPEN U-Boot 安装器")
    ap.add_argument("--installer", default=DEFAULT_INSTALLER, help="安装器路径，默认 g7615-install-uboot-20261222")
    ap.add_argument("--host", default=DEFAULT_HOST, help="原厂固件地址，默认 192.168.1.1")
    ap.add_argument("--uboot-ip", default=DEFAULT_UBOOT_IP, help="Syzygy 恢复台地址，默认 192.168.113.1")
    ap.add_argument("--user", default=DEFAULT_USER, help="Telnet 用户名，默认 root")
    ap.add_argument("--password", default=DEFAULT_PASS, help="Telnet 密码，默认 Zte521")
    ap.add_argument("--pc-ip", default=None, help="本机在光猫 LAN 侧的 IP，默认自动探测")
    ap.add_argument("--http-port", type=int, default=8000, help="临时 HTTP 端口，默认 8000")
    ap.add_argument("--yes", action="store_true", help="跳过交互确认")
    args = ap.parse_args()

    installer = os.path.abspath(args.installer)
    if not os.path.isfile(installer):
        raise SystemExit("找不到安装器：%s" % installer)

    # 校验安装器，防止文件被替换或下载不完整
    digest = sha256_file(installer)
    print("安装器 :", installer)
    print("大小   :", os.path.getsize(installer))
    print("SHA256 :", digest)
    if digest.lower() != INSTALLER_SHA256:
        print("[!] SHA256 与文档中的 M6.19-OPEN 版本不一致")
        if not args.yes:
            raise SystemExit("未加 --yes，拒绝继续。")

    # 启动 HTTP 服务，让光猫通过 wget 拉取安装器
    pc_ip = args.pc_ip or local_ip_for(args.host)
    srv = start_http_server(os.path.dirname(installer), args.http_port)
    url = "http://%s:%d/%s" % (pc_ip, args.http_port, os.path.basename(installer))
    print("HTTP   :", url)
    print("目标   : %s:23（用户 %s）" % (args.host, args.user))
    if not args.yes:
        input("按回车继续，Ctrl+C 取消... ")

    # 先执行只读 check，确认分区、硬件、原厂环境符合要求
    check_cmds = [
        "wget -O /tmp/g7615-install-uboot %s" % url,
        "chmod +x /tmp/g7615-install-uboot",
        "/tmp/g7615-install-uboot check",
    ]
    out = telnet_exec(args.host, args.user, args.password, check_cmds, timeout=30)
    print(out)
    if "DRY-RUN PASSED" not in out:
        srv.shutdown()
        raise SystemExit("check 未输出 DRY-RUN PASSED，未写入任何 Flash。")

    if not args.yes:
        input("check 已通过。按回车写入 Syzygy U-Boot 并重启... ")

    # 正式写入双槽 U-Boot 并重启
    out = telnet_exec(
        args.host, args.user, args.password,
        ["/tmp/g7615-install-uboot --ip %s --flash --reboot" % args.uboot_ip],
        timeout=30,
    )
    print(out)
    srv.shutdown()
    print("[+] 已发送写入命令，设备正在重启。")
    print("[+] 等待 20–30 秒后访问 http://%s/" % args.uboot_ip)


if __name__ == "__main__":
    main()
