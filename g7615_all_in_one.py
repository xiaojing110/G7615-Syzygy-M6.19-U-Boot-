#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
G7615 V1 一键工具（单文件 EXE 入口）

功能：
  1. 原厂固件：开启并固定 Telnet（调用同目录 zteOnu.exe）
  2. 原厂固件：安装 Syzygy M6.19-OPEN U-Boot（调用安装器）
  3. 从 GitHub 同步 Syzygy U-Boot 安装器到当前目录
  4. 查看本地文件与 SHA256
  5. 备份原厂分区（Telnet + /www/zbak）
  6. 校验本地备份

打包：
  pyinstaller --onefile --console --name G7615_Tool ^
    --add-data "zteOnu.exe;." ^
    --add-data "g7615-install-uboot-20261222;." ^
    g7615_all_in_one.py
"""
import hashlib
import json
import os
import re
import sys
import urllib.request
from datetime import datetime

# 同目录模块
import enable_telnet_g7615 as telnet_mod
import install_syzygy_uboot as uboot_mod

UPSTREAM_REPO = "ASDguy9527/Syzygy"
RELEASE_TAG = "uboot-m6.19-20261222"
ASSET_NAME = "g7615-install-uboot-20261222"
INSTALLER_SHA256 = "c9fe0c473b9aa334bb09214a4545d339030b681c8d0fb55001b67cf5db74dee5"
ZTEONU_SHA256 = "a8e6cd7b113428a6043ec5e8c065a06222140fda9616c2708d254643fa40492a"

# 备份时跳过的大分区/可写分区（参考 ZWRT 多机型工具 backup_parts 的 skip_big）
BACKUP_SKIP = {
    "whole flash", "kernel", "kernel1", "kernel2", "ubi", "rootfs",
    "rootfs_data", "osgi1", "osgi2", "plugin_data", "ubi-part0",
    "ubi-part1", "framework", "framework1", "oem_kernel1", "oem_kernel2",
}


def resource_path(name):
    """PyInstaller 打包后从临时解包目录取文件；源码运行时从脚本目录取。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pause():
    input("按回车返回主菜单...")


def do_telnet():
    print("\n=== 1. 开启并固定 Telnet（原厂固件） ===")
    ip = input("光猫地址 [192.168.1.1]: ").strip() or "192.168.1.1"
    exe = resource_path("zteOnu.exe")
    if not os.path.isfile(exe):
        print("找不到 zteOnu.exe:", exe)
        return
    old_argv = sys.argv
    try:
        sys.argv = ["enable_telnet_g7615.py", "--exe", exe, "--ip", ip]
        telnet_mod.main()
    finally:
        sys.argv = old_argv


def do_uboot():
    print("\n=== 2. 安装 Syzygy M6.19-OPEN U-Boot（原厂固件） ===")
    ip = input("原厂光猫地址 [192.168.1.1]: ").strip() or "192.168.1.1"
    uboot_ip = input("Syzygy 恢复地址 [192.168.113.1]: ").strip() or "192.168.113.1"
    installer = resource_path("g7615-install-uboot-20261222")
    if not os.path.isfile(installer):
        print("找不到安装器:", installer)
        return
    old_argv = sys.argv
    try:
        sys.argv = [
            "install_syzygy_uboot.py",
            "--installer", installer,
            "--host", ip,
            "--uboot-ip", uboot_ip,
        ]
        uboot_mod.main()
    finally:
        sys.argv = old_argv


