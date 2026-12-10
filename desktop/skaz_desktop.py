from __future__ import annotations
import asyncio, base64, ctypes, importlib.util, json, os, shutil, sqlite3, subprocess, sys, threading, uuid
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

FROZEN=bool(getattr(sys,"frozen",False))
BASE=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
APP_DIR=Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]
DATA=APP_DIR/"SkazData"
LEGACY_DATA=Path(os.getenv("LOCALAPPDATA",Path.home()))/"Skaz"
if not DATA.exists() and LEGACY_DATA.exists():
    try: shutil.copytree(LEGACY_DATA,DATA)
    except Exception: pass
DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/"group_chronicle.db"; CONFIG=DATA/"desktop.json"; LOG=DATA/"bot.log"
BG="#11151b"; PANEL="#1a2029"; PANEL2="#202833"; FG="#e9e5dc"; MUTED="#9ba7b4"; GOLD="#d8b979"; GREEN="#9cbd8f"; RED="#e18b82"
OWNER_DEFAULT="270083159"
SECRET_FIELDS=("telegram_token","openrouter_key","github_token")

def _dpapi(data:bytes,protect:bool)->bytes:
    if os.name!="nt": raise RuntimeError("DPAPI доступен только в Windows")
    class BLOB(ctypes.Structure):
        _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_byte))]
    source=ctypes.create_string_buffer(data); inp=BLOB(len(data),ctypes.cast(source,ctypes.POINTER(ctypes.c_byte))); out=BLOB()
    crypt=ctypes.windll.crypt32; kernel=ctypes.windll.kernel32
    ok=(crypt.CryptProtectData(ctypes.byref(inp),"Skaz desktop secret",None,None,None,1,ctypes.byref(out))
        if protect else crypt.CryptUnprotectData(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out)))
    if not ok: raise ctypes.WinError()
    try: return ctypes.string_at(out.pbData,out.cbData)
    finally: kernel.LocalFree(out.pbData)

def read_config():
    try: raw=json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception: raw={}
    cfg={"model":raw.get("model","openrouter/free"),"openrouter_enabled":bool(raw.get("openrouter_enabled",True)),
         "ollama_enabled":bool(raw.get("ollama_enabled",False)),"ollama_url":raw.get("ollama_url","http://127.0.0.1:11434"),
         "ollama_model":raw.get("ollama_model","qwen2.5:3b"),"owner_id":str(raw.get("owner_id",OWNER_DEFAULT)),
         "github_sync_enabled":bool(raw.get("github_sync_enabled",False))}
    for key in SECRET_FIELDS:
        try: cfg[key]=_dpapi(base64.b64decode(raw.get(key+"_dpapi","")),False).decode() if raw.get(key+"_dpapi") else ""
        except Exception: cfg[key]=""; cfg[key+"_error"]=True
    return cfg

def write_config(cfg):
    raw={k:cfg[k] for k in ("model","openrouter_enabled","ollama_enabled","ollama_url","ollama_model","owner_id","github_sync_enabled")}
    for key in SECRET_FIELDS:
        raw[key+"_dpapi"]=base64.b64encode(_dpapi(str(cfg.get(key,"")).encode(),True)).decode() if cfg.get(key) else ""
    tmp=CONFIG.with_suffix(".tmp"); tmp.write_text(json.dumps(raw,ensure_ascii=False,indent=2),encoding="utf-8"); os.replace(tmp,CONFIG)

def run_runtime():
    cfg=read_config()
    if not cfg.get("telegram_token"): raise SystemExit("В настройках не задан Telegram Bot Token.")
    os.environ.update({"TELEGRAM_BOT_TOKEN":cfg["telegram_token"],"OPENROUTER_API_KEY":cfg.get("openrouter_key",""),
        "OPENROUTER_MODEL":cfg.get("model") or "openrouter/free","SKAZ_OPENROUTER_ENABLED":"1" if cfg["openrouter_enabled"] else "0",
        "SKAZ_SUPERADMIN_TELEGRAM_ID":str(cfg.get("owner_id") or OWNER_DEFAULT),"SKAZ_DATA_DIR":str(DATA),
        "SKAZ_LORE_DIR":str(BASE/"lore"),"SKAZ_CREATIVE_DIR":str(BASE/"creative"),"SKAZ_STATUS_FILE":str(DATA/"status.txt")})
    if cfg.get("github_sync_enabled") and cfg.get("github_token"): os.environ["SKAZ_GITHUB_TOKEN"]=cfg["github_token"]
    else: os.environ.pop("SKAZ_GITHUB_TOKEN",None)
    if cfg.get("ollama_enabled"):
        os.environ.update({"SKAZ_LOCAL_PROVIDER":"ollama","SKAZ_LOCAL_LLM_AVAILABLE":"1",
            "SKAZ_OLLAMA_URL":cfg["ollama_url"],"SKAZ_OLLAMA_MODEL":cfg["ollama_model"]})
    else:
        os.environ.pop("SKAZ_LOCAL_PROVIDER",None); os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE",None)
    os.chdir(DATA)
    from logging.handlers import RotatingFileHandler
    import logging
    root=logging.getLogger(); root.setLevel(logging.INFO)
    for h in list(root.handlers):
        root.removeHandler(h)
        try: h.close()
        except Exception: pass
    fh=RotatingFileHandler(str(LOG),maxBytes=2*1024*1024,backupCount=2,encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")); root.addHandler(fh)
    logging.getLogger("httpx").setLevel(logging.WARNING); logging.getLogger("httpcore").setLevel(logging.WARNING)
    # A normal import is intentional: PyInstaller follows bot.py's complete
    # dependency graph and embeds storage.py plus every transitive module.
    # Import only after environment and writable data paths are configured.
    import bot as bot_runtime
    entrypoint = getattr(bot_runtime, "main", None)
    if not callable(entrypoint):
        raise RuntimeError(
            f"Встроенное ядро не содержит main(): {getattr(bot_runtime, '__file__', 'путь неизвестен')}"
        )
    entrypoint()

def write_ipc(payload):
    inbox=DATA/"owner_panel"/"inbox"; inbox.mkdir(parents=True,exist_ok=True); name=str(uuid.uuid4())
    tmp=inbox/(name+".tmp"); dst=inbox/(name+".json")
    with tmp.open("w",encoding="utf-8") as f: json.dump(payload,f,ensure_ascii=False); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,dst)

