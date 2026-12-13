# -*- coding: utf-8 -*-
"""DSTCamp USB Portable Manager. Safe copy, conflict policy, reversible per-PC junctions."""
from __future__ import annotations
import os, re, json, shutil, hashlib, subprocess, threading
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APPID = "322330"
DEFAULT = Path(r"D:\DST_Portable")
def get_documents_dir():
    """与 DSTCamp 一样，读取 Windows“文档”特殊文件夹注册表，兼容重定向/OneDrive/其他盘。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            value, _ = winreg.QueryValueEx(key, "Personal")
        path = Path(os.path.expandvars(value))
        if path.is_dir():
            return path
    except (OSError, ImportError):
        pass
    return Path.home() / "Documents"

KLEI = get_documents_dir() / "Klei" / "DoNotStarveTogether"
APPDATA = Path(os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming"))) / "DSTCamp"
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()

def walk_files(root):
    for base,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if not (Path(base)/d).is_symlink()]
        for name in files:
            p=Path(base)/name
            if not p.is_symlink(): yield p

def steam_root_from_registry():
    """复用 DSTCamp 的发现顺序：HKCU SteamPath，而不是猜 Program Files。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            value, _ = winreg.QueryValueEx(key, "SteamPath")
        p=Path(value)
        return p if p.is_dir() else None
    except (OSError, ImportError):
        return None

def steam_libraries():
    """解析 Steam 根目录的 libraryfolders.vdf，拿到全部库；兼容 C:\\storygames\\8007 这类自定义库。"""
    root=steam_root_from_registry()
    if root is None:
        # 只在注册表不可用时做有限兜底；不把 Program Files 当作唯一位置。
        candidates=[]
        for env in ("PROGRAMFILES(X86)","PROGRAMFILES","LOCALAPPDATA"):
            v=os.environ.get(env)
            if v:
                candidates.extend([Path(v)/"Steam",Path(v)/"Programs"/"Steam"])
        root=next((p for p in candidates if p.is_dir()),None)
    if root is None:return []
    vdf=root/"steamapps"/"libraryfolders.vdf"
    libraries=[]
    if vdf.is_file():
        try:
            raw=vdf.read_text(encoding="utf-8",errors="replace")
            for value in re.findall(r'"path"\s*"([^"]+)"',raw):
                p=Path(value.replace("\\\\","\\"))
                if p.is_dir():libraries.append(p)
        except OSError:pass
    libraries.insert(0,root)
    result=[];seen=set()
    for p in libraries:
        key=str(p).casefold()
        if key not in seen:
            seen.add(key);result.append(p)
    return result

def valid_cluster(path):
    """按 DSTCamp 规则：cluster.ini 存在，且至少有一个带 server.ini 的 shard。"""
    if not path.is_dir() or not (path/"cluster.ini").is_file():return False
    try:return any(p.is_dir() and (p/"server.ini").is_file() for p in path.iterdir())
    except OSError:return False

def detect():
    d={"game":"","workshop":"","dstcamp_data":str(APPDATA),"steam":[],"clusters":[],"client_accounts":[]}
    for lib in steam_libraries():
        d["steam"].append(str(lib))
        apps=lib/"steamapps"
        game=apps/"common"/"Don't Starve Together"
        manifest=apps/"appmanifest_322330.acf"
        workshop=apps/"workshop"/"content"/APPID
        # 游戏目录以真实目录/启动文件为准；ACF 仅作附加证据，不能因清单暂时缺失就误判目录无效。
        exe=game/"bin64"/"dontstarve_steam_x64.exe"
        if game.is_dir() and (exe.is_file() or (game/"bin"/"dontstarve_steam.exe").is_file()) and not d["game"]:
            d["game"]=str(game)
        if workshop.is_dir() and not d["workshop"]:
            d["workshop"]=str(workshop)
    if KLEI.is_dir():
        try:
            for p in sorted(KLEI.iterdir()):
                if valid_cluster(p):d["clusters"].append(str(p))
                elif p.is_dir() and p.name.isdigit() and not (p/"modinfo.lua").exists():
                    # DSTCamp 将用户账号目录下的 Cluster 识别为客户端本地存档；
                    # 整个账号目录同时包含 client_save/mod_config_data，必须整体迁移。
                    d["client_accounts"].append(str(p))
        except OSError:pass
    return d

