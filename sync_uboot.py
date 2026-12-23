#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 Syzygy 上游 Release 同步 G7615 安装器。

用途：
  - 由 GitHub Actions 每天自动运行；
  - 也可以本地手动运行：python sync_uboot.py。

流程：
  1. 读取 ASDguy9527/Syzygy 的 uboot-m6.19-20261222 Release；
  2. 找到 g7615-install-uboot-20261222 资源；
  3. 下载并校验大小与上游 digest；
  4. 覆盖本地安装器；
  5. 更新 SHA256SUMS；
  6. 更新 README.md 中的 size / sha256。
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

# 上游仓库与 Release 信息
UPSTREAM_REPO = "ASDguy9527/Syzygy"
RELEASE_TAG = "uboot-m6.19-20261222"
ASSET_NAME = "g7615-install-uboot-20261222"

# GitHub Release API
API_URL = "https://api.github.com/repos/%s/releases/tags/%s" % (UPSTREAM_REPO, RELEASE_TAG)

# 本仓库根目录与文件路径
ROOT = os.path.dirname(os.path.abspath(__file__))
ASSET_PATH = os.path.join(ROOT, ASSET_NAME)
SHA_PATH = os.path.join(ROOT, "SHA256SUMS")
README_PATH = os.path.join(ROOT, "README.md")


def fetch(url):
    """下载 URL 内容，带 User-Agent，避免 GitHub API 拒绝。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": "g7615-syzygy-uboot-sync/1.0",
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def sha256_file(path):
    """分块计算文件 SHA256。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    # 读取上游 Release 元数据
    data = json.loads(fetch(API_URL).decode("utf-8"))

    # 找到目标资源
    asset = None
    for a in data.get("assets", []):
        if a.get("name") == ASSET_NAME:
            asset = a
            break
    if not asset:
        raise SystemExit("在 %s/%s 中找不到资源 %s" % (UPSTREAM_REPO, RELEASE_TAG, ASSET_NAME))

    # 下载安装器
    url = asset["browser_download_url"]
    print("上游地址:", url)
    blob = fetch(url)

    # 校验大小
    if len(blob) != asset.get("size"):
        raise SystemExit("大小不一致：实际 %d，上游 %s" % (len(blob), asset.get("size")))

    # 先写临时文件，校验通过后再替换，避免中途失败留下坏文件
    tmp = ASSET_PATH + ".new"
    with open(tmp, "wb") as f:
        f.write(blob)

    # 校验 SHA256；GitHub Release API 的 digest 形如 sha256:xxxx
    digest = sha256_file(tmp)
    expected = asset.get("digest", "")
    if expected.startswith("sha256:") and expected.split(":", 1)[1].lower() != digest:
        os.remove(tmp)
        raise SystemExit("上游 digest 不一致：%s != %s" % (digest, expected))

    # 替换本地安装器
    os.replace(tmp, ASSET_PATH)

    # 更新 SHA256SUMS
    with open(SHA_PATH, "w", encoding="ascii") as f:
        f.write("%s  %s\n" % (digest, ASSET_NAME))

    # 更新 README 中的 size / sha256 说明
    if os.path.isfile(README_PATH):
        text = open(README_PATH, "r", encoding="utf-8").read()
        text = re.sub(r"(sha256\s*=\s*)[0-9a-fA-F]{64}", r"\g<1>" + digest, text)
        text = re.sub(r"(size\s*=\s*)\d+", r"\g<1>" + str(len(blob)), text)
        open(README_PATH, "w", encoding="utf-8").write(text)

    print("同步完成:", ASSET_NAME)
    print("大小    :", len(blob))
    print("SHA256  :", digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