def read_json(path):
    try:return json.loads(path.read_text(encoding="utf-8"))
    except Exception:return {}

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title("Сказ — полноценный пульт Windows"); self.geometry("1180x820"); self.minsize(980,680); self.configure(bg=BG)
        try:
            if (BASE/"skaz.ico").exists(): self.iconbitmap(str(BASE/"skaz.ico"))
        except Exception: pass
        self.cfg=read_config(); self.process=None; self.selected_action=""; self.recipients=[]; self.state={}
        self.chat_loop=None; self.chat_thread=None; self.chat_bot=None; self.chat_ready=threading.Event()
        self.chat_engine_error=None; self.chat_message_counter=-1; self.chat_pending=False; self.chat_window=None
        self.ui(); self.install_copy_support(); self.refresh_all(); self.after(1500,self.tick); self.protocol("WM_DELETE_WINDOW",self.on_close)
    def label(self,p,t,color=FG,size=10,bold=False):
        return tk.Label(p,text=t,bg=p.cget("bg"),fg=color,font=("Segoe UI"+(" Semibold" if bold else ""),size),anchor="w")
    def button(self,p,t,fn,primary=False):
        return tk.Button(p,text=t,command=fn,bg=GOLD if primary else PANEL2,fg=BG if primary else FG,activebackground=GOLD,relief="flat",padx=14,pady=9,cursor="hand2")
    def entry(self,p,value="",secret=False):
        e=tk.Entry(p,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat",show="●" if secret else "",font=("Segoe UI",10)); e.insert(0,value or ""); return e
    def section(self,p,t): self.label(p,t,GOLD,11,True).pack(anchor="w",pady=(14,5))
    def ui(self):
        st=ttk.Style(self); st.theme_use("clam"); st.configure("TNotebook",background=BG,borderwidth=0); st.configure("TNotebook.Tab",background=PANEL2,foreground=FG,padding=(18,10))
        st.map("TNotebook.Tab",background=[("selected",PANEL)],foreground=[("selected",GOLD)])
        st.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=27); st.configure("Treeview.Heading",background=PANEL2,foreground=GOLD)
        h=tk.Frame(self,bg=BG,padx=22,pady=16); h.pack(fill="x"); self.label(h,"СКАЗ",GOLD,23,True).pack(side="left")
        self.label(h,"  единое ядро · Windows + Telegram",MUTED).pack(side="left",pady=(8,0))
        self.button(h,"ОТКРЫТЬ ЧАТ",self.open_chat_window,True).pack(side="right",padx=(8,0))
        self.runtime_status=self.label(h,"● остановлен",MUTED,10,True); self.runtime_status.pack(side="right",pady=(8,0))
        tabs=ttk.Notebook(self); tabs.pack(fill="both",expand=True,padx=18,pady=(0,16))
        self.pages={}
        for key,title in (("home","Главная"),("owner","Панель владельца"),("memory","Память"),("books","Книги и канон"),("logs","Журналы"),("settings","Настройки и API")):
            p=tk.Frame(tabs,bg=BG,padx=18,pady=16); tabs.add(p,text=title); self.pages[key]=p
        self.build_home(); self.build_settings(); self.build_owner(); self.build_memory(); self.build_books(); self.build_logs()
    def build_home(self):
        p=self.pages["home"]; self.section(p,"СОСТОЯНИЕ ЯДРА")
        self.status_text=tk.Text(p,height=5,bg=PANEL,fg=FG,relief="flat",padx=12,pady=10,wrap="word"); self.status_text.pack(fill="x")
        row=tk.Frame(p,bg=BG); row.pack(fill="x",pady=12)
        self.button(row,"ЗАПУСТИТЬ СКАЗА В TELEGRAM",self.start_bot,True).pack(side="left")
        self.button(row,"ОСТАНОВИТЬ",self.stop_bot).pack(side="left",padx=8); self.button(row,"ПЕРЕЗАПУСТИТЬ",self.restart_bot).pack(side="left")
        self.android_stopped=tk.BooleanVar(value=False)
        tk.Checkbutton(p,text="Я остановил Сказа на Android (нельзя запускать два polling-процесса)",variable=self.android_stopped,bg=BG,fg=GOLD,selectcolor=PANEL2,activebackground=BG).pack(anchor="w",pady=8)
        self.label(p,"Перед запуском останови службу на телефоне. Один Telegram Bot Token должен обслуживаться одним polling-процессом. После запуска на ПК Сказ продолжит отвечать людям в Telegram через тот же аккаунт.",MUTED).pack(anchor="w")
        self.section(p,"ВОЗМОЖНОСТИ")
        self.label(p,"Полный существующий runtime: Telegram-команды и ответы, личная и групповая память, канон и книги, мир и инициативность, фоновые задачи, архивы, диагностика, панель владельца. Маршрутизация ИИ использует OpenRouter, локальную Qwen через Ollama и автономное ядро. Секреты защищены Windows DPAPI.",FG).pack(anchor="w")

    def open_chat_window(self):
        if self.chat_window is not None and self.chat_window.winfo_exists():
            self.chat_window.deiconify(); self.chat_window.lift(); self.chat_window.focus_force(); return
        self.chat_window=tk.Toplevel(self)
        self.chat_window.title("Сказ — личная беседа")
        self.chat_window.geometry("820x700"); self.chat_window.minsize(620,480); self.chat_window.configure(bg=BG)
        try:
            if (BASE/"skaz.ico").exists(): self.chat_window.iconbitmap(str(BASE/"skaz.ico"))
        except Exception: pass
        self.chat_window.protocol("WM_DELETE_WINDOW",self.close_chat_window)
        p=self.chat_window
        self.section(p,"ЛИЧНАЯ БЕСЕДА СО СКАЗОМ")
        self.label(p,"Сообщения проходят через то же ядро, характер, память, книги и маршрутизацию ИИ, что и Telegram. Переписка сохраняется в общей базе этого ПК.",MUTED).pack(anchor="w")
        self.chat_status=self.label(p,"Готов к беседе. Telegram runtime можно не запускать.",GREEN); self.chat_status.pack(anchor="w",pady=(7,8))
        self.chat_history=tk.Text(p,bg=PANEL,fg=FG,relief="flat",padx=14,pady=12,wrap="word",state="disabled")
        self.chat_history.tag_configure("chat_user",foreground=GOLD,font=("Segoe UI Semibold",10))
        self.chat_history.tag_configure("chat_skaz",foreground=GREEN,font=("Segoe UI Semibold",10))
        self.chat_history.tag_configure("chat_body",foreground=FG,font=("Segoe UI",10))
        self.chat_history.pack(fill="both",expand=True)
        row=tk.Frame(p,bg=BG); row.pack(fill="x",pady=(10,0))
        self.chat_input=tk.Text(row,height=3,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat",padx=10,pady=8,wrap="word")
        self.chat_input.pack(side="left",fill="both",expand=True)
        # Enter sends; Shift+Enter keeps Tk's normal newline insertion.
        self.chat_input.bind("<Return>",lambda _e:(self.send_chat_message(),"break"))
        self.chat_input.bind("<Control-Return>",lambda _e:(self.send_chat_message(),"break"))
        self.button(row,"ОТПРАВИТЬ",self.send_chat_message,True).pack(side="left",padx=(10,0),fill="y")
        self.load_chat_history()

    def close_chat_window(self):
        if self.chat_window is not None and self.chat_window.winfo_exists(): self.chat_window.destroy()
        self.chat_window=None

    def install_copy_support(self):
        """Add Ctrl+C, Ctrl+A and a right-click copy menu to selectable UI text."""
        self.copy_menu=tk.Menu(self,tearoff=0)
        self.copy_menu.add_command(label="Копировать",command=self._copy_selection)
        self.copy_menu.add_command(label="Выделить всё",command=self._select_all)
        self.bind_all("<Control-c>",lambda _e:(self._copy_selection(),"break"))
        self.bind_all("<Control-C>",lambda _e:(self._copy_selection(),"break"))
        self.bind_all("<Control-a>",lambda _e:(self._select_all(),"break"))
        self.bind_all("<Control-A>",lambda _e:(self._select_all(),"break"))
        self.bind_all("<Button-3>",self._show_copy_menu)

    def _copy_selection(self,event=None):
        widget=event.widget if event is not None else self.focus_get()
        if widget is None: return
        value=""
        try:
            if isinstance(widget,tk.Text):
                value=widget.get("sel.first","sel.last")
            elif isinstance(widget,(tk.Entry,ttk.Entry)):
                value=widget.selection_get()
            elif isinstance(widget,ttk.Treeview):
                value="\n".join("\t".join(str(x) for x in widget.item(item,"values")) for item in widget.selection())
            elif isinstance(widget,tk.Listbox):
                value="\n".join(str(widget.get(i)) for i in widget.curselection())
        except (tk.TclError,AttributeError):
            return
        if value:
            self.clipboard_clear()
            self.clipboard_append(value)

    def _select_all(self,event=None):
        widget=event.widget if event is not None else self.focus_get()
        if widget is None: return
        try:
            if isinstance(widget,tk.Text):
                widget.tag_add("sel","1.0","end-1c")
            elif isinstance(widget,(tk.Entry,ttk.Entry)):
                widget.selection_range(0,"end")
                widget.icursor("end")
            elif isinstance(widget,tk.Listbox):
                widget.selection_set(0,"end")
        except tk.TclError:
            pass

    def _show_copy_menu(self,event):
        if isinstance(event.widget,(tk.Text,tk.Entry,ttk.Entry,ttk.Treeview,tk.Listbox)):
            try:
                self.copy_menu.tk_popup(event.x_root,event.y_root)
            finally:
                self.copy_menu.grab_release()

    def _chat_insert(self,speaker,message):
        is_user=str(speaker).casefold() in ("вы","you","user")
        label="Вы:" if is_user else "Сказ:"
        self.chat_history.insert("end",label+"\n","chat_user" if is_user else "chat_skaz")
        self.chat_history.insert("end",str(message or "").strip()+"\n\n","chat_body")

    def _chat_append(self,speaker,message):
        if self.chat_window is None or not self.chat_window.winfo_exists(): return
        self.chat_history.configure(state="normal")
        self._chat_insert(speaker,message)
        self.chat_history.see("end")
        self.chat_history.configure(state="disabled")

    def load_chat_history(self):
        if not DB.exists(): return
        try:
            owner=int(self.cfg.get("owner_id") or OWNER_DEFAULT)
            with sqlite3.connect(DB) as db:
                rows=[]
                tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "messages" in tables and "memory_consents" in tables:
                    rows.extend((stamp or "",name,msg) for name,msg,stamp in db.execute(
                        "SELECT m.display_name,m.message,m.created_at FROM messages m "
                        "JOIN memory_consents mc ON mc.chat_id=m.chat_id AND mc.user_id=m.user_id "
                        "WHERE m.chat_id=? AND mc.user_id=? AND mc.enabled=1 AND m.created_at>=mc.updated_at "
                        "ORDER BY m.id DESC LIMIT 80",(owner,owner)).fetchall())
                if "skaz_diary" in tables and "memory_consents" in tables:
                    rows.extend((stamp or "","Сказ",msg) for msg,stamp in db.execute(
                        "SELECT d.reply,d.created_at FROM skaz_diary d "
                        "JOIN memory_consents mc ON mc.chat_id=d.chat_id AND mc.user_id=? AND mc.enabled=1 "
                        "WHERE d.chat_id=? AND d.user_id=? AND d.created_at>=mc.updated_at "
                        "ORDER BY d.id DESC LIMIT 80",(owner,owner,owner)).fetchall())
            self.chat_history.configure(state="normal"); self.chat_history.delete("1.0","end")
            for _,speaker,msg in sorted(rows,key=lambda x:x[0])[-60:]:
                self._chat_insert(speaker,msg)
            self.chat_history.see("end"); self.chat_history.configure(state="disabled")
        except Exception as e:
            self.chat_status.configure(text=f"Не удалось загрузить историю: {type(e).__name__}: {e}",fg=RED)

    def _chat_engine_worker(self):
        asyncio.set_event_loop(self.chat_loop)
        try:
            cfg=read_config()
            os.environ.update({"TELEGRAM_BOT_TOKEN":"","OPENROUTER_API_KEY":cfg.get("openrouter_key",""),
                "OPENROUTER_MODEL":cfg.get("model") or "openrouter/free","SKAZ_OPENROUTER_ENABLED":"1" if cfg.get("openrouter_enabled",True) else "0",
                "SKAZ_SUPERADMIN_TELEGRAM_ID":str(cfg.get("owner_id") or OWNER_DEFAULT),"SKAZ_DATA_DIR":str(DATA),
                "SKAZ_LORE_DIR":str(BASE/"lore"),"SKAZ_CREATIVE_DIR":str(BASE/"creative"),"SKAZ_STATUS_FILE":str(DATA/"status.txt")})
            if cfg.get("ollama_enabled"):
                os.environ.update({"SKAZ_LOCAL_PROVIDER":"ollama","SKAZ_LOCAL_LLM_AVAILABLE":"1",
                    "SKAZ_OLLAMA_URL":cfg.get("ollama_url","http://127.0.0.1:11434"),"SKAZ_OLLAMA_MODEL":cfg.get("ollama_model","qwen2.5:3b")})
            else:
                os.environ.pop("SKAZ_LOCAL_PROVIDER",None); os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE",None)
            if cfg.get("github_sync_enabled") and cfg.get("github_token"): os.environ["SKAZ_GITHUB_TOKEN"]=cfg["github_token"]
            else: os.environ.pop("SKAZ_GITHUB_TOKEN",None)
            os.chdir(DATA)
            from logging.handlers import RotatingFileHandler
            import logging
            root=logging.getLogger(); root.setLevel(logging.INFO)
            if not any(isinstance(h,RotatingFileHandler) and getattr(h,"baseFilename","")==str(LOG) for h in root.handlers):
                fh=RotatingFileHandler(str(LOG),maxBytes=2*1024*1024,backupCount=2,encoding="utf-8")
                fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")); root.addHandler(fh)
            # Same statically discoverable module graph as Telegram runtime.
            import bot as runtime_bot
            self.chat_bot=runtime_bot
            from local_chat_runtime import initialize_local_chat_runtime
            initialize_local_chat_runtime(
                runtime_bot, DATA,
                ready_message="Локальный чат Сказа готов. Telegram не используется.",
            )
            # If Telegram is not running as a child process, keep the same
            # autonomous world and memory-recovery loops alive for desktop chat.
            telegram_active = self.process is not None and self.process.poll() is None
            if not telegram_active:
                self.chat_loop.create_task(runtime_bot.living_world_loop(None))
                self.chat_loop.create_task(runtime_bot.memory_analysis_recovery_loop())
        except Exception as e:
            self.chat_engine_error=f"{type(e).__name__}: {e}"; self.chat_ready.set(); return
        self.chat_ready.set(); self.chat_loop.run_forever()

    def _ensure_chat_engine(self):
        if self.chat_thread and self.chat_thread.is_alive(): return
        self.chat_ready.clear(); self.chat_engine_error=None
        self.chat_loop=asyncio.new_event_loop()
        self.chat_thread=threading.Thread(target=self._chat_engine_worker,name="SkazDesktopChat",daemon=True)
        self.chat_thread.start()

    async def _process_desktop_message(self,content):
        # Windows and Android call the same platform-neutral bot adapter.
        answer = await self.chat_bot.process_local_chat_message(content)
        return [answer] if answer else []

    def send_chat_message(self):
        if self.chat_pending or self.chat_window is None or not self.chat_window.winfo_exists(): return
        content=self.chat_input.get("1.0","end").strip()
        if not content: return
        self.chat_input.delete("1.0","end"); self._chat_append("Вы",content)
        self.chat_pending=True; self.chat_status.configure(text="Сказ обдумывает ответ…",fg=GOLD)
        self._ensure_chat_engine(); self.after(150,self._dispatch_chat_when_ready,content)

    def _dispatch_chat_when_ready(self,content):
        if not self.chat_ready.is_set():
            self.after(150,self._dispatch_chat_when_ready,content); return
        if self.chat_engine_error:
            if self.chat_window is not None and self.chat_window.winfo_exists():
                self.chat_status.configure(text=f"Ошибка запуска ядра: {self.chat_engine_error}",fg=RED)
            self.chat_pending=False; return
        future=asyncio.run_coroutine_threadsafe(self._process_desktop_message(content),self.chat_loop)
        future.add_done_callback(lambda f:self.after(0,self._finish_chat_message,f))

    def _finish_chat_message(self,future):
        try:
            replies=future.result()
            if self.chat_window is None or not self.chat_window.winfo_exists(): return
            if replies:
                for reply in replies: self._chat_append("Сказ",reply)
                self.chat_status.configure(text="Ответ сохранён в общей памяти Сказа на этом ПК.",fg=GREEN)
            else: self.chat_status.configure(text="Ядро не сформировало ответ. Загляни в журнал.",fg=RED)
            self.refresh_memory()
        except Exception as e: self.chat_status.configure(text=f"Ошибка диалога: {type(e).__name__}: {e}",fg=RED)
        finally: self.chat_pending=False

    def build_settings(self):
        p=self.pages["settings"]; self.section(p,"СЕКРЕТЫ — WINDOWS DPAPI")
        self.label(p,"Telegram Bot Token (обязателен)").pack(anchor="w"); self.telegram=self.entry(p,self.cfg.get("telegram_token"),True); self.telegram.pack(fill="x",ipady=8,pady=4)
        self.label(p,"OpenRouter API Key (необязательно)").pack(anchor="w",pady=(7,0)); self.openrouter=self.entry(p,self.cfg.get("openrouter_key"),True); self.openrouter.pack(fill="x",ipady=8,pady=4)
        self.label(p,"Модель OpenRouter").pack(anchor="w",pady=(7,0)); self.model=self.entry(p,self.cfg.get("model","openrouter/free")); self.model.pack(fill="x",ipady=8,pady=4)
        self.openrouter_enabled=tk.BooleanVar(value=self.cfg.get("openrouter_enabled",True))
        tk.Checkbutton(p,text="Разрешить OpenRouter",variable=self.openrouter_enabled,bg=BG,fg=FG,selectcolor=PANEL2,activebackground=BG).pack(anchor="w",pady=4)
        self.section(p,"ЛОКАЛЬНАЯ QWEN ЧЕРЕЗ OLLAMA")
        self.ollama_enabled=tk.BooleanVar(value=self.cfg.get("ollama_enabled",False))
        tk.Checkbutton(p,text="Использовать локальную модель при недоступности облака",variable=self.ollama_enabled,bg=BG,fg=FG,selectcolor=PANEL2,activebackground=BG).pack(anchor="w")
        self.label(p,"Адрес Ollama").pack(anchor="w",pady=(7,0)); self.ollama_url=self.entry(p,self.cfg.get("ollama_url","http://127.0.0.1:11434")); self.ollama_url.pack(fill="x",ipady=8,pady=4)
        self.label(p,"Локальная модель (например qwen2.5:3b)").pack(anchor="w",pady=(7,0)); self.ollama_model=self.entry(p,self.cfg.get("ollama_model","qwen2.5:3b")); self.ollama_model.pack(fill="x",ipady=8,pady=4)
        self.section(p,"ВЛАДЕЛЕЦ И СИНХРОНИЗАЦИЯ")
        self.label(p,"Telegram ID владельца").pack(anchor="w"); self.owner_id=self.entry(p,self.cfg.get("owner_id",OWNER_DEFAULT)); self.owner_id.pack(fill="x",ipady=8,pady=4)
        self.label(p,"Fine-grained GitHub token (необязательно)").pack(anchor="w",pady=(7,0)); self.github=self.entry(p,self.cfg.get("github_token"),True); self.github.pack(fill="x",ipady=8,pady=4)
        self.github_enabled=tk.BooleanVar(value=self.cfg.get("github_sync_enabled",False))
        tk.Checkbutton(p,text="Включить архивы переписок и диагностику в приватный GitHub",variable=self.github_enabled,bg=BG,fg=FG,selectcolor=PANEL2,activebackground=BG).pack(anchor="w",pady=4)
        self.button(p,"СОХРАНИТЬ НАСТРОЙКИ И ЗАЩИТИТЬ КЛЮЧИ",self.save_settings,True).pack(anchor="w",pady=14)
        self.label(p,"Android Keystore и GitHub Actions Secrets не позволяют автоматически извлечь ключи. Каждый секрет нужно ввести один раз на ПК. Пустое поле при сохранении удаляет этот секрет.",MUTED,9).pack(anchor="w")
    def collect_settings(self):
        return {"telegram_token":self.telegram.get().strip(),"openrouter_key":self.openrouter.get().strip(),
            "model":self.model.get().strip() or "openrouter/free","openrouter_enabled":self.openrouter_enabled.get(),
            "ollama_enabled":self.ollama_enabled.get(),"ollama_url":self.ollama_url.get().strip() or "http://127.0.0.1:11434",
            "ollama_model":self.ollama_model.get().strip() or "qwen2.5:3b","owner_id":self.owner_id.get().strip() or OWNER_DEFAULT,
            "github_token":self.github.get().strip(),"github_sync_enabled":self.github_enabled.get()}
    def save_settings(self):
        cfg=self.collect_settings()
        if not cfg["telegram_token"]: messagebox.showwarning("Сказ","Нужен Telegram Bot Token."); return
        if not cfg["owner_id"].isdigit(): messagebox.showwarning("Сказ","Telegram ID владельца должен состоять из цифр."); return
        try: write_config(cfg); self.cfg=cfg; messagebox.showinfo("Сказ","Настройки сохранены. Секреты защищены Windows DPAPI.")
        except Exception as e: messagebox.showerror("Сказ",f"Ошибка сохранения: {type(e).__name__}: {e}")
    def build_owner(self):
        p=self.pages["owner"]; self.section(p,"СВЯЗЬ С ЯДРОМ")
        self.owner_status=self.label(p,"Ожидание работающего runtime.",MUTED); self.owner_status.pack(anchor="w")
        self.section(p,"АДРЕСАТ"); self.recipient_combo=ttk.Combobox(p,state="readonly"); self.recipient_combo.pack(fill="x")
        self.section(p,"ТИП ПОРУЧЕНИЯ"); self.action_type=tk.StringVar(value="message")
        row=tk.Frame(p,bg=BG); row.pack(anchor="w")
        for t,v in (("Сказ сам напишет","message"),("Передать мою мысль","reply"),("Сюжетное событие","event")):
            tk.Radiobutton(row,text=t,variable=self.action_type,value=v,bg=BG,fg=FG,selectcolor=PANEL2,activebackground=BG).pack(side="left",padx=(0,12))
        self.section(p,"НАМЕРЕНИЕ"); self.intention=tk.Text(p,height=3,bg=PANEL,fg=FG,insertbackground=FG,relief="flat",padx=10,pady=8); self.intention.pack(fill="x")
        row=tk.Frame(p,bg=BG); row.pack(fill="x",pady=8)
        self.event_at=self.entry(row); self.event_at.pack(side="left",fill="x",expand=True,ipady=7,padx=(0,8))
        self.event_location=self.entry(row); self.event_location.pack(side="left",fill="x",expand=True,ipady=7)
        self.label(p,"Дата события ISO 8601 с часовым поясом слева; место события справа. Отложенная отправка (необязательно):").pack(anchor="w")
        self.deliver_at=self.entry(p); self.deliver_at.pack(fill="x",ipady=7,pady=4)
        self.button(p,"СОСТАВИТЬ ЧЕРНОВИК",self.make_draft,True).pack(anchor="w",pady=7)
        self.section(p,"ИСТОРИЯ ДЕЙСТВИЙ"); self.action_tree=ttk.Treeview(p,columns=("recipient","type","status","updated"),show="headings",height=5)
        for col,title,width in (("recipient","Кому",180),("type","Тип",90),("status","Статус",120),("updated","Обновлено",160)):
            self.action_tree.heading(col,text=title); self.action_tree.column(col,width=width,anchor="w")
        self.action_tree.pack(fill="x"); self.action_tree.bind("<<TreeviewSelect>>",self.select_action)
        self.preview=tk.Text(p,height=4,bg=PANEL,fg=FG,relief="flat",padx=10,pady=8,wrap="word"); self.preview.pack(fill="both",expand=True,pady=7)
        row=tk.Frame(p,bg=BG); row.pack(anchor="w")
        self.button(row,"ПОДТВЕРДИТЬ И ОТПРАВИТЬ",self.approve_action,True).pack(side="left")
        self.button(row,"ОТМЕНИТЬ",self.cancel_action).pack(side="left",padx=8)
        self.section(p,"КАЛЕНДАРЬ"); self.calendar=tk.Text(p,height=3,bg=PANEL,fg=MUTED,relief="flat",padx=10,pady=7); self.calendar.pack(fill="x")
    def build_memory(self):
        p=self.pages["memory"]; self.section(p,"SQLITE / ТАБЛИЦЫ"); self.memory_info=tk.Text(p,height=8,bg=PANEL,fg=FG,relief="flat",padx=12,pady=9); self.memory_info.pack(fill="x")
        self.section(p,"ПОСЛЕДНИЕ СООБЩЕНИЯ"); self.message_view=tk.Text(p,bg=PANEL,fg=FG,relief="flat",padx=12,pady=9,wrap="word"); self.message_view.pack(fill="both",expand=True)
    def build_books(self):
        p=self.pages["books"]; self.section(p,"ПОИСК ПО ПЕРВОИСТОЧНИКАМ «СЛОМАННОГО СКАЗА»")
        row=tk.Frame(p,bg=BG); row.pack(fill="x"); self.book_query=self.entry(row); self.book_query.pack(side="left",fill="x",expand=True,ipady=8)
        self.button(row,"НАЙТИ",self.search_books,True).pack(side="left",padx=8)
        self.book_results=tk.Text(p,bg=PANEL,fg=FG,relief="flat",padx=12,pady=12,wrap="word"); self.book_results.pack(fill="both",expand=True,pady=8)
    def build_logs(self):
        p=self.pages["logs"]; row=tk.Frame(p,bg=BG); row.pack(fill="x")
        self.button(row,"ОБНОВИТЬ",self.refresh_logs).pack(side="left"); self.button(row,"ОТКРЫТЬ ПАПКУ ДАННЫХ",lambda:os.startfile(str(DATA))).pack(side="left",padx=8)
        self.log_view=tk.Text(p,bg=PANEL,fg=FG,relief="flat",padx=12,pady=10,wrap="none"); self.log_view.pack(fill="both",expand=True,pady=8)
    def start_bot(self):
        if self.process and self.process.poll() is None:return
        if not self.android_stopped.get(): messagebox.showwarning("Сказ","Останови Сказа на Android и отметь флажок. Иначе два polling-процесса будут конфликтовать."); return
        self.save_settings(); self.cfg=read_config()
        if not self.cfg.get("telegram_token"):return
        args=[sys.executable,"--skaz-runtime"] if FROZEN else [sys.executable,str(Path(__file__).resolve()),"--skaz-runtime"]
        try:
            self.process=subprocess.Popen(args,cwd=str(DATA),creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self.runtime_status.configure(text="● запускается",fg=GOLD)
        except Exception as e:messagebox.showerror("Сказ",f"Не удалось запустить: {type(e).__name__}: {e}")
    def stop_bot(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=12)
            except subprocess.TimeoutExpired:self.process.kill()
        self.process=None; self.runtime_status.configure(text="● остановлен",fg=MUTED)
    def restart_bot(self):
        self.stop_bot(); self.after(1000,self.start_bot)
    def make_draft(self):
        if not self.state.get("running") or not self.recipients:messagebox.showwarning("Панель","Нет связи с ядром или личных адресатов.");return
        idx=self.recipient_combo.current()
        if idx<0 or idx>=len(self.recipients):messagebox.showwarning("Панель","Выбери адресата.");return
        recipient=self.recipients[idx]
        if recipient.get("is_owner"):messagebox.showwarning("Панель","Нельзя адресовать поручение собственному чату.");return
        intention=self.intention.get("1.0","end").strip()
        if not intention:messagebox.showwarning("Панель","Опиши намерение.");return
        action_id=str(uuid.uuid4())
        payload={"type":"draft","owner_id":str(self.cfg.get("owner_id") or OWNER_DEFAULT),"action_id":action_id,
            "target_chat_id":int(recipient["chat_id"]),"action_type":self.action_type.get(),"intention":intention[:1500],
            "event_at":self.event_at.get().strip(),"event_location":self.event_location.get().strip(),"deliver_at":self.deliver_at.get().strip()}
        try:write_ipc(payload);self.selected_action=action_id;self.owner_status.configure(text="Запрос передан. Жду черновик…",fg=GOLD)
        except Exception as e:messagebox.showerror("Панель",f"{type(e).__name__}: {e}")
    def select_action(self,_=None):
        sel=self.action_tree.selection()
        if not sel:return
        self.selected_action=sel[0]; a=next((x for x in self.state.get("actions",[]) if x.get("action_id")==self.selected_action),{})
        self.preview.delete("1.0","end");self.preview.insert("end",a.get("draft_text") or a.get("error") or "Черновик ещё не готов.")
    def action_control(self,kind):
        if not self.selected_action:messagebox.showwarning("Панель","Выбери действие.");return
        write_ipc({"type":kind,"owner_id":str(self.cfg.get("owner_id") or OWNER_DEFAULT),"action_id":self.selected_action})
    def approve_action(self):
        if messagebox.askyesno("Подтверждение","Отправить выбранный черновик через Telegram?"):self.action_control("approve")
    def cancel_action(self):self.action_control("cancel")
    def refresh_owner(self):
        state=read_json(DATA/"owner_panel"/"state.json");self.state=state;updated=state.get("updated_at","")
        try:age=(datetime.now().astimezone()-datetime.fromisoformat(updated.replace("Z","+00:00"))).total_seconds()
        except Exception:age=9999
        if age<=20 and state.get("running"):
            self.owner_status.configure(text=state.get("last_result",{}).get("message") or f"Ядро на связи · чатов: {len(state.get('recipients',[]))}",fg=GREEN)
        else:self.owner_status.configure(text="Нет свежего сигнала ядра. Запусти Сказа.",fg=RED)
        old=self.recipient_combo.current();self.recipients=state.get("recipients",[])
        self.recipient_combo["values"]=[f"{x.get('name','Собеседник')} · {x.get('chat_id')}" for x in self.recipients]
        if self.recipients and (old<0 or old>=len(self.recipients)):self.recipient_combo.current(0)
        self.action_tree.delete(*self.action_tree.get_children())
        for a in state.get("actions",[]):
            rid=str(a.get("action_id","")); name=next((x.get("name","Собеседник") for x in self.recipients if int(x.get("chat_id",0))==int(a.get("target_chat_id",0))),str(a.get("target_chat_id","")))
            self.action_tree.insert("","end",iid=rid,values=(name,a.get("action_type",""),a.get("status",""),a.get("updated_at","")[:19].replace("T"," ")))
        self.calendar.delete("1.0","end")
        for e in state.get("events",[]):self.calendar.insert("end",f"{e.get('event_at','')} · {e.get('title','')} · {e.get('event_location','')} · {e.get('status','')}\n")
        if not state.get("events"):self.calendar.insert("end","Запланированных событий пока нет.")
    def refresh_memory(self):
        self.memory_info.delete("1.0","end");self.message_view.delete("1.0","end")
        if not DB.exists():self.memory_info.insert("end",f"База ещё не создана.\n{DB}");return
        try:
            with sqlite3.connect(DB) as db:
                tables=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
                self.memory_info.insert("end",f"База: {DB}\nТаблиц: {len(tables)}\n\n")
                for name in tables:
                    safe=name.replace('"','""');count=db.execute(f'SELECT COUNT(*) FROM "{safe}"').fetchone()[0];self.memory_info.insert("end",f"{name:<34} {count:>8}\n")
                if "messages" in tables:
                    rows=db.execute("SELECT display_name,message,created_at FROM messages ORDER BY id DESC LIMIT 50").fetchall()
                    for name,msg,stamp in rows[::-1]:self.message_view.insert("end",f"[{stamp or ''}] {name}: {str(msg)[:1000]}\n\n")
        except Exception as e:self.memory_info.insert("end",f"Ошибка SQLite: {type(e).__name__}: {e}")
    def search_books(self):
        q=self.book_query.get().strip().casefold();self.book_results.delete("1.0","end")
        if len(q)<2:self.book_results.insert("end","Введи минимум два символа.");return
        count=0
        for path in (BASE/"lore").rglob("*.md"):
            try:lines=path.read_text(encoding="utf-8").splitlines()
            except Exception:continue
            for i,line in enumerate(lines):
                if q in line.casefold():
                    self.book_results.insert("end",f"{path.relative_to(BASE)}:{i+1}\n"+" ".join(lines[max(0,i-2):i+3])[:900]+"\n\n");count+=1
                    if count>=100:break
            if count>=100:break
        if not count:self.book_results.insert("end","Совпадений не найдено.")
    def refresh_logs(self):
        self.log_view.delete("1.0","end")
        if not LOG.exists():self.log_view.insert("end","bot.log появится после запуска.");return
        try:
            with LOG.open("r",encoding="utf-8",errors="replace") as f:f.seek(max(0,LOG.stat().st_size-100000));self.log_view.insert("end",f.read()[-30000:])
        except Exception as e:self.log_view.insert("end",f"Ошибка чтения журнала: {e}")
    def refresh_all(self):
        self.refresh_owner();self.refresh_memory();self.refresh_logs()
        p=DATA/"status.txt";self.status_text.delete("1.0","end");self.status_text.insert("end",p.read_text(encoding="utf-8",errors="replace") if p.exists() else "Сказ ещё не запускался на этом компьютере.")
    def tick(self):
        self.refresh_owner();p=DATA/"status.txt"
        if p.exists():self.status_text.delete("1.0","end");self.status_text.insert("end",p.read_text(encoding="utf-8",errors="replace"))
        if self.process and self.process.poll() is None:self.runtime_status.configure(text="● работает",fg=GREEN)
        elif self.process:
            code=self.process.returncode;self.process=None;self.runtime_status.configure(text="● завершился",fg=RED);self.status_text.insert("end",f"\nПроцесс завершился с кодом {code}. Проверь журналы.")
        self.after(1500,self.tick)
    def on_close(self):
        if self.process and self.process.poll() is None and messagebox.askyesno("Сказ","Остановить Telegram runtime перед закрытием?"):self.stop_bot()
        if self.chat_loop and self.chat_loop.is_running(): self.chat_loop.call_soon_threadsafe(self.chat_loop.stop)
        self.destroy()

def run_bundle_self_test():
    """Import the real runtime from the frozen executable and persist a diagnostic."""
    import traceback
    report = DATA / "bundle-self-test.txt"
    try:
        os.environ.update({
            "SKAZ_DATA_DIR": str(DATA),
            "SKAZ_LORE_DIR": str(BASE / "lore"),
            "SKAZ_OPENROUTER_ENABLED": "0",
        })
        import storage
        import bot
        import owner_panel
        import ai_orchestrator
        import core_engine
        required = {
            "storage": storage.__file__,
            "bot": bot.__file__,
            "owner_panel": owner_panel.__file__,
            "ai_orchestrator": ai_orchestrator.__file__,
            "core_engine": core_engine.__file__,
        }
        missing = [name for name, path in required.items() if not path]
        if missing:
            raise RuntimeError("Modules without import paths: " + ", ".join(missing))
        report.write_text(
            "OK\\n" + "\\n".join(f"{name}: {path}" for name, path in required.items()),
            encoding="utf-8",
        )
        return 0
    except Exception:
        report.write_text("FAILED\\n" + traceback.format_exc(), encoding="utf-8")
        return 2


if __name__=="__main__":
    if "--skaz-self-test" in sys.argv:
        raise SystemExit(run_bundle_self_test())
    elif "--skaz-runtime" in sys.argv:
        run_runtime()
    else:
        App().mainloop()
