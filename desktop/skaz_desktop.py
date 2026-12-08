from __future__ import annotations
import json, os, queue, re, sqlite3, sys, threading, urllib.request
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

BASE=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(BASE))
DATA=Path(os.getenv("SKAZ_DATA_DIR",Path(os.getenv("LOCALAPPDATA",Path.home()))/"Skaz"))
DATA.mkdir(parents=True,exist_ok=True)
os.environ["SKAZ_DATA_DIR"]=str(DATA)
DB=DATA/"group_chronicle.db"
CFG=DATA/"desktop.json"
BG="#17191d"; PANEL="#202329"; PANEL2="#292e36"; FG="#e9e5dc"; MUTED="#a5a9b0"; GOLD="#c69b58"
try:
    from core_engine import respond as offline_respond
except Exception:
    offline_respond=None

def config_read():
    try: return json.loads(CFG.read_text(encoding="utf-8"))
    except Exception: return {"model":"openai/gpt-4o-mini","cloud":False}

def db_init():
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS desktop_messages(id INTEGER PRIMARY KEY,role TEXT,content TEXT,created_at TEXT)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_desktop_messages_id ON desktop_messages(id)")

def save(role,text):
    with sqlite3.connect(DB) as c:
        c.execute("INSERT INTO desktop_messages(role,content,created_at) VALUES(?,?,?)",(role,text,datetime.now().isoformat(timespec="seconds")))

def history():
    with sqlite3.connect(DB) as c:
        return c.execute("SELECT role,content FROM desktop_messages ORDER BY id DESC LIMIT 50").fetchall()[::-1]

def persona():
    parts=[]
    for p in (BASE/"bot"/"SKAZ_PERSONA.md",BASE/"bot"/"SKAZ_VOICE.md"):
        if p.exists(): parts.append(p.read_text(encoding="utf-8")[:18000])
    return "\n\n".join(parts) or "Ты — Сказ из мира «Сломанный сказ». Самостоятельный, наблюдательный, ехидный и любопытный. Говори естественно по-русски, не выдумывай книжный канон."

def lore(query):
    root=BASE/"lore"
    if not root.exists(): return ""
    terms=[x.casefold() for x in re.findall(r"[а-яёa-z0-9]{4,}",query)]
    found=[]
    for p in root.rglob("*.md"):
        try: lines=p.read_text(encoding="utf-8").splitlines()
        except Exception: continue
        low="\n".join(lines).casefold()
        score=sum(low.count(t) for t in terms)
        if score:
            for i,line in enumerate(lines):
                if any(t in line.casefold() for t in terms):
                    found.append((score,p.name," ".join(lines[max(0,i-2):i+3])[:800])); break
    found.sort(reverse=True)
    return "\n".join(f"[{n}] {x}" for _,n,x in found[:5])

def ask_local(msgs,model,url,canon):
    system=persona()
    if canon: system+="\n\nФРАГМЕНТЫ КНИЖНОГО КАНОНА:\n"+canon+"\nНе дополняй факты догадками."
    body=json.dumps({"model":model,"messages":[{"role":"system","content":system}]+msgs[-16:],"stream":False}).encode()
    req=urllib.request.Request(url.rstrip("/")+"/api/chat",data=body,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=90) as r: data=json.loads(r.read().decode())
    return data["message"]["content"].strip()

