# G7615 V1 Syzygy M6.19-OPEN U-Boot 一键安装

适用于 **ZTE ZXHN G7615 V1（ZX279132，CT / CU / CMCC）**，在原厂固件已开启 Telnet 的前提下，一键写入 **Syzygy M6.19-OPEN 双槽不死 U-Boot**。

本仓库做两件事：**1) 原厂固件开启并固定 Telnet；2) 安装 Syzygy U-Boot**。不包含固件刷写，固件刷写请在进入 Syzygy Web 恢复台后单独进行。

> **源仓库**：[ASDguy9527/Syzygy](https://github.com/ASDguy9527/Syzygy)  
> **U-Boot 源码分支**：[ASDguy9527/Syzygy/tree/uboot](https://github.com/ASDguy9527/Syzygy/tree/uboot)  
> **发布版本**：[uboot-m6.19-20261222](https://github.com/ASDguy9527/Syzygy/releases/tag/uboot-m6.19-20261222)  
> 本仓库仅做安装器同步与一键安装脚本封装；U-Boot 本体及安装器版权归 Syzygy 项目所有。

## 文件

```text
G7615_Tool.exe                  # 单文件 EXE：Telnet + U-Boot + 同步 + 校验
g7615-install-uboot-20261222    # ARM64 静态安装器（991224 字节）
install_syzygy_uboot.py         # 一键脚本：HTTP 服务 + Telnet + check + flash
zteOnu.exe                      # zteOnu v0.1.3，用于原厂固件开启 Telnet
enable_telnet_g7615.py          # 开启并固定 Telnet 的一键脚本
sync_uboot.py                   # 从上游 Release 自动同步安装器并更新校验值
.github/workflows/sync-uboot.yml # GitHub Actions 定时同步
g7615_all_in_one.py             # EXE 的入口源码
README.md
```

`install_syzygy_uboot.py`、`enable_telnet_g7615.py` 与 `sync_uboot.py` 的注释、提示和错误信息均为中文，按步骤说明。

校验值：

```text
g7615-install-uboot-20261222
size   = 991224
sha256 = c9fe0c473b9aa334bb09214a4545d339030b681c8d0fb55001b67cf5db74dee5

zteOnu.exe
size   = 7547904
sha256 = a8e6cd7b113428a6043ec5e8c065a06222140fda9616c2708d254643fa40492a

G7615_Tool.exe
size   = 11540680
sha256 = 2fd09f674d7e2a6dd9f145fdc669e9c8941b10f30b320e940037436e1c4db38b
```

## 前提

- G7615 V1 原厂固件已开启 Telnet，默认 `192.168.1.1:23`
- 默认账号 `root`，密码 `Zte521`
- 电脑网线直连光猫 LAN 口，电脑能访问 `192.168.1.1:23`
- 使用 `G7615_Tool.exe` 不需要 Python
- 直接运行 `.py` 脚本需要 Python 3.10–3.12（脚本使用标准库 `telnetlib`）
- Windows / Linux / macOS 均可（EXE 为 Windows x64）

## 单文件 EXE（推荐）

直接双击：

```text
G7615_Tool.exe
```

菜单：

```text
[1] 开启并固定 Telnet（原厂固件）
[2] 安装 Syzygy M6.19-OPEN U-Boot（原厂固件）
[3] 从 GitHub 同步 U-Boot 安装器
[4] 查看本地文件与 SHA256
[5] 备份原厂分区（Telnet + /www/zbak）
[6] 校验本地备份
[0] 退出
```

EXE 已内置：

```text
zteOnu.exe
g7615-install-uboot-20261222
```

不需要安装 Python，适用于 Windows 10/11 x64。

校验：

```text
G7615_Tool.exe
size   = 11540680
sha256 = 2fd09f674d7e2a6dd9f145fdc669e9c8941b10f30b320e940037436e1c4db38b
```

## 备份原厂分区（EXE 菜单 5）

在 EXE 中选择：

```text
[5] 备份原厂分区（Telnet + /www/zbak）
```

脚本会：

1. Telnet 登录原厂系统
2. 读取 `cat /proc/mtd`
3. 列出全部分区
4. 提供三种范围：

```text
[1] 只读/校准分区（自动跳过 kernel/rootfs/plugin_data 等大分区）
[2] 全部 mtd1..mtd13（不含 mtd0 whole flash）
[3] 自定义（输入 mtd 序号，例如 1,2,3,4,5,8）
```

5. 在设备上执行：

```bash
dd if=/dev/mtdX of=/tmp/zbak-mtdX-name.bin 2>/dev/null
mkdir -p /www/zbak
cp /tmp/zbak-mtdX-name.bin /www/zbak/mtdX-name.bin && sync
rm -f /tmp/zbak-mtdX-name.bin
```

6. 从 `http://192.168.1.1/zbak/` 拉取文件
7. 保存到本地：

```text
backup\G7615_YYYYMMDD_HHMMSS\
```

8. 生成 `manifest.json`，记录每个分区的：

```text
index / name / expected_size / size / size_ok / file / md5 / sha256
```

9. 全部完成后清理设备上的 `/www/zbak`

10. 自动校验本地备份的大小、MD5、SHA256

### 校验本地备份

菜单：

```text
[6] 校验本地备份
```

会遍历 `backup\G7615_*\manifest.json`，检查：

- 文件是否存在
- 实际大小与 `expected_size` 是否一致
- MD5 是否一致
- SHA256 是否一致

### 说明

- `[1]` 会自动跳过 `kernel`、`rootfs`、`rootfs_data`、`plugin_data`、`framework`、`oem_kernel1/2` 等大分区
- 默认会备份 `u-boot`、`others`、`parameter tags`、`wlan`、`usercfg`、`dbus`、`bootmeta`、`wlan_ext`、`bbt_reserved` 等只读/校准分区
- `mtd0` 是整片 256 MiB Flash，不建议默认备份
- `[2]` 全部分区体积较大，`/www` 空间可能不足；优先用 `[1]` 或 `[3]` 自定义
- 备份文件只写入本地 `backup\` 目录，不会修改设备分区
- 备份逻辑参考 `ZWRT多机型刷机工具` 的 `backup_parts` / `_pull_backup_from_device` / `_verify_backup_dir`

## 开启并固定 Telnet（原厂固件）

适用于 **尚未刷机、仍运行中兴原厂固件** 的 G7615。已刷 ZWRT / Syzygy 的系统请使用 SSH，不要运行本步骤。

### 前提

- 原厂 Web 管理页可访问
- 工厂账号默认 `telecomadmin` / `nE7jA%5m`
- 电脑网线直连光猫 LAN 口
- 同目录有 `zteOnu.exe`

### 一键执行

```bash
python enable_telnet_g7615.py --ip 192.168.1.1
```

脚本会：

1. 校验 `zteOnu.exe` 的 SHA256
2. 自动探测 Web 端口 `8080` / `80`
3. 执行：

```bash
zteOnu.exe -i 192.168.1.1 --port 8080 --telnet
```

4. 先开临时 Telnet 并用临时账号验证
5. 验证通过后写入永久 Telnet：

```text
用户名：root
密码：Zte521
```

6. 如果 `--telnet` 未生效，自动改用：

```bash
zteOnu.exe -i 192.168.1.1 --port 8080 --telnet-restart
```

7. 检查 23 端口并提示登录命令

### 手动执行

```bash
zteOnu.exe -i 192.168.1.1 --port 8080 --telnet
```

不重启，直接重启 `telnetd` 服务，写入永久配置。

如果失败：

```bash
zteOnu.exe -i 192.168.1.1 --port 8080 --telnet-restart
```

写入配置并重启设备。

### 指定网卡或 MAC

```bash
zteOnu.exe -i 192.168.1.1 --port 8080 --iface "以太网" --telnet
zteOnu.exe -i 192.168.1.1 --port 8080 --mac 00:07:29:55:35:57 --telnet
```

### 验证

```bash
telnet 192.168.1.1 23
```

登录：

```text
login: root
password: Zte521
```

### 常见问题

```text
CheckLoginAuth 401
  → 工厂账号或密码不对；确认 telecomadmin 密码，或加 -u/-p 指定

连续 3 次失败
  → 等 60 秒，光猫会临时锁定 Web 登录

telnet verification failed
  → 客户端 MAC 不匹配；用 --iface 或 --mac，并让电脑直连光猫

webFac 404 / 连接拒绝
  → 换 --port 80；仍不行说明固件未开 webFac
```

## 一键安装

```bash
python install_syzygy_uboot.py --host 192.168.1.1 --uboot-ip 192.168.113.1
```

脚本会：

1. 校验 `g7615-install-uboot-20261222` 的 SHA256
2. 在本机 `0.0.0.0:8000` 启动临时 HTTP 服务
3. Telnet 登录原厂系统
4. 在设备上执行：

```bash
wget -O /tmp/g7615-install-uboot http://<PC_IP>:8000/g7615-install-uboot-20261222
chmod +x /tmp/g7615-install-uboot
/tmp/g7615-install-uboot check
```

5. 看到 `DRY-RUN PASSED` 后，执行：

```bash
/tmp/g7615-install-uboot --ip 192.168.113.1 --flash --reboot
```

6. 设备自动重启，写入双槽 U-Boot

非交互模式：

```bash
python install_syzygy_uboot.py --yes
```

指定本机 IP：

```bash
python install_syzygy_uboot.py --pc-ip 192.168.1.100
```

## 手动执行（不用脚本）

电脑开一个 HTTP 服务，目录放 `g7615-install-uboot-20261222`：

```bash
python -m http.server 8000
```

Telnet 登录光猫：

```bash
telnet 192.168.1.1
```

执行：

```bash
wget -O /tmp/g7615-install-uboot http://192.168.1.100:8000/g7615-install-uboot-20261222
chmod +x /tmp/g7615-install-uboot
/tmp/g7615-install-uboot check
/tmp/g7615-install-uboot --ip 192.168.113.1 --flash --reboot
```

`check` 是只读预检，不会写 Flash。必须看到：

```text
=== DRY-RUN PASSED (0 bytes written to Flash) ===
```

再执行 `--flash`。

## 安装完成

设备重启后，U-Boot 恢复台地址：

```text
http://192.168.113.1/
```

默认恢复 IP 是 `192.168.113.1`；如果安装时用了 `--ip` 指定别的地址，以指定值为准。

恢复台支持：

- 上传并刷写 `sysupgrade.bin`
- 查看/备份分区
- 双槽 U-Boot 自升级
- NAND 健康检查
- 恢复原厂引导

## 再次进入恢复台

- 断电，按住 **RESET** 或 **WPS** 键上电，保持到红灯快闪后松开
- 或系统内执行 Syzygy 的恢复命令（如果固件提供 `syzygy-bootctl`）

## 回退原厂 U-Boot

安装器支持 `--rollback`：

```bash
/tmp/g7615-install-uboot --rollback /tmp/mtd1-stock-backup.bin
```

`--flash` 时默认会把原厂 `mtd1` 备份到 `/tmp/mtd1-stock-backup.bin`；如果设备重启后该文件还在，可以直接用它回退。

## 常见问题

### `wget: not found`

原厂固件通常带 `wget`；如果没有，可用 `curl`：

```bash
curl -o /tmp/g7615-install-uboot http://192.168.1.100:8000/g7615-install-uboot-20261222
```

### 脚本连不上 Telnet

确认：

```text
电脑 IP 与光猫同网段，例如 192.168.1.100/24
光猫 Telnet 已开启
端口 23 可达
账号密码正确
```

### `check` 失败

把完整输出发出来，常见原因：

- 机型不是 G7615 V1（ZX279132）
- 原厂 `mtd1` 已经被改过
- 当前不是原厂 U-Boot
- 分区/ECC 状态异常

### 安装后无法进入 `192.168.113.1`

确认电脑网卡是 `192.168.113.100/24`，或给网卡加一个 `192.168.113.x` 地址。也可以断电按住 RESET/WPS 重新进入恢复台。

## 自动同步

仓库带 GitHub Actions 工作流，每天 03:00 UTC 自动从上游同步：

```text
ASDguy9527/Syzygy
release: uboot-m6.19-20261222
asset:   g7615-install-uboot-20261222
```

同步脚本：

```bash
python sync_uboot.py
```

脚本会：

1. 读取上游 release asset
2. 下载 `g7615-install-uboot-20261222`
3. 校验大小与上游 `digest`
4. 覆盖本地安装器
5. 更新 `SHA256SUMS`
6. 更新 `README.md` 中的 `size` / `sha256`

工作流文件：

```text
.github/workflows/sync-uboot.yml
```

也可以在 GitHub Actions 页面手动点 **Run workflow**。

## 来源

- **U-Boot 本体 / 安装器**：<https://github.com/ASDguy9527/Syzygy>
- **U-Boot 开源源码**：<https://github.com/ASDguy9527/Syzygy/tree/uboot>
- **M6.19-OPEN 发布**：<https://github.com/ASDguy9527/Syzygy/releases/tag/uboot-m6.19-20261222>
- **ZWRT 固件项目**：<https://github.com/fxfall/ZWRT>
- **zteOnu（开启 Telnet 工具）**：<https://github.com/Septrum101/zteOnu>
- **本仓库**：只包含安装器副本、校验值、一键安装脚本与教程

## 发布到 GitHub

```bash
cd g7615_zwrt_tool
git init
git add .
git commit -m "Add G7615 V1 Syzygy M6.19 U-Boot one-click installer"
git branch -M main
git remote add origin https://github.com/<your-name>/g7615-syzygy-uboot.git
git push -u origin main
```

建议在 GitHub Releases 里同时上传 `g7615-install-uboot-20261222`，并在 README 顶部写清楚 SHA256。
