# -*- coding: utf-8 -*-
"""DST USB Migrator - safe copy, SHA-256 verification and optional Windows junctions."""
from __future__ import annotations
import os, shutil, hashlib, subprocess, threading, re
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APPDATA = Path(os.environ.get("APPDATA", "")) / "DSTCamp"
CLIENT_ROOT = Path.home() / "Documents" / "Klei" / "DoNotStarveTogether"
_account_dirs = sorted((p for p in CLIENT_ROOT.iterdir() if p.is_dir() and p.name.isdigit()), key=lambda p: p.name) if CLIENT_ROOT.is_dir() else []
CLIENT = _account_dirs[0] if len(_account_dirs) == 1 else CLIENT_ROOT
DEFAULT_ROOT = Path(r"D:\DST_Portable")

def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def files_under(root: Path):
    for current, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(current) / d).is_symlink()]
        for name in files:
            p = Path(current) / name
            if not p.is_symlink():
                yield p

def copy_verified(src: Path, dst: Path, say):
    src = src.expanduser().resolve()
    if not src.is_dir():
        raise RuntimeError(f"找不到源目录：{src}")
    if dst.exists():
        raise RuntimeError(f"目标已存在，为防止覆盖已停止：{dst}")
    dst.mkdir(parents=True)
    count = 0
    for source in files_under(src):
        rel = source.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if source.stat().st_size != target.stat().st_size or file_hash(source) != file_hash(target):
            raise RuntimeError(f"SHA-256 校验失败：{rel}")
        count += 1
        if count % 100 == 0:
            say(f"已复制并校验 {count} 个文件…")
    say(f"校验通过：{count} 个文件")
    return count

def make_junction(source: Path, target: Path, say):
    source, target = source.expanduser(), target.expanduser()
    if not source.is_dir() or source.is_symlink():
        raise RuntimeError(f"原目录不存在或已经是链接：{source}")
    if not target.is_dir():
        raise RuntimeError(f"U盘目标目录不存在：{target}")
    backup = source.with_name(source.name + "_before_USB_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    source.rename(backup)
    try:
        cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(source), str(target)],
                            capture_output=True, text=True, errors="replace")
        if cp.returncode != 0 or not source.exists():
            raise RuntimeError((cp.stdout or "") + (cp.stderr or "") or "mklink 失败")
    except Exception as exc:
        if not source.exists():
            backup.rename(source)
        raise RuntimeError(f"建立联接失败。原目录备份位置：{backup}。原因：{exc}")
    say(f"目录联接已建立：{source} -> {target}")
    say(f"原始目录保留在：{backup}")
    return backup

