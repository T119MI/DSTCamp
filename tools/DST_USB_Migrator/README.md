# DSTCamp U盘便携环境管理器（第二版）

目标：把当前 Windows 电脑上的饥荒联机版游戏文件、DSTCamp 程序与配置、Klei 用户数据（含所有 `Cluster_数字`、`client_save`、客户端 Mod 配置）、Steam 创意工坊 Mod 和游戏自带 `mods` 目录收集到 U 盘。原始文件不会因复制而删除。

## 构建

向 `feature/dst-usb-migrator` 分支推送本目录文件后，GitHub Actions 会用 Windows Runner 和 PyInstaller 构建独立 EXE。进入仓库 Actions，打开 Build DST USB Migrator，下载 `DST_USB_Migrator-Windows-x64` artifact ZIP。

## 第一次迁移（当前电脑）

1. 先停止所有 DSTCamp 服务器，退出 DSTCamp、Steam 和饥荒。
2. 插入 U 盘，打开管理器。默认目标为 `D:\DST_Portable`。
3. 点击“重新扫描”。程序会尝试自动找到 Steam 游戏本体、Workshop 目录、Klei 用户数据中的 `Cluster_数字` 世界目录，以及 DSTCamp 的 `%APPDATA%\DSTCamp` 配置。
4. 在“DSTCamp完整程序目录”选择 DSTCamp.exe 所在的整个程序文件夹（不是只选 exe 文件）。若 Documents 被 OneDrive 重定向，请把“Klei用户数据根目录”改为真实的 `Klei\DoNotStarveTogether` 文件夹。
5. 点击“复制全部并校验”。遇到同名文件时，可选择：
   - 覆盖 U 盘文件；
   - 保留 U 盘旧文件并重命名为 `.before_replace_时间`，再复制新文件；
   - 跳过冲突文件。
   不存在的可选目录会跳过并写入日志。复制后的文件逐个执行 SHA-256 校验。
6. 点击“检查便携环境”，确认游戏启动文件、DSTCamp、Klei 数据和 Workshop 目录状态。

## 在另一台 Windows 电脑使用

1. 目标电脑需要安装 Steam，并登录拥有《饥荒联机版》授权的账号。驱动、系统运行库和 Steam 客户端仍由目标电脑提供；本工具不会复制 Steam 登录凭据。
2. 插入 U 盘，运行 U 盘根目录的管理器，确认路径指向当前 U 盘。
3. 点击“检查便携环境”，再点击“本机启用U盘数据”。此操作会把该电脑的 Klei 用户数据目录、DSTCamp 配置目录，以及检测到的 Steam Workshop 内容目录改为指向 U 盘，并把原目录改名备份。完成后从管理器启动游戏或 DSTCamp。
4. 游戏启动会先打开 Steam 客户端，再启动 U 盘中的游戏可执行文件。若 Steam/游戏校验拒绝启动，需在目标电脑 Steam 中安装或验证游戏一次；不同电脑的运行环境不能保证完全免安装。
5. 拔 U 盘前必须退出游戏、服务器和 DSTCamp。不要在程序运行时拔盘。

## 恢复

在建立过本机目录联接的电脑上，插入同一 U 盘，运行管理器并点击“恢复本机原目录”。程序会核对联接目标，只解除本工具创建的联接，再恢复时间戳备份。若备份不存在或联接目标不匹配，会停止操作并保留记录。

## 目录结构

```
DST_Portable/
  Programs/
    Don't Starve Together/   # 从 Steam 安装目录复制的游戏本体（含游戏 mods）
    DSTCamp/                 # DSTCamp 完整程序目录
  Data/
    DSTCamp/                 # %APPDATA%\DSTCamp
    Klei/DoNotStarveTogether/# Cluster_数字、client_save、客户端 Mod 配置等
    Workshop/322330/         # Steam 创意工坊 Mod
  portable_manifest.json
  host_links.json            # 每台电脑单独生成的 Klei/DSTCamp/Workshop 联接恢复记录
  启动饥荒（先登录Steam）.bat
```

## 重要限制与安全

- 这是“便携数据 + 本机路径接入”方案，不是免 Steam 的绿色版。Steam 客户端、游戏授权、Windows 系统组件和显卡驱动仍依赖目标电脑。
- 第一次在新电脑上使用，必须运行管理器并点击“本机启用U盘数据”；程序会为 Klei、DSTCamp 配置及识别到的 Steam Workshop 路径建立可恢复的目录联接；只插盘不执行此步骤，游戏可能仍读取新电脑自己的 Documents/AppData。
- 目前不会自动迁移 Steam 登录状态、云存档授权、注册表、驱动或所有 Steam 库元数据。
- Workshop 内容复制到 U 盘，但 Steam 订阅状态仍属于 Steam 账号；目标机若需要更新 Mod，应使用同一账号并让 Steam 更新/下载。
- `security` 等配置可能含服务器令牌或密钥。不要把 U 盘内容或配置目录公开分享。
- U 盘损坏会同时影响便携数据，请另做一份离线备份。建议使用高速 USB 3.x SSD/U盘；游戏运行时不要拔出。
- 该版本需在真实 Windows 电脑上做首次端到端测试；构建成功不等于已验证所有硬件和 Steam 环境。
