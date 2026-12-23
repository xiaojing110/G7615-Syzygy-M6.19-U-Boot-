#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
G7615 V1 一键工具（单文件 EXE 入口）

功能：
  1. 原厂固件：开启并固定 Telnet（调用同目录 zteOnu.exe）
  2. 原厂固件：安装 Syzygy M6.19-OPEN U-Boot（调用安装器）
  3. 从 GitHub 同步 Syzygy U-Boot 安装器到当前目录
  4. 查看本地文件与 SHA256

打包：
  pyinstaller --onefile --console --name G7615_Tool ^
    --add-data "zteOnu.exe;." ^
    --add-data "g7615-install-uboot-20261222;." ^
    g7615_all_in_one.py
"""
import hashlib
import json
import os
import sys
import urllib.request

# 同目录模块
import enable_telnet_g7615 as telnet_mod
import install_syzygy_uboot as uboot_mod

UPSTREAM_REPO = "ASDguy9527/Syzygy"
RELEASE_TAG = "uboot-m6.19-20261222"
ASSET_NAME = "g7615-install-uboot-20261222"
INSTALLER_SHA256 = "c9fe0c473b9aa334bb09214a4545d339030b681c8d0fb55001b67cf5db74dee5"
ZTEONU_SHA256 = "a8e6cd7b113428a6043ec5e8c065a06222140fda9616c2708d254643fa40492a"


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