class Migrator(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DST U盘迁移助手")
        self.geometry("900x700")
        self.minsize(780, 600)
        self.root_var = tk.StringVar(value=str(DEFAULT_ROOT))
        self.app_var = tk.StringVar(value=str(APPDATA))
        self.client_var = tk.StringVar(value=str(CLIENT))
        self.server_var = tk.StringVar(value=str(CLIENT_ROOT))
        self.program_var = tk.StringVar()
        self.busy = False
        self.build()
        self.say("第一版：安全复制 + SHA-256 校验 + 可选目录联接。不会删除原始数据。")
        self.say("操作前请停止 DSTCamp 服务器，并退出 DSTCamp、Steam 和饥荒。")

    def build(self):
        pad = {"padx": 10, "pady": 5}
        ttk.Label(self, text="DST U盘迁移助手", font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w", **pad)
        ttk.Label(self, text="默认目标 D:\\DST_Portable。请核对路径；迁移前关闭相关程序。",
                  foreground="#9b3b16").pack(anchor="w", **pad)
        self.pathrow("U盘目标根目录", self.root_var, self.pick_root)
        self.pathrow("DSTCamp配置目录", self.app_var, self.pick_app)
        self.pathrow("游戏本地存档目录", self.client_var, self.pick_client)
        self.pathrow("服务器存档根目录（自动识别 Cluster_*）", self.server_var, self.pick_server)
        self.filepathrow("DSTCamp.exe（可选）", self.program_var, self.pick_program)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Button(bar, text="扫描目录", command=self.scan).pack(side="left", padx=4)
        ttk.Button(bar, text="复制并校验到U盘", command=self.copy).pack(side="left", padx=4)
        ttk.Button(bar, text="建立DSTCamp配置联接", command=lambda: self.link("app")).pack(side="left", padx=4)
        ttk.Button(bar, text="建立客户端存档联接", command=lambda: self.link("client")).pack(side="left", padx=4)
        ttk.Button(bar, text="打开U盘目录", command=self.open_root).pack(side="left", padx=4)
        self.status = ttk.Label(self, text="就绪"); self.status.pack(anchor="w", **pad)
        self.out = tk.Text(self, wrap="word", font=("Consolas", 9))
        self.out.pack(fill="both", expand=True, padx=10, pady=8)

    def pathrow(self, label, var, cmd):
        row = ttk.Frame(self); row.pack(fill="x", padx=10, pady=3)
        ttk.Label(row, text=label, width=23).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=5)
        ttk.Button(row, text="浏览…", command=cmd).pack(side="left")

    def say(self, msg):
        self.after(0, lambda: (self.out.insert("end", msg + "\n"), self.out.see("end")))

    def pick_root(self):
        p = filedialog.askdirectory(initialdir=self.root_var.get() or "D:\\")
        if p: self.root_var.set(p)
    def pick_app(self):
        p = filedialog.askdirectory(initialdir=self.app_var.get())
        if p: self.app_var.set(p)
    def pick_client(self):
        p = filedialog.askdirectory(initialdir=str(CLIENT.parent))
        if p: self.client_var.set(p)
    def pick_server(self):
        p = filedialog.askdirectory()
        if p: self.server_var.set(p)
    def filepathrow(self, label, var, cmd):
        row = ttk.Frame(self); row.pack(fill="x", padx=10, pady=3)
        ttk.Label(row, text=label, width=23).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=5)
        ttk.Button(row, text="选择EXE…", command=cmd).pack(side="left")
    def pick_program(self):
        p = filedialog.askopenfilename(filetypes=[("Windows 程序", "*.exe"), ("所有文件", "*.*")])
        if p: self.program_var.set(p)

    def scan(self):
        for label, raw in (("U盘", self.root_var.get()), ("DSTCamp", self.app_var.get()),
                           ("客户端", self.client_var.get()), ("服务器", self.server_var.get())):
            if not raw:
                self.say(f"{label}：未指定"); continue
            p = Path(raw)
            self.say(f"{label}：{'存在' if p.is_dir() else '不存在'} — {p}")

    def run_bg(self, fn):
        if self.busy: return
        self.busy = True
        self.status.config(text="正在处理…")
        def work():
            try: fn()
            except Exception as e:
                self.say("错误：" + str(e))
                self.after(0, lambda err=str(e): messagebox.showerror("操作失败", err))
            finally:
                self.busy = False
                self.after(0, lambda: self.status.config(text="就绪"))
        threading.Thread(target=work, daemon=True).start()

    def copy(self):
        if not messagebox.askyesno("确认", "请确认 DSTCamp、Steam、饥荒和服务器均已退出。继续复制？"):
            return
        def work():
            root = Path(self.root_var.get())
            if root.drive.upper() != "D:" or not Path("D:\\\\").exists():
                raise RuntimeError("请确认 U盘已连接且目标目录位于 D: 盘。")
            root.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            jobs = [("DSTCamp_Data", Path(self.app_var.get())),
                    ("ClientSaves", Path(self.client_var.get()))]
            for name, src in jobs:
                if not src.is_dir():
                    self.say(f"跳过：源目录不存在 {src}"); continue
                dst = root / name
                if dst.exists(): dst = root / f"{name}_{stamp}"
                self.say(f"开始复制：{src} -> {dst}")
                copy_verified(src, dst, self.say)
            # Copy only Cluster_<number> world folders from the server save root.
            if self.server_var.get().strip():
                server_root = Path(self.server_var.get())
                if not server_root.is_dir():
                    raise RuntimeError(f"服务器存档根目录不存在：{server_root}")
                clusters = [x for x in server_root.iterdir() if x.is_dir() and re.fullmatch(r"Cluster_\\d+", x.name)]
                clusters.sort(key=lambda x: int(x.name.split("_", 1)[1]))
                if not clusters:
                    raise RuntimeError(f"没有找到 Cluster_数字 世界目录：{server_root}。请检查服务器存档根目录。")
                server_dst = root / "ServerSaves"
                server_dst.mkdir(parents=True, exist_ok=True)
                for cluster in clusters:
                    target = server_dst / cluster.name
                    if target.exists(): target = server_dst / f"{cluster.name}_{stamp}"
                    self.say(f"开始复制世界：{cluster} -> {target}")
                    copy_verified(cluster, target, self.say)
                self.say(f"服务器世界复制完成：共 {len(clusters)} 个 Cluster_数字 目录。")
            if self.program_var.get().strip():
                exe = Path(self.program_var.get())
                if not exe.is_file() or exe.name.lower() != "dstcamp.exe":
                    raise RuntimeError("所选程序必须是 DSTCamp.exe 文件。")
                app_dir = root / "DSTCamp"
                app_dir.mkdir(exist_ok=True)
                exe_target = app_dir / "DSTCamp.exe"
                if exe_target.exists():
                    raise RuntimeError(f"目标程序已存在，为避免覆盖已停止：{exe_target}")
                shutil.copy2(exe, exe_target)
                if file_hash(exe) != file_hash(exe_target):
                    raise RuntimeError("DSTCamp.exe 复制后的 SHA-256 校验失败")
                self.say(f"DSTCamp.exe 已复制并校验：{exe_target}")
            self.say("复制任务完成。源目录未删除、未改名。")
            self.after(0, lambda: messagebox.showinfo("完成", "复制和 SHA-256 校验已完成。请查看日志。"))
        self.run_bg(work)

    def link(self, which):
        if not messagebox.askyesno("高风险操作确认",
            "此操作会把原目录改名保留，再在原位置建立指向U盘的目录联接。\n"
            "请确认已复制并校验成功，且 DSTCamp、Steam、饥荒均已退出。\n继续吗？"):
            return
        def work():
            root = Path(self.root_var.get())
            if which == "app":
                src, dst = Path(self.app_var.get()), root / "DSTCamp_Data"
            else:
                src, dst = Path(self.client_var.get()), root / "ClientSaves"
            if not dst.is_dir():
                raise RuntimeError(f"尚未找到迁移副本：{dst}。请先复制并校验。")
            make_junction(src, dst, self.say)
            self.after(0, lambda: messagebox.showinfo("完成", "目录联接已建立。原始目录已改名保留，请查看日志。"))
        self.run_bg(work)

    def open_root(self):
        p = Path(self.root_var.get()); p.mkdir(parents=True, exist_ok=True)
        os.startfile(str(p))

if __name__ == "__main__":
    Migrator().mainloop()