def copy_tree(src,dst,policy,log):
    if not src.is_dir():
        log(f"跳过不存在的可选目录：{src}"); return 0
    src=src.resolve()
    try:
        if dst.resolve()==src: raise RuntimeError("源目录和目标目录相同，已停止以防覆盖源文件。")
    except FileNotFoundError: pass
    count=0
    for s in walk_files(src):
        rel=s.relative_to(src); t=dst/rel
        t.parent.mkdir(parents=True,exist_ok=True)
        if t.exists():
            if policy=="skip": continue
            if policy=="backup":
                b=t.with_name(t.name+".before_replace_"+STAMP)
                n=1
                while b.exists(): b=t.with_name(t.name+f".before_replace_{STAMP}_{n}");n+=1
                t.rename(b)
        shutil.copy2(s,t)
        if s.stat().st_size!=t.stat().st_size or digest(s)!=digest(t):
            raise RuntimeError(f"SHA-256校验失败：{rel}")
        count+=1
        if count%100==0: log(f"{src.name}：已校验 {count} 个文件")
    log(f"完成 {src}：复制并校验 {count} 个文件")
    return count

def save_json(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(p)

def junction(path):
    try: return path.is_symlink() or bool(path.stat().st_file_attributes & 0x400)
    except (OSError,AttributeError): return path.is_symlink()

def link_dir(src,dst):
    src,dst=src.absolute(),dst.absolute()
    if not dst.is_dir(): raise RuntimeError(f"U盘目标目录不存在：{dst}")
    if src.exists() and junction(src):
        if src.resolve()==dst.resolve(): return None
        raise RuntimeError(f"原路径已是其他链接，拒绝改动：{src}")
    backup=None
    if src.exists():
        if not src.is_dir(): raise RuntimeError(f"原路径不是文件夹：{src}")
        backup=src.with_name(src.name+"_before_DST_USB_"+STAMP)
        src.rename(backup)
    src.parent.mkdir(parents=True,exist_ok=True)
    r=subprocess.run(["cmd","/c","mklink","/J",str(src),str(dst)],capture_output=True,text=True,errors="replace")
    if r.returncode or not src.exists():
        if backup and backup.exists() and not src.exists(): backup.rename(src)
        raise RuntimeError((r.stdout or "")+(r.stderr or "") or f"建立联接失败：{src}")
    return {"source":str(src),"target":str(dst),"backup":str(backup) if backup else None}

def unlink_restore(item):
    src=Path(item["source"]); dst=Path(item["target"])
    backup=Path(item["backup"]) if item.get("backup") else None
    if not src.exists() or not junction(src) or src.resolve()!=dst.resolve():
        raise RuntimeError(f"联接状态与记录不符，未改动：{src}")
    if backup:
        if not backup.is_dir(): raise RuntimeError(f"原始备份找不到：{backup}")
        subprocess.run(["cmd","/c","rmdir",str(src)],check=True,capture_output=True,text=True)
        backup.rename(src)
    else:
        subprocess.run(["cmd","/c","rmdir",str(src)],check=True,capture_output=True,text=True)

class App(tk.Tk):
    def __init__(self):
        super().__init__();self.title("DSTCamp U盘便携环境管理器")
        self.geometry("1020x760");self.minsize(900,650);self.busy=False
        self.rootv=tk.StringVar(value=str(DEFAULT));self.gamev=tk.StringVar()
        self.workv=tk.StringVar();self.dstcampv=tk.StringVar()
        self.appv=tk.StringVar(value=str(APPDATA));self.kleiv=tk.StringVar(value=str(KLEI))
        self.build();self.scan()
        self.say("目标是把游戏、DSTCamp、存档、MOD和配置集中到U盘。先扫描、核对，再复制。")
        self.say("跨电脑仍需目标电脑安装并登录Steam，且账号拥有饥荒联机版授权。")

    def build(self):
        pad={"padx":9,"pady":4}
        ttk.Label(self,text="DSTCamp U盘便携环境管理器",font=("Microsoft YaHei UI",18,"bold")).pack(anchor="w",**pad)
        ttk.Label(self,text="停止服务器并退出游戏、DSTCamp、Steam后再迁移。原始文件不会主动删除。",foreground="#9b3b16").pack(anchor="w",**pad)
        for label,var in [("U盘根目录",self.rootv),("游戏本体目录（自动扫描）",self.gamev),
            ("Steam创意工坊MOD目录",self.workv),("DSTCamp完整程序目录",self.dstcampv),
            ("DSTCamp配置数据",self.appv),("Klei用户数据根目录",self.kleiv)]:
            f=ttk.Frame(self);f.pack(fill="x",padx=10,pady=3)
            ttk.Label(f,text=label,width=27).pack(side="left")
            ttk.Entry(f,textvariable=var).pack(side="left",fill="x",expand=True,padx=5)
            ttk.Button(f,text="浏览…",command=lambda v=var:self.pick(v)).pack(side="left")
        bar=ttk.Frame(self);bar.pack(fill="x",**pad)
        actions=[("重新扫描",self.scan),("复制全部并校验",self.copy_all),("本机启用U盘数据",self.enable),
            ("恢复本机原目录",self.restore),("检查便携环境",self.check),("打开U盘目录",self.open_root),
            ("启动饥荒",self.launch_game),("启动DSTCamp",self.launch_dstcamp)]
        for label,fn in actions: ttk.Button(bar,text=label,command=fn).pack(side="left",padx=2,pady=2)
        self.status=ttk.Label(self,text="就绪");self.status.pack(anchor="w",**pad)
        self.log=tk.Text(self,wrap="word",font=("Consolas",9));self.log.pack(fill="both",expand=True,padx=10,pady=8)

    def pick(self,var):
        p=filedialog.askdirectory(initialdir=var.get() or str(Path.home()))
        if p: var.set(p)
    def say(self,msg):
        self.after(0,lambda:(self.log.insert("end",msg+"\n"),self.log.see("end")))
    def run(self,fn):
        if self.busy:return
        self.busy=True;self.status.config(text="正在处理…")
        def worker():
            try:fn()
            except Exception as e:
                self.say("错误："+str(e));self.after(0,lambda x=str(e):messagebox.showerror("操作失败",x))
            finally:self.busy=False;self.after(0,lambda:self.status.config(text="就绪"))
        threading.Thread(target=worker,daemon=True).start()

    def scan(self):
        d=detect()
        for k,v in d.items(): self.say(f"扫描 {k}: {v}")
        if d["game"]:self.gamev.set(d["game"])
        if d["workshop"]:self.workv.set(d["workshop"])
        if d["clusters"]:self.say(f"按 DSTCamp 规则识别 {len(d['clusters'])} 个有效服务器存档（cluster.ini + shard/server.ini）。")
        if d.get("client_accounts"):self.say(f"识别 {len(d['client_accounts'])} 个客户端账号目录（将连同 client_save/mod_config_data 一起迁移）。")
        if not d["game"]:self.say("未找到游戏本体，请浏览选择 SteamLibrary/steamapps/common/Don't Starve Together。")
        if not d["workshop"]:self.say("未找到创意工坊目录；没有订阅MOD时可忽略。")

    def conflict_policy(self):
        w=tk.Toplevel(self);w.title("文件冲突处理");w.transient(self);w.grab_set()
        ttk.Label(w,text="U盘已有同名文件。请选择本次所有冲突的处理方式：",padding=12).pack()
        result={"v":None}
        row=ttk.Frame(w,padding=10);row.pack()
        for label,value in [("覆盖U盘文件","overwrite"),("保留旧文件并重命名","backup"),("跳过冲突文件","skip"),("取消",None)]:
            ttk.Button(row,text=label,command=lambda v=value:(result.update(v=v),w.destroy())).pack(side="left",padx=4)
        w.wait_window();return result["v"]

    def copy_all(self):
        if not messagebox.askyesno("开始迁移","请确认所有服务器、DSTCamp、Steam和饥荒均已退出。现在开始复制吗？"):return
        root=Path(self.rootv.get())
        data=root/"Data";programs=root/"Programs"
        raw_jobs=[
            ("DSTCamp配置",self.appv.get(),data/"DSTCamp"),
            ("Klei数据（含Cluster_数字、client_save及客户端Mod配置）",self.kleiv.get(),data/"Klei"/"DoNotStarveTogether"),
            ("游戏本体（含游戏自带mods目录）",self.gamev.get(),programs/"Don't Starve Together"),
            ("Steam创意工坊MOD",self.workv.get(),data/"Workshop"/APPID),
            ("DSTCamp完整程序",self.dstcampv.get(),programs/"DSTCamp")]
        jobs=[]
        for label,raw,dst in raw_jobs:
            if not raw.strip():
                self.say(f"未指定可选项目，跳过：{label}");continue
            src=Path(raw)
            if not src.is_dir():
                self.say(f"源目录不存在，跳过：{label} — {src}");continue
            jobs.append((label,src,dst))
        # Only ask about conflicts when at least one same-relative-path file already exists.
        has_conflicts=False
        for label,src,dst in jobs:
            if not dst.is_dir():continue
            for s in walk_files(src):
                if (dst/s.relative_to(src)).exists():
                    has_conflicts=True;break
            if has_conflicts:break
        policy=self.conflict_policy() if has_conflicts else "overwrite"
        if policy is None:return
        def work():
            root.mkdir(parents=True,exist_ok=True)
            total=0
            for label,src,dst in jobs:
                if label.startswith("Klei"):
                    n=sum(1 for p in src.iterdir() if p.is_dir() and re.fullmatch(r"Cluster_\d+",p.name))
                    self.say(f"服务器世界扫描：找到 {n} 个 Cluster_数字。")
                self.say(f"开始复制：{label}")
                total+=copy_tree(src,dst,policy,self.say)
            manifest={"version":2,"created":datetime.now().isoformat(timespec="seconds"),
                "game":str(programs/"Don't Starve Together"),"dstcamp":str(programs/"DSTCamp"),
                "dstcamp_data":str(data/"DSTCamp"),"klei":str(data/"Klei"/"DoNotStarveTogether"),
                "workshop":str(data/"Workshop"/APPID),"policy":policy}
            save_json(root/"portable_manifest.json",manifest)
            bat = "\r\n".join([
                "@echo off",
                'set "ROOT=%~dp0"',
                'set "GAME=%ROOT%Programs\\\\Don\'t Starve Together\\\\bin64\\\\dontstarve_steam_x64.exe"',
                'if not exist "%GAME%" echo 未找到游戏文件，请先复制游戏本体。 & pause & exit /b 1',
                'start "" "steam://open/main"',
                "timeout /t 8 /nobreak >nul",
                'start "" "%GAME%"'
            ]) + "\r\n"
            (root/"启动饥荒（先登录Steam）.bat").write_text(bat,encoding="utf-8")
            self.say(f"迁移完成：共复制并校验 {total} 个文件。")
            self.say("Klei目录保留所有Cluster_数字和client_save；Workshop与游戏本地mods均单独纳入。")
            self.say("目标电脑仍需Steam客户端、有效授权及系统依赖。")
            self.after(0,lambda:messagebox.showinfo("迁移完成","复制及SHA-256校验完成。请点击“检查便携环境”。"))
        self.run(work)

    def get_manifest(self):
        p=Path(self.rootv.get())/"portable_manifest.json"
        if not p.is_file():raise RuntimeError("U盘中没有 portable_manifest.json，请先复制。")
        return json.loads(p.read_text(encoding="utf-8"))

    def enable(self):
        if not messagebox.askyesno("启用本机U盘数据","会把本机Klei用户数据和DSTCamp配置目录改为指向U盘；原目录改名备份。以后拔掉U盘前必须退出相关程序。继续？"):return
        def work():
            m=self.get_manifest();root=Path(self.rootv.get());records=[]
            pairs=[(Path(self.kleiv.get()),Path(m["klei"])),(Path(self.appv.get()),Path(m["dstcamp_data"]))]
            libraries=steam_libraries()
            chosen=next((lib for lib in libraries if (lib/"steamapps"/"appmanifest_322330.acf").is_file()), libraries[0] if libraries else None)
            if chosen:
                pairs.append((chosen/"steamapps"/"workshop"/"content"/APPID,Path(m["workshop"])))
                self.say(f"Steam Workshop联接目标：{chosen}")
            else:
                self.say("未发现Steam库目录，暂不建立Workshop联接；可先在目标电脑安装/启动Steam后重新操作。")
            for src,dst in pairs:
                if dst.is_dir():
                    item=link_dir(src,dst)
                    if item:records.append(item);self.say(f"已联接：{src} -> {dst}")
                else:self.say(f"可选目标不存在，跳过：{dst}")
            p=root/"host_links.json"
            old=json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"links":[]}
            old["links"].extend(records);save_json(p,old)
            self.after(0,lambda:messagebox.showinfo("完成","本机数据已指向U盘。需要恢复时使用“恢复本机原目录”。"))
        self.run(work)

    def restore(self):
        if not messagebox.askyesno("恢复本机原目录","先退出DSTCamp、Steam、饥荒和服务器。将解除本工具建立的联接并恢复原目录。继续？"):return
        def work():
            p=Path(self.rootv.get())/"host_links.json"
            if not p.is_file():raise RuntimeError("没有本机联接记录。")
            data=json.loads(p.read_text(encoding="utf-8"));failed=[]
            for item in reversed(data.get("links",[])):
                try:unlink_restore(item);self.say(f"已恢复：{item['source']}")
                except Exception as e:failed.append(item);self.say(f"恢复失败：{e}")
            data["links"]=list(reversed(failed));save_json(p,data)
            self.after(0,lambda:messagebox.showinfo("恢复结果","全部恢复完成。" if not failed else "部分恢复未完成，请查看日志；未完成项仍保留记录。"))
        self.run(work)

    def check(self):
        try:m=self.get_manifest()
        except Exception as e:messagebox.showerror("检查失败",str(e));return
        checks=[("游戏启动文件",Path(m["game"])/"bin64"/"dontstarve_steam_x64.exe"),
            ("DSTCamp完整目录",Path(m["dstcamp"])),("DSTCamp配置",Path(m["dstcamp_data"])),
            ("Klei存档及客户端配置",Path(m["klei"])),("Steam创意工坊MOD",Path(m["workshop"]))]
        missing=[]
        for name,p in checks:
            ok=p.exists();self.say(f"{'✓' if ok else '缺失'} {name}：{p}")
            if not ok:missing.append(name)
        self.say("检查结论："+("缺少 "+", ".join(missing) if missing else "便携数据目录齐全；Steam授权、目标电脑依赖仍需实际验证。"))

    def open_root(self):
        p=Path(self.rootv.get());p.mkdir(parents=True,exist_ok=True);os.startfile(str(p))
    def launch_game(self):
        try:m=self.get_manifest()
        except Exception as e:messagebox.showerror("无法启动",str(e));return
        exe=Path(m["game"])/"bin64"/"dontstarve_steam_x64.exe"
        if not exe.is_file():messagebox.showerror("无法启动",f"找不到：{exe}");return
        try:os.startfile("steam://open/main")
        except OSError:pass
        self.after(8000,lambda:subprocess.Popen([str(exe)],cwd=str(exe.parent)))
    def launch_dstcamp(self):
        try:m=self.get_manifest()
        except Exception as e:messagebox.showerror("无法启动",str(e));return
        folder=Path(m["dstcamp"])
        exe=folder/"DSTCamp.exe"
        if not exe.is_file():
            messagebox.showerror("无法启动","未找到DSTCamp.exe。请在“DSTCamp完整程序目录”选择实际安装目录后重新复制。");return
        subprocess.Popen([str(exe)],cwd=str(exe.parent))

if __name__=="__main__":
    App().mainloop()
