# DSTCamp U盘迁移助手（第一版）

适用 Windows 10/11 与 DSTCamp 2.2.0。默认目标目录：D:\DST_Portable。

## 构建与下载
源码提交后，GitHub Actions 会在 Windows Runner 编译独立 EXE。进入仓库 Actions，打开 Build DST USB Migrator，下载名为 DST_USB_Migrator-Windows-x64 的 artifact ZIP，解压后运行 EXE。

## 使用顺序
1. 停止所有 DSTCamp 世界，并退出 DSTCamp、Steam 和饥荒。
2. 插入 U盘，确认盘符为 D:。
3. 启动工具，核对路径。DSTCamp 数据默认 %APPDATA%\DSTCamp；客户端存档默认 %USERPROFILE%\Documents\Klei\DoNotStarveTogether。如果 Documents 被 OneDrive 重定向，请用浏览按钮选择真实目录。
4. 如果知道 DSTCamp 当前服务器存档目录，在服务器存档目录中选择它；不知道时先留空，之后在 DSTCamp 设置中查看。
5. 点击复制并校验到U盘。程序对复制文件执行 SHA-256 校验，原始目录不会被删除或改名。
6. 副本校验成功后，如确实需要让程序从 U盘读取 DSTCamp 配置或客户端存档，可分别点击建立联接。程序会把原目录改名为带时间戳的备份，再建立 Windows 目录联接。
7. 服务器存档路径需要在 DSTCamp 自身的“设置 → 服务器存档目录…”中手动改为 U盘中的 ServerSaves（前提是复制时选择了服务器源目录）。

## 安全说明
- 第一版不会自动删除源数据，也不会自动改写 DSTCamp 私有配置格式。
- 目录联接依赖 U盘盘符和路径稳定；拔掉 U盘后对应目录将不可用。
- 若要恢复：关闭相关程序，把当前联接路径删除（仅删除联接本身，不要递归删除目标数据），再把带时间戳的 _before_USB_ 原目录改回原名。
- 请在另一块硬盘或云端额外保留备份。U盘损坏可能导致迁移副本丢失。
- security 目录可能包含令牌和密钥，不要公开分享 U盘内容。