def do_sync():
    print("\n=== 3. 从 GitHub 同步 U-Boot 安装器 ===")
    api = "https://api.github.com/repos/%s/releases/tags/%s" % (UPSTREAM_REPO, RELEASE_TAG)
    req = urllib.request.Request(api, headers={"User-Agent": "g7615-tool/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    asset = None
    for a in data.get("assets", []):
        if a.get("name") == ASSET_NAME:
            asset = a
            break
    if not asset:
        print("上游 Release 中找不到:", ASSET_NAME)
        return
    url = asset["browser_download_url"]
    print("下载:", url)
    with urllib.request.urlopen(url, timeout=120) as r:
        blob = r.read()
    if len(blob) != asset.get("size"):
        print("大小不一致，取消")
        return
    dst = os.path.join(os.getcwd(), ASSET_NAME)
    with open(dst, "wb") as f:
        f.write(blob)
    digest = sha256_file(dst)
    print("已保存:", dst)
    print("大小  :", len(blob))
    print("SHA256:", digest)
    if digest.lower() != INSTALLER_SHA256:
        print("[!] SHA256 与当前脚本内置值不一致，可能上游已更新")
    else:
        print("[+] SHA256 与当前脚本一致")


def _telnet_login(host, user, password, timeout=20):
    """登录原厂 Telnet，返回 telnetlib.Telnet 对象。"""
    try:
        import telnetlib
    except ImportError:
        raise SystemExit("Python 3.13 已移除 telnetlib，请使用 Python 3.10–3.12。")
    tn = telnetlib.Telnet(host, 23, timeout)
    tn.read_until(b"login:", 5)
    tn.write(user.encode() + b"\r")
    tn.read_until(b"Password:", 5)
    tn.write(password.encode() + b"\r")
    tn.read_until(b"#", 5)
    return tn


def _telnet_run(host, user, password, commands, timeout=120):
    """登录后依次执行命令，并等待每个命令回到 shell 提示符。"""
    tn = _telnet_login(host, user, password)
    out = b""
    try:
        for cmd in commands:
            tn.write(cmd.encode() + b"\r")
            out += tn.read_until(b"#", timeout)
        return out.decode("utf-8", "replace")
    finally:
        try:
            tn.close()
        except Exception:
            pass


def _parse_mtd(text):
    """解析 cat /proc/mtd 输出。"""
    parts = []
    for line in text.splitlines():
        m = re.match(r'\s*mtd(\d+):\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+"([^"]+)"', line)
        if m:
            parts.append({
                "index": int(m.group(1)),
                "size": int(m.group(2), 16),
                "erasesize": int(m.group(3), 16),
                "name": m.group(4),
            })
    return parts


def _safe_name(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")


def _md5_bytes(data):
    return hashlib.md5(data).hexdigest()


def _verify_backup_dir(backup_dir):
    """校验一个备份目录：文件存在、大小、SHA256、MD5。"""
    manifest_path = os.path.join(backup_dir, "manifest.json")
    if not os.path.isfile(manifest_path):
        print("找不到 manifest.json:", manifest_path)
        return False
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    parts = manifest.get("partitions", [])
    all_ok = True
    print("\n备份目录:", backup_dir)
    print("  %-4s %-18s %-12s %-12s %-8s %s" % ("mtd", "名称", "期望大小", "实际大小", "状态", "SHA256"))
    for p in parts:
        path = os.path.join(backup_dir, p.get("file", ""))
        expected = int(p.get("expected_size", p.get("size", 0)) or 0)
        if not os.path.isfile(path):
            print("  %-4s %-18s %-12s %-12s %-8s %s" % (
                p.get("index", "?"), p.get("name", "?"),
                expected, "-", "缺失", "-"))
            all_ok = False
            continue
        size = os.path.getsize(path)
        data = open(path, "rb").read()
        sha = hashlib.sha256(data).hexdigest()
        md5 = hashlib.md5(data).hexdigest()
        size_ok = (expected == 0 or size == expected)
        sha_ok = (not p.get("sha256") or sha.lower() == p["sha256"].lower())
        md5_ok = (not p.get("md5") or md5.lower() == p["md5"].lower())
        status = "OK" if (size_ok and sha_ok and md5_ok) else "异常"
        if status != "OK":
            all_ok = False
        print("  %-4s %-18s %-12d %-12d %-8s %s" % (
            p.get("index", "?"), p.get("name", "?"),
            expected, size, status, sha[:16] + "..."))
    if all_ok:
        print("[OK] 备份完整，大小/哈希一致。")
    else:
        print("[!] 备份存在缺失或校验不一致。")
    return all_ok


def do_verify_backup():
    print("\n=== 6. 校验本地备份 ===")
    root = os.path.join(os.getcwd(), "backup")
    if not os.path.isdir(root):
        print("找不到备份目录:", root)
        return
    dirs = []
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, "manifest.json")):
            dirs.append(d)
    if not dirs:
        print("backup 目录下没有带 manifest.json 的备份")
        return
    for d in dirs:
        _verify_backup_dir(d)


def do_backup():
    print("\n=== 5. 备份原厂分区（Telnet + /www/zbak） ===")
    ip = input("光猫地址 [192.168.1.1]: ").strip() or "192.168.1.1"
    user = input("Telnet 用户 [root]: ").strip() or "root"
    password = input("Telnet 密码 [Zte521]: ").strip() or "Zte521"

    print("[*] 读取 /proc/mtd ...")
    text = _telnet_run(ip, user, password, ["cat /proc/mtd"], timeout=30)
    parts = _parse_mtd(text)
    if not parts:
        print("[!] 未解析到分区表，输出如下：")
        print(text[-2000:])
        return

    print("\n分区表：")
    for p in parts:
        print("  mtd%-2d %-16s %8.2f MiB" % (p["index"], p["name"], p["size"] / 1048576.0))

    print("""
  [1] 只读/校准分区（自动跳过 kernel/rootfs/plugin_data 等大分区）
  [2] 全部 mtd1..mtd13（不含 mtd0 whole flash）
  [3] 自定义（输入 mtd 序号，例如 1,2,3,4,5,8）
  [0] 取消
""")
    choice = input("选择备份范围: ").strip()
    if choice == "1":
        selected = [p for p in parts if p["index"] != 0 and p["name"] not in BACKUP_SKIP]
    elif choice == "2":
        selected = [p for p in parts if p["index"] != 0]
    elif choice == "3":
        raw = input("输入序号（逗号分隔）: ").strip()
        idxs = {int(x) for x in re.findall(r"\d+", raw)}
        selected = [p for p in parts if p["index"] in idxs]
    else:
        print("已取消")
        return

    if not selected:
        print("没有选中分区")
        return

    backup_dir = os.path.join(os.getcwd(), "backup", "G7615_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(backup_dir, exist_ok=True)
    print("本地目录:", backup_dir)
    print("开始备份，共 %d 个分区..." % len(selected))

    # 在设备上创建 /www/zbak
    _telnet_run(ip, user, password, ["mkdir -p /www/zbak"], timeout=30)

    manifest = []
    for p in selected:
        fname = "mtd%d-%s.bin" % (p["index"], _safe_name(p["name"]))
        print("\n[*] mtd%d %s (%.2f MiB)" % (p["index"], p["name"], p["size"] / 1048576.0))
        # 先写入 /tmp（内存），再复制到 /www/zbak，和参考工具的做法一致
        cmd = (
            "dd if=/dev/mtd%d of=/tmp/zbak-%s 2>/dev/null; "
            "mkdir -p /www/zbak; "
            "cp /tmp/zbak-%s /www/zbak/%s && sync; "
            "rm -f /tmp/zbak-%s"
        ) % (p["index"], fname, fname, fname, fname)
        _telnet_run(ip, user, password, [cmd], timeout=300)

        # 从设备 Web 拉取备份文件；先试 80，再试 8080
        data = None
        last_err = None
        for base in ("http://%s/zbak" % ip, "http://%s:8080/zbak" % ip):
            url = base + "/" + fname
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    data = r.read()
                print("    下载成功:", url, len(data), "bytes")
                break
            except Exception as ex:
                last_err = ex
        if data is None:
            print("    [!] 下载失败:", last_err)
            continue

        dst = os.path.join(backup_dir, fname)
        with open(dst, "wb") as f:
            f.write(data)
        digest = hashlib.sha256(data).hexdigest()
        md5 = _md5_bytes(data)
        size_ok = (len(data) == p["size"])
        manifest.append({
            "index": p["index"],
            "name": p["name"],
            "expected_size": p["size"],
            "size": len(data),
            "size_ok": size_ok,
            "file": fname,
            "md5": md5,
            "sha256": digest,
        })
        print("    已保存: %s  %d/%d bytes  size=%s" % (
            fname, len(data), p["size"], "OK" if size_ok else "不符"))
        print("    md5=%s" % md5)
        print("    sha256=%s" % digest)

    manifest_path = os.path.join(backup_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({
            "device": "ZTE ZXHN G7615",
            "ip": ip,
            "time": datetime.now().isoformat(timespec="seconds"),
            "partitions": manifest,
        }, f, ensure_ascii=False, indent=2)
    print("\n[+] 备份完成，清单:", manifest_path)
    _verify_backup_dir(backup_dir)

    # 清理设备上的临时目录
    try:
        _telnet_run(ip, user, password, ["rm -rf /www/zbak"], timeout=30)
        print("[+] 已清理设备 /www/zbak")
    except Exception as ex:
        print("[!] 清理 /www/zbak 失败:", ex)


def do_info():
    print("\n=== 4. 本地文件与校验 ===")
    for name, expected in (
        ("zteOnu.exe", ZTEONU_SHA256),
        ("g7615-install-uboot-20261222", INSTALLER_SHA256),
    ):
        path = resource_path(name)
        if os.path.isfile(path):
            digest = sha256_file(path)
            print("%-32s %10d  %s" % (name, os.path.getsize(path), digest))
            print("  期望: %s  %s" % (expected, "OK" if digest.lower() == expected else "不一致"))
        else:
            print("%-32s 缺失" % name)


def main():
    while True:
        print("""
============================================================
  G7615 V1 一键工具（ZX279132 / 原厂固件）
============================================================
  [1] 开启并固定 Telnet（原厂固件）
  [2] 安装 Syzygy M6.19-OPEN U-Boot（原厂固件）
  [3] 从 GitHub 同步 U-Boot 安装器
  [4] 查看本地文件与 SHA256
  [5] 备份原厂分区（Telnet + /www/zbak）
  [6] 校验本地备份
  [0] 退出
============================================================
""")
        c = input("请选择: ").strip()
        try:
            if c == "1":
                do_telnet()
            elif c == "2":
                do_uboot()
            elif c == "3":
                do_sync()
            elif c == "4":
                do_info()
            elif c == "5":
                do_backup()
            elif c == "6":
                do_verify_backup()
            elif c in ("0", "q", "exit"):
                break
            else:
                print("无效选项")
        except KeyboardInterrupt:
            print("\n已取消")
        except Exception as ex:
            print("[!] 出错:", ex)
        pause()


if __name__ == "__main__":
    main()