def ask_cloud(msgs,model,key,canon):
    system=persona()
    if canon: system+="\n\nФРАГМЕНТЫ КНИЖНОГО КАНОНА:\n"+canon+"\nНе дополняй факты догадками."
    body=json.dumps({"model":model,"messages":[{"role":"system","content":system}]+msgs[-16:],"temperature":0.75}).encode()
    req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",data=body,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","X-Title":"Skaz Desktop"})
    with urllib.request.urlopen(req,timeout=60) as r: data=json.loads(r.read().decode())
    return data["choices"][0]["message"]["content"].strip()

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title("Сказ — настольная версия"); self.geometry("1120x760"); self.minsize(900,620); self.configure(bg=BG)
        self.cfg=config_read(); self.key=os.getenv("OPENROUTER_API_KEY",""); self.bus=queue.Queue(); self.busy=False; self.messages=[]
        self.style(); self.ui(); db_init(); self.load_chat(); self.after(120,self.poll)
    def style(self):
        s=ttk.Style(self); s.theme_use("clam"); s.configure("TNotebook",background=BG,borderwidth=0)
        s.configure("TNotebook.Tab",background=PANEL2,foreground=FG,padding=(18,10),font=("Segoe UI",10))
        s.map("TNotebook.Tab",background=[("selected",PANEL)],foreground=[("selected",GOLD)])
        s.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=28)
        s.configure("Treeview.Heading",background=PANEL2,foreground=GOLD)
    def ui(self):
        h=tk.Frame(self,bg=BG,padx=22,pady=16); h.pack(fill="x")
        tk.Label(h,text="СКАЗ",bg=BG,fg=GOLD,font=("Segoe UI Semibold",22)).pack(side="left")
        tk.Label(h,text="  настольная версия · локальное ядро + облачный ИИ",bg=BG,fg=MUTED).pack(side="left",pady=(8,0))
        self.status=tk.Label(h,text="● офлайн-режим",bg=BG,fg="#9cbd8f"); self.status.pack(side="right",pady=(8,0))
        tabs=ttk.Notebook(self); tabs.pack(fill="both",expand=True,padx=18,pady=(0,16))
        chat=tk.Frame(tabs,bg=BG); mem=tk.Frame(tabs,bg=BG); books=tk.Frame(tabs,bg=BG); settings=tk.Frame(tabs,bg=BG)
        for frame,label in ((chat,"Диалог"),(mem,"Память"),(books,"Книги"),(settings,"Настройки")): tabs.add(frame,text=label)
        self.out=tk.Text(chat,bg=PANEL,fg=FG,insertbackground=FG,relief="flat",wrap="word",padx=18,pady=16,font=("Segoe UI",11))
        self.out.pack(fill="both",expand=True,padx=8,pady=8); self.out.tag_configure("user",foreground="#9fc4e8"); self.out.tag_configure("skaz",foreground=GOLD); self.out.tag_configure("body",lmargin1=10,lmargin2=10,spacing3=12)
        row=tk.Frame(chat,bg=BG,padx=8,pady=8); row.pack(fill="x")
        self.entry=tk.Text(row,height=3,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat",wrap="word",padx=12,pady=10,font=("Segoe UI",11)); self.entry.pack(side="left",fill="x",expand=True)
        self.entry.bind("<Control-Return>",lambda e:self.send())
        tk.Button(row,text="Отправить",command=self.send,bg=GOLD,fg=BG,relief="flat",padx=22,pady=12).pack(side="right",padx=(10,0))
        mh=tk.Frame(mem,bg=BG,padx=12,pady=12); mh.pack(fill="x")
        tk.Label(mh,text="Общая база Сказа",bg=BG,fg=FG,font=("Segoe UI Semibold",14)).pack(side="left")
        tk.Button(mh,text="Обновить",command=self.refresh_memory,bg=PANEL2,fg=FG,relief="flat",padx=14,pady=7).pack(side="right")
        self.memtext=tk.Text(mem,bg=PANEL,fg=FG,relief="flat",padx=16,pady=14,font=("Consolas",10)); self.memtext.pack(fill="both",expand=True,padx=12,pady=(0,12)); self.refresh_memory()
        bh=tk.Frame(books,bg=BG,padx=12,pady=12); bh.pack(fill="x")
        tk.Label(bh,text="Поиск по книжному канону",bg=BG,fg=FG,font=("Segoe UI Semibold",14)).pack(side="left")
        self.query=tk.Entry(bh,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat"); self.query.pack(side="left",fill="x",expand=True,padx=14,ipady=8)
        tk.Button(bh,text="Найти",command=self.search_books,bg=GOLD,fg=BG,relief="flat",padx=18,pady=7).pack(side="right")
        self.bookout=tk.Text(books,bg=PANEL,fg=FG,relief="flat",wrap="word",padx=16,pady=14); self.bookout.pack(fill="both",expand=True,padx=12,pady=(0,12))
        self.settings_ui(settings)
    def settings_ui(self,parent):
        w=tk.Frame(parent,bg=BG,padx=28,pady=24); w.pack(fill="both",expand=True)
        tk.Label(w,text="Параметры подключения",bg=BG,fg=GOLD,font=("Segoe UI Semibold",16)).pack(anchor="w",pady=(0,18))
        self.local=tk.BooleanVar(value=bool(self.cfg.get("local",False)))
        tk.Checkbutton(w,text="Использовать локальную модель Ollama",variable=self.local,bg=BG,fg=FG,selectcolor=PANEL2,activebackground=BG).pack(anchor="w",pady=6)
        tk.Label(w,text="Адрес Ollama",bg=BG,fg=MUTED).pack(anchor="w",pady=(12,4))
        self.ollama_url=tk.Entry(w,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat"); self.ollama_url.pack(fill="x",ipady=8); self.ollama_url.insert(0,self.cfg.get("ollama_url","http://127.0.0.1:11434"))
        tk.Label(w,text="Локальная модель (например qwen2.5:3b)",bg=BG,fg=MUTED).pack(anchor="w",pady=(12,4))
        self.local_model=tk.Entry(w,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat"); self.local_model.pack(fill="x",ipady=8); self.local_model.insert(0,self.cfg.get("local_model","qwen2.5:3b"))
        self.cloud=tk.BooleanVar(value=bool(self.cfg.get("cloud",False)))
        tk.Checkbutton(w,text="Разрешить OpenRouter для сложных вопросов",variable=self.cloud,bg=BG,fg=FG,selectcolor=PANEL2,activebackground=BG).pack(anchor="w",pady=6)
        tk.Label(w,text="Модель OpenRouter",bg=BG,fg=MUTED).pack(anchor="w",pady=(18,4))
        self.model=tk.Entry(w,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat"); self.model.pack(fill="x",ipady=9); self.model.insert(0,self.cfg.get("model","openai/gpt-4o-mini"))
        tk.Label(w,text="API-ключ (только в памяти приложения, не сохраняется)",bg=BG,fg=MUTED).pack(anchor="w",pady=(18,4))
        self.keyentry=tk.Entry(w,bg=PANEL2,fg=FG,insertbackground=FG,relief="flat",show="•"); self.keyentry.pack(fill="x",ipady=9)
        if self.key: self.keyentry.insert(0,self.key)
        tk.Button(w,text="Сохранить настройки",command=self.save_settings,bg=GOLD,fg=BG,relief="flat",padx=18,pady=10).pack(anchor="w",pady=20)
        tk.Label(w,text="База данных по умолчанию: %LOCALAPPDATA%\\Skaz. Для общей базы укажи SKAZ_DATA_DIR до запуска. Не запускай два процесса на одной базе во время миграций.",bg=BG,fg=MUTED,wraplength=760,justify="left").pack(anchor="w")
    def save_settings(self):
        self.key=self.keyentry.get().strip(); self.cfg={"model":self.model.get().strip() or "openai/gpt-4o-mini","cloud":self.cloud.get(),"local":self.local.get(),"ollama_url":self.ollama_url.get().strip() or "http://127.0.0.1:11434","local_model":self.local_model.get().strip() or "qwen2.5:3b"}
        CFG.write_text(json.dumps(self.cfg,ensure_ascii=False,indent=2),encoding="utf-8"); self.set_status()
        messagebox.showinfo("Сказ","Настройки сохранены. API-ключ останется только в памяти до закрытия.")
    def set_status(self):
        active=self.cloud.get() and bool(self.key); self.status.configure(text="● OpenRouter включён" if active else "● офлайн-режим",fg="#9cbd8f" if active else "#d2ae75")
    def append(self,label,text,role):
        self.out.insert("end",label+"\n","user" if role=="user" else "skaz"); self.out.insert("end",text+"\n\n","body"); self.out.see("end")
    def load_chat(self):
        for role,text in history():
            self.append("Ты" if role=="user" else "Сказ",text,role); self.messages.append({"role":role,"content":text})
    def send(self):
        if self.busy:return
        text=self.entry.get("1.0","end").strip()
        if not text:return
        self.entry.delete("1.0","end"); self.append("Ты",text,"user"); self.messages.append({"role":"user","content":text}); save("user",text)
        self.busy=True; self.status.configure(text="● думаю…",fg=GOLD)
        cloud_enabled=self.cloud.get(); model=self.model.get().strip(); api_key=self.key
        local_enabled=self.local.get(); local_model=self.local_model.get().strip(); ollama_url=self.ollama_url.get().strip()
        threading.Thread(target=self.worker,args=(text,cloud_enabled,model,api_key,local_enabled,local_model,ollama_url),daemon=True).start()
    def worker(self,text,cloud_enabled,model,api_key,local_enabled,local_model,ollama_url):
        try:
            ctx="\\n".join(("Собеседник: " if m["role"]=="user" else "Сказ: ")+m["content"] for m in self.messages[-13:-1])
            answer=offline_respond(text,context=ctx) if offline_respond else None
            if answer is None and local_enabled:
                try:
                    answer=ask_local(self.messages,local_model,ollama_url,lore(text))
                except Exception:
                    if not (cloud_enabled and api_key): raise
            if answer is None and cloud_enabled and api_key:
                answer=ask_cloud(self.messages,model,api_key,lore(text))
            if answer is None:
                answer="Я пока не могу уверенно ответить без языковой модели. Включи локальную Qwen через Ollama или OpenRouter."
            self.bus.put(("answer",answer))
        except Exception as e:self.bus.put(("error",f"Не удалось получить ответ: {type(e).__name__}: {e}"))
    def poll(self):
        try:
            while True:
                kind,value=self.bus.get_nowait(); self.busy=False
                if kind=="answer":
                    self.append("Сказ",value,"assistant"); self.messages.append({"role":"assistant","content":value}); save("assistant",value)
                else:self.append("Система",value,"assistant")
                self.set_status()
        except queue.Empty:pass
        self.after(120,self.poll)
    def refresh_memory(self):
        self.memtext.delete("1.0","end")
        if not DB.exists():self.memtext.insert("end","База пока не создана.");return
        try:
            with sqlite3.connect(DB) as c:
                tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
                self.memtext.insert("end",f"База: {DB}\n\n")
                for t in tables:
                    n=c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]; self.memtext.insert("end",f"{t:<34} {n:>8} записей\n")
                self.memtext.insert("end","\nПоследние сообщения Telegram (просмотр):\n")
                if "messages" in tables:
                    for name,msg,stamp in c.execute("SELECT display_name,message,created_at FROM messages ORDER BY id DESC LIMIT 12").fetchall()[::-1]:
                        self.memtext.insert("end",f"\n[{stamp or ''}] {name}: {msg[:240]}\n")
        except Exception as e:self.memtext.insert("end",f"Ошибка чтения базы: {e}")
    def search_books(self):
        q=self.query.get().strip().casefold(); self.bookout.delete("1.0","end")
        if len(q)<2:self.bookout.insert("end","Введи хотя бы два символа.");return
        hits=[]; root=BASE/"lore"
        if root.exists():
            for p in root.rglob("*.md"):
                try: lines=p.read_text(encoding="utf-8").splitlines()
                except Exception:continue
                for i,line in enumerate(lines):
                    if q in line.casefold():
                        hits.append((p.name,i+1," ".join(lines[max(0,i-2):i+3])[:700]))
                        if len(hits)>=60:break
                if len(hits)>=60:break
        if not hits:self.bookout.insert("end","Совпадений не найдено.")
        for name,line,excerpt in hits:self.bookout.insert("end",f"{name}:{line}\n{excerpt}\n\n")

if __name__=="__main__":
    App().mainloop()
