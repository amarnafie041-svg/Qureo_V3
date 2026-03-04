# لا تنسى ذكر الله 🤍

import telebot
import os
import json
import subprocess
import sys
import psutil
import shutil
import logging
import threading
import time
from telebot import types
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

# ══════════════════════════════════════════
#           إعداد السجل
# ══════════════════════════════════════════
os.makedirs("LOGS", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("LOGS/bot.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("HOST_BOT")

# ══════════════════════════════════════════
#           الإعدادات
# ══════════════════════════════════════════
TOKEN     = "8703958907:AAEFVOZrDNzIFkFqGjBhRyK3cPMrnw1W104"
ADMIN_ID  = 8665373093
ADMIN_IDS = [8665373093]

bot      = telebot.TeleBot(TOKEN, threaded=True, num_threads=160)
executor = ThreadPoolExecutor(max_workers=160)

DIRS = ["ELITE_HOST", "GHOST_VOLUMES", "SYSTEM_CORES", "LOGS"]
for d in DIRS:
    os.makedirs(d, exist_ok=True)

# ══════════════════════════════════════════
#           قاعدة البيانات
# ══════════════════════════════════════════
DB_FILE = "matrix_db.json"

def load_db():
    default = {
        "auth":      [str(8665373093)],
        "vip":       [],
        "files":     {},
        "pending":   [],
        "banned":    [],
        "scheduled": [],
        "envs":      {},
        "stats":     {"uploads": 0, "kills": 0, "commands": 0, "restarts": 0}
    }
    if not os.path.exists(DB_FILE):
        return default
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for k, v in default.items():
            if k not in data:
                data[k] = v
        return data
    except Exception as e:
        log.error(f"DB load error: {e}")
        return default

db = load_db()

def save():
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(db, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log.error(f"DB save error: {e}")

# ══════════════════════════════════════════
#           الصلاحيات
# ══════════════════════════════════════════
ROLE_ADMIN = "admin"
ROLE_VIP   = "vip"
ROLE_USER  = "user"
ROLE_NONE  = "none"

def get_role(uid: str) -> str:
    if int(uid) in ADMIN_IDS:             return ROLE_ADMIN
    if uid in db.get("vip", []):          return ROLE_VIP
    if uid in db.get("auth", []):         return ROLE_USER
    return ROLE_NONE

# ══════════════════════════════════════════
#           لوحات المفاتيح
# ══════════════════════════════════════════
def admin_kb():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        "⚡ الاستضافة",          "⚙️ الحاويات",
        "💀 إيقاف كل العمليات",  "📡 موارد السيرفر",
        "👥 إدارة المستخدمين",   "🧹 تطهير الذاكرة",
        "📊 الإحصائيات",         "📋 السجلات",
        "🖥️ أوامر Shell",        "📁 متصفح الملفات",
        "⏰ المهام المجدولة",     "🔍 مراقبة العمليات"
    )
    return markup

def vip_kb():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("📂 ملفاتي", "📡 موارد السيرفر", "ℹ️ المساعدة")
    return markup

def user_kb():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    markup.add("📂 ملفاتي", "ℹ️ المساعدة")
    return markup

def make_file_kb(filename):
    markup = types.InlineKeyboardMarkup(row_width=3)
    is_active    = db["files"].get(filename, {}).get("active", False)
    auto_restart = db["files"].get(filename, {}).get("auto_restart", False)
    toggle_text  = "⏹ إيقاف" if is_active else "▶️ تشغيل"
    ar_text      = "🔁 إيقاف Auto" if auto_restart else "🔁 Auto Restart"
    markup.add(
        types.InlineKeyboardButton(toggle_text,  callback_data=f"tog_{filename}"),
        types.InlineKeyboardButton("🔄 إعادة",   callback_data=f"rst_{filename}"),
        types.InlineKeyboardButton("🗑 حذف",     callback_data=f"del_{filename}"),
    )
    markup.add(
        types.InlineKeyboardButton("📋 اللوج",   callback_data=f"log_{filename}"),
        types.InlineKeyboardButton("📥 تحميل",   callback_data=f"dwn_{filename}"),
        types.InlineKeyboardButton(ar_text,       callback_data=f"ar_{filename}"),
    )
    markup.add(
        types.InlineKeyboardButton("🌍 ENV Vars", callback_data=f"env_{filename}"),
        types.InlineKeyboardButton("📊 الموارد",  callback_data=f"res_{filename}"),
        types.InlineKeyboardButton("📦 تثبيت مكاتب", callback_data=f"pip_{filename}"),
    )
    return markup

# ══════════════════════════════════════════
#           تشغيل الملفات
# ══════════════════════════════════════════
running_procs   = {}   # filename -> {"proc": Popen, "pid": int, "started": float}
restart_threads = {}

def _install_requirements(req_path: str, chat_id: int = None):
    """تثبيت المكاتب من requirements.txt"""
    try:
        bot.send_message(chat_id, f"📦 *جارٍ تثبيت المكاتب...*", parse_mode="Markdown") if chat_id else None
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", req_path, "--quiet"],
            capture_output=True, text=True, timeout=120
        )
        out = (result.stdout + result.stderr).strip()
        if result.returncode == 0:
            if chat_id: bot.send_message(chat_id, "✅ *تم تثبيت المكاتب بنجاح!*", parse_mode="Markdown")
            log.info(f"pip install success: {req_path}")
        else:
            if chat_id: bot.send_message(chat_id, f"⚠️ *خطأ في التثبيت:*\n```\n{out[-2000:]}\n```", parse_mode="Markdown")
            log.error(f"pip install failed: {out}")
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        if chat_id: bot.send_message(chat_id, "⏱ انتهى وقت التثبيت (120 ثانية)")
        return False
    except Exception as e:
        log.error(f"Install error: {e}")
        return False

def _install_packages(packages: str, chat_id: int = None):
    """تثبيت مكاتب من نص مباشر"""
    try:
        pkgs = packages.strip().split()
        bot.send_message(chat_id, f"📦 *جارٍ تثبيت:* `{' '.join(pkgs)}`...", parse_mode="Markdown") if chat_id else None
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install"] + pkgs + ["--quiet"],
            capture_output=True, text=True, timeout=120
        )
        out = (result.stdout + result.stderr).strip()
        if result.returncode == 0:
            if chat_id: bot.send_message(chat_id, f"✅ *تم تثبيت:* `{' '.join(pkgs)}`", parse_mode="Markdown")
        else:
            if chat_id: bot.send_message(chat_id, f"⚠️ *خطأ:*\n```\n{out[-2000:]}\n```", parse_mode="Markdown")
        return result.returncode == 0
    except Exception as e:
        if chat_id: bot.send_message(chat_id, f"❌ `{e}`", parse_mode="Markdown")
        return False

def _launch_file(path: str, name: str = None):
    try:
        ext     = os.path.splitext(path)[1].lower()
        log_out = open(f"LOGS/{os.path.basename(path)}.log", "w", encoding="utf-8")
        env     = os.environ.copy()
        if name and name in db.get("envs", {}):
            env.update(db["envs"][name])

        if ext == ".py":
            proc = subprocess.Popen([sys.executable, path],
                                    start_new_session=True,
                                    stdout=log_out, stderr=subprocess.STDOUT, env=env)
        elif ext == ".js":
            proc = subprocess.Popen(["node", path],
                                    start_new_session=True,
                                    stdout=log_out, stderr=subprocess.STDOUT, env=env)
        elif ext == ".sh":
            os.chmod(path, 0o755)
            proc = subprocess.Popen(["bash", path],
                                    start_new_session=True,
                                    stdout=log_out, stderr=subprocess.STDOUT, env=env)
        else:
            return None

        info = {"proc": proc, "pid": proc.pid, "started": time.time()}
        if name:
            running_procs[name] = info
            if name in db["files"]:
                db["files"][name]["active"] = True
                save()
        log.info(f"Launched: {path} (PID: {proc.pid})")
        return proc
    except Exception as e:
        log.error(f"Launch error {path}: {e}")
        return None

def _stop_file(name: str):
    info = running_procs.pop(name, None)
    if info:
        try: info["proc"].terminate()
        except: pass
    if name in db["files"]:
        db["files"][name]["active"] = False
        save()

def _auto_restart_watcher(name: str, path: str):
    while True:
        time.sleep(5)
        if name not in db["files"]: break
        if not db["files"][name].get("auto_restart", False): break
        if not db["files"][name].get("active", False): break
        info = running_procs.get(name)
        if info and info["proc"].poll() is not None:
            log.warning(f"[AUTO-RESTART] {name} crashed, restarting...")
            db["stats"]["restarts"] = db["stats"].get("restarts", 0) + 1
            save()
            _launch_file(path, name)
            try:
                bot.send_message(ADMIN_ID,
                    f"🔁 *إعادة تشغيل تلقائية*\n📄 `{name}`\n🕐 {datetime.now().strftime('%H:%M:%S')}",
                    parse_mode="Markdown")
            except: pass

def enable_auto_restart(name: str, path: str):
    if name in restart_threads and restart_threads[name].is_alive(): return
    t = threading.Thread(target=_auto_restart_watcher, args=(name, path), daemon=True)
    t.start()
    restart_threads[name] = t

# ══════════════════════════════════════════
#           المجدول
# ══════════════════════════════════════════
def schedule_watcher():
    while True:
        time.sleep(30)
        now = datetime.now()
        for task in list(db.get("scheduled", [])):
            try:
                run_at = datetime.strptime(task["run_at"], "%Y-%m-%d %H:%M")
                if now >= run_at and not task.get("done", False):
                    name = task["name"]
                    if name in db["files"]:
                        _launch_file(db["files"][name]["path"], name)
                        task["done"] = True
                        save()
                        bot.send_message(ADMIN_ID,
                            f"⏰ *مهمة مجدولة نُفِّذت!*\n📄 `{name}`",
                            parse_mode="Markdown")
            except Exception as e:
                log.error(f"Scheduler: {e}")

threading.Thread(target=schedule_watcher, daemon=True).start()

# ══════════════════════════════════════════
#           حالات المستخدم (States)
# ══════════════════════════════════════════
user_states   = {}
shell_mode    = set()

# ══════════════════════════════════════════
#           /start
# ══════════════════════════════════════════
@bot.message_handler(commands=['start'])
def start(m):
    uid  = str(m.from_user.id)
    name = m.from_user.first_name or "مستخدم"
    if uid in db.get("banned", []):
        bot.send_message(m.chat.id, "🚫 أنت محظور."); return
    role = get_role(uid)
    if role == ROLE_ADMIN:
        bot.send_message(m.chat.id,
            f"🔱 *مرحباً يا معلم* `{name}`\n━━━━━━━━━━━━━━━━━\n"
            f"📂 الملفات: `{len(db['files'])}` | ⚡ نشط: `{len(running_procs)}`\n"
            f"👤 Users: `{len(db['auth'])}` | ⭐ VIP: `{len(db.get('vip',[]))}`",
            parse_mode="Markdown", reply_markup=admin_kb())
    elif role == ROLE_VIP:
        bot.send_message(m.chat.id, f"⭐ *أهلاً {name}!* — VIP",
            parse_mode="Markdown", reply_markup=vip_kb())
    elif role == ROLE_USER:
        bot.send_message(m.chat.id, f"✅ *أهلاً {name}!*",
            parse_mode="Markdown", reply_markup=user_kb())
    else:
        if uid not in db["pending"]:
            db["pending"].append(uid); save()
        bot.send_message(m.chat.id, "⏳ طلبك قيد المراجعة.")
        markup = types.InlineKeyboardMarkup(row_width=3)
        markup.add(
            types.InlineKeyboardButton("✅ قبول", callback_data=f"auth_{uid}"),
            types.InlineKeyboardButton("⭐ VIP",  callback_data=f"vip_{uid}"),
            types.InlineKeyboardButton("❌ حظر",  callback_data=f"ban_{uid}")
        )
        try:
            bot.send_message(ADMIN_ID,
                f"🚨 *طلب دخول*\n👤 [{name}](tg://user?id={uid})\n🆔 `{uid}`",
                parse_mode="Markdown", reply_markup=markup)
        except: pass

@bot.message_handler(commands=['myfiles'])
def my_files(m):
    uid = str(m.from_user.id); role = get_role(uid)
    if role == ROLE_NONE: return
    files = [f for f, v in db["files"].items()
             if v.get("owner") == uid or role == ROLE_ADMIN]
    if not files:
        bot.send_message(m.chat.id, "📂 لا توجد ملفات."); return
    for name in files:
        info  = db["files"][name]
        state = "✅ يعمل" if info.get("active") else "❌ متوقف"
        ar    = " 🔁" if info.get("auto_restart") else ""
        bot.send_message(m.chat.id,
            f"📄 *{name}*{ar}\n{state} | 📦 `{info.get('size',0)//1024} KB` | 🕐 {info.get('uploaded_at','؟')}",
            parse_mode="Markdown",
            reply_markup=make_file_kb(name) if role in [ROLE_ADMIN, ROLE_VIP] else None)

# ══════════════════════════════════════════
#           Callbacks
# ══════════════════════════════════════════
@bot.callback_query_handler(func=lambda c: True)
def handle_callbacks(call):
    uid   = str(call.from_user.id)
    role  = get_role(uid)
    parts = call.data.split("_", 1)
    action, target = parts[0], (parts[1] if len(parts) > 1 else "")

    def only_admin():
        if role != ROLE_ADMIN:
            bot.answer_callback_query(call.id, "❌"); return True
        return False

    def admin_or_vip():
        if role not in [ROLE_ADMIN, ROLE_VIP]:
            bot.answer_callback_query(call.id, "❌"); return True
        return False

    # ── قبول ──────────────────────────────────
    if action == "auth":
        if only_admin(): return
        if target not in db["auth"]: db["auth"].append(target)
        if target in db["pending"]:  db["pending"].remove(target)
        save()
        try: bot.send_message(target, "✅ *تمت الموافقة!*", parse_mode="Markdown", reply_markup=user_kb())
        except: pass
        bot.answer_callback_query(call.id, "✅")
        try: bot.edit_message_text(f"✅ قُبِل `{target}`", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        except: pass

    # ── VIP ─────────────────────────────────
    elif action == "vip":
        if only_admin(): return
        if target not in db["auth"]:         db["auth"].append(target)
        if target not in db.get("vip", []):  db.setdefault("vip", []).append(target)
        if target in db["pending"]:          db["pending"].remove(target)
        save()
        try: bot.send_message(target, "⭐ *تمت ترقيتك VIP!*", parse_mode="Markdown", reply_markup=vip_kb())
        except: pass
        bot.answer_callback_query(call.id, "⭐ VIP")
        try: bot.edit_message_text(f"⭐ `{target}` أصبح VIP", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        except: pass

    # ── حظر ─────────────────────────────────
    elif action == "ban":
        if only_admin(): return
        if target not in db.get("banned", []): db.setdefault("banned", []).append(target)
        for lst in ["auth", "vip", "pending"]:
            if target in db.get(lst, []): db[lst].remove(target)
        save()
        try: bot.send_message(target, "🚫 تم حظرك.")
        except: pass
        bot.answer_callback_query(call.id, "🚫 محظور")
        try: bot.edit_message_text(f"🚫 محظور: `{target}`", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        except: pass

    # ── رفع الحظر ───────────────────────────
    elif action == "unban":
        if only_admin(): return
        if target in db.get("banned", []): db["banned"].remove(target)
        if target not in db["auth"]:       db["auth"].append(target)
        save()
        try: bot.send_message(target, "✅ رُفع الحظر عنك.")
        except: pass
        bot.answer_callback_query(call.id, "✅ رُفع الحظر")

    # ── تبديل تشغيل ─────────────────────────
    elif action == "tog":
        if admin_or_vip(): return
        if target in db["files"]:
            is_active = db["files"][target].get("active", False)
            if is_active:
                _stop_file(target)
                bot.answer_callback_query(call.id, "⏹ متوقف")
            else:
                _launch_file(db["files"][target]["path"], target)
                bot.answer_callback_query(call.id, "▶️ يعمل")
            try: bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=make_file_kb(target))
            except: pass

    # ── إعادة تشغيل ─────────────────────────
    elif action == "rst":
        if admin_or_vip(): return
        if target in db["files"]:
            _stop_file(target)
            time.sleep(0.5)
            _launch_file(db["files"][target]["path"], target)
            bot.answer_callback_query(call.id, "🔄 تمت الإعادة")

    # ── حذف ─────────────────────────────────
    elif action == "del":
        if admin_or_vip(): return
        if target in db["files"]:
            path = db["files"][target].get("path", "")
            _stop_file(target)
            try:
                if os.path.exists(path): os.remove(path)
            except: pass
            del db["files"][target]
            db.get("envs", {}).pop(target, None)
            save()
            bot.answer_callback_query(call.id, "🗑 تم الحذف")
            try: bot.edit_message_text(f"🗑 حُذف `{target}`", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
            except: pass

    # ── لوج ─────────────────────────────────
    elif action == "log":
        if admin_or_vip(): return
        bot.answer_callback_query(call.id)
        log_path = f"LOGS/{target}.log"
        if os.path.exists(log_path):
            with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()[-30:]
            text = "".join(lines).strip() or "(لا يوجد output)"
            if len(text) > 3500: text = "..." + text[-3500:]
            bot.send_message(call.message.chat.id,
                f"📋 *لوج: {target}*\n```\n{text}\n```", parse_mode="Markdown")
        else:
            bot.send_message(call.message.chat.id, "📋 لا يوجد لوج بعد.")

    # ── تحميل ───────────────────────────────
    elif action == "dwn":
        if admin_or_vip(): return
        bot.answer_callback_query(call.id)
        if target in db["files"]:
            path = db["files"][target].get("path", "")
            if os.path.exists(path):
                with open(path, 'rb') as f:
                    bot.send_document(call.message.chat.id, f, caption=f"📥 `{target}`", parse_mode="Markdown")
            else:
                bot.send_message(call.message.chat.id, "❌ الملف غير موجود.")

    # ── Auto Restart ─────────────────────────
    elif action == "ar":
        if only_admin(): return
        if target in db["files"]:
            current = db["files"][target].get("auto_restart", False)
            db["files"][target]["auto_restart"] = not current
            save()
            if not current:
                enable_auto_restart(target, db["files"][target]["path"])
                bot.answer_callback_query(call.id, "🔁 Auto Restart مفعّل")
            else:
                bot.answer_callback_query(call.id, "⏹ Auto Restart متوقف")
            try: bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=make_file_kb(target))
            except: pass

    # ── موارد العملية ────────────────────────
    elif action == "res":
        bot.answer_callback_query(call.id)
        info = running_procs.get(target)
        if not info:
            bot.send_message(call.message.chat.id, f"❌ `{target}` غير مشغّل.", parse_mode="Markdown"); return
        try:
            p = psutil.Process(info["pid"])
            uptime = int(time.time() - info["started"])
            h, r = divmod(uptime, 3600); mins, s = divmod(r, 60)
            bot.send_message(call.message.chat.id,
                f"📊 *موارد: {target}*\n━━━━━━━━━━━━━━━━━\n"
                f"🔢 PID: `{info['pid']}`\n"
                f"🖥️ CPU: `{p.cpu_percent(interval=0.5)}%`\n"
                f"💾 RAM: `{p.memory_info().rss//1024//1024} MB`\n"
                f"⏱ Uptime: `{h:02d}:{mins:02d}:{s:02d}`\n"
                f"🔧 Threads: `{p.num_threads()}`",
                parse_mode="Markdown")
        except psutil.NoSuchProcess:
            bot.send_message(call.message.chat.id, "⚠️ العملية انتهت.")

    # ── ENV ──────────────────────────────────
    elif action == "env":
        if only_admin(): return
        bot.answer_callback_query(call.id)
        envs = db.get("envs", {}).get(target, {})
        text = "\n".join([f"`{k}` = `{v}`" for k, v in envs.items()]) or "لا توجد متغيرات."
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("➕ إضافة",    callback_data=f"envadd_{target}"),
            types.InlineKeyboardButton("🗑 مسح الكل", callback_data=f"envclear_{target}")
        )
        bot.send_message(call.message.chat.id,
            f"🌍 *ENV: {target}*\n━━━━━━━━━━━━━━━━━\n{text}",
            parse_mode="Markdown", reply_markup=markup)

    elif action == "envadd":
        if only_admin(): return
        bot.answer_callback_query(call.id)
        user_states[uid] = {"action": "add_env", "file": target}
        bot.send_message(call.message.chat.id,
            "🌍 أرسل المتغير:\n`KEY=VALUE`\nمثال: `API_KEY=abc123`", parse_mode="Markdown")

    elif action == "envclear":
        if only_admin(): return
        db.setdefault("envs", {})[target] = {}
        save()
        bot.answer_callback_query(call.id, "🗑 تم المسح")

    # ── تشغيل فوري بدون مكاتب ───────────────
    elif action == "runnow":
        if admin_or_vip(): return
        user_states.pop(uid, None)
        if target in db["files"]:
            _launch_file(db["files"][target]["path"], target)
            bot.answer_callback_query(call.id, "🚀 جارٍ التشغيل")
            bot.send_message(call.message.chat.id,
                f"🚀 تم تشغيل `{target}`", parse_mode="Markdown")
        else:
            bot.answer_callback_query(call.id, "❌ الملف غير موجود")

    # ── تثبيت مكاتب ─────────────────────────
    elif action == "pip":
        if only_admin(): return
        bot.answer_callback_query(call.id)
        user_states[uid] = {"action": "pip_install", "file": target}
        bot.send_message(call.message.chat.id,
            f"📦 *تثبيت مكاتب لـ* `{target}`\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"اكتب المكاتب اللي محتاجها:\n"
            f"مثال: `requests flask aiohttp`\n\n"
            f"أو ابعت ملف `requirements.txt` مباشرة.",
            parse_mode="Markdown")

    # ── جدولة ────────────────────────────────
    elif action == "sched":
        if only_admin(): return
        bot.answer_callback_query(call.id)
        user_states[uid] = {"action": "schedule", "file": target}
        bot.send_message(call.message.chat.id,
            f"⏰ أرسل وقت تشغيل `{target}`:\n`YYYY-MM-DD HH:MM`\nمثال: `2025-12-01 08:00`",
            parse_mode="Markdown")

# ══════════════════════════════════════════
#           رفع الملفات
# ══════════════════════════════════════════
@bot.message_handler(content_types=['document'])
def handle_upload(m):
    uid = str(m.from_user.id); role = get_role(uid)
    if uid in db.get("banned", []): return
    if role == ROLE_NONE:
        bot.reply_to(m, "🚫 ليس لديك صلاحية الرفع."); return

    def deploy():
        try:
            file_name = m.document.file_name
            ext       = os.path.splitext(file_name)[1].lower()
            path      = f"ELITE_HOST/{file_name}"
            raw       = bot.download_file(bot.get_file(m.document.file_id).file_path)
            with open(path, 'wb') as f: f.write(raw)

            db["files"][file_name] = {
                "owner":       uid, "active": False, "path": path,
                "size":        len(raw), "auto_restart": False,
                "uploaded_at": datetime.now().strftime('%Y-%m-%d %H:%M'), "ext": ext
            }
            db["stats"]["uploads"] = db["stats"].get("uploads", 0) + 1
            save()

            msg = (f"✅ *تم الرفع!*\n📄 `{file_name}`\n📦 `{len(raw)//1024} KB`")

            if role in [ROLE_ADMIN, ROLE_VIP]:
                # لو requirements.txt → ثبّت تلقائياً
                if file_name == "requirements.txt":
                    bot.reply_to(m, msg, parse_mode="Markdown")
                    # لو في ملف منتظر تشغيله بعد التثبيت
                    pending = user_states.get(uid, {}).get("action") == "waiting_run"
                    pending_file = user_states.pop(uid, {}).get("pending_file")
                    _install_requirements(path, m.chat.id)
                    if pending and pending_file and pending_file in db["files"]:
                        _launch_file(db["files"][pending_file]["path"], pending_file)
                        bot.send_message(m.chat.id, f"🚀 تم تشغيل `{pending_file}` بعد التثبيت!", parse_mode="Markdown")
                    return
                # لو ملف py/js/sh → اطلب requirements.txt الأول
                if ext in [".py", ".js", ".sh"]:
                    bot.reply_to(m, msg, parse_mode="Markdown", reply_markup=make_file_kb(file_name))
                    user_states[uid] = {"action": "waiting_run", "pending_file": file_name}
                    markup = types.InlineKeyboardMarkup(row_width=2)
                    markup.add(
                        types.InlineKeyboardButton("▶️ شغّل بدون مكاتب", callback_data=f"runnow_{file_name}"),
                        types.InlineKeyboardButton("📦 مكاتب من نص",     callback_data=f"pip_{file_name}")
                    )
                    bot.send_message(m.chat.id,
                        f"📦 *هل الملف محتاج مكاتب؟*\n"
                        f"━━━━━━━━━━━━━━━━━\n"
                        f"• ابعت ملف `requirements.txt` وهيتثبّت تلقائياً ثم يشتغل\n"
                        f"• أو اضغط *شغّل بدون مكاتب* لو مش محتاج",
                        parse_mode="Markdown", reply_markup=markup)
                else:
                    bot.reply_to(m, msg, parse_mode="Markdown", reply_markup=make_file_kb(file_name))
            else:
                bot.reply_to(m, msg, parse_mode="Markdown")
                markup = types.InlineKeyboardMarkup()
                markup.add(
                    types.InlineKeyboardButton("▶️ تشغيل", callback_data=f"tog_{file_name}"),
                    types.InlineKeyboardButton("🗑 حذف",   callback_data=f"del_{file_name}")
                )
                bot.send_message(ADMIN_ID,
                    f"📤 *ملف جديد*\n👤 `{uid}`\n📄 `{file_name}`\n📦 `{len(raw)//1024} KB`",
                    parse_mode="Markdown", reply_markup=markup)
            log.info(f"Upload: {file_name} by {uid}")
        except Exception as e:
            log.error(f"Upload error: {e}")
            bot.reply_to(m, f"❌ خطأ: `{e}`", parse_mode="Markdown")

    executor.submit(deploy)

# ══════════════════════════════════════════
#           Shell
# ══════════════════════════════════════════
def run_shell(chat_id, cmd):
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True,
                                text=True, timeout=30, env=os.environ.copy())
        out = (result.stdout + result.stderr).strip() or "(لا يوجد output)"
        db["stats"]["commands"] = db["stats"].get("commands", 0) + 1; save()
        if len(out) > 3500: out = out[-3500:] + "\n...(مقطوع)"
        bot.send_message(chat_id, f"```\n{out}\n```", parse_mode="Markdown")
    except subprocess.TimeoutExpired:
        bot.send_message(chat_id, "⏱ انتهى الوقت (30 ثانية)")
    except Exception as e:
        bot.send_message(chat_id, f"❌ `{e}`", parse_mode="Markdown")

# ══════════════════════════════════════════
#           المعالج الرئيسي
# ══════════════════════════════════════════
@bot.message_handler(func=lambda m: True)
def main_handler(m):
    uid  = str(m.from_user.id)
    role = get_role(uid)
    text = m.text or ""
    if uid in db.get("banned", []): return

    # ── States ───────────────────────────────
    if uid in user_states:
        state = user_states.pop(uid)
        if state["action"] == "add_env":
            fname = state["file"]
            if "=" in text:
                k, v = text.split("=", 1)
                db.setdefault("envs", {}).setdefault(fname, {})[k.strip()] = v.strip()
                save()
                bot.reply_to(m, f"✅ `{k.strip()}` = `{v.strip()}`", parse_mode="Markdown")
            else:
                bot.reply_to(m, "❌ الصيغة: `KEY=VALUE`", parse_mode="Markdown")
            return
        if state["action"] == "pip_install":
            def do_install():
                _install_packages(text, m.chat.id)
            executor.submit(do_install)
            return
        if state["action"] == "schedule":
            fname = state["file"]
            try:
                datetime.strptime(text.strip(), "%Y-%m-%d %H:%M")
                db.setdefault("scheduled", []).append({"name": fname, "run_at": text.strip(), "done": False})
                save()
                bot.reply_to(m, f"⏰ جُدوِل `{fname}` في `{text.strip()}`", parse_mode="Markdown")
            except ValueError:
                bot.reply_to(m, "❌ الصيغة: `YYYY-MM-DD HH:MM`", parse_mode="Markdown")
            return

    # ── وضع Shell ────────────────────────────
    if uid in shell_mode:
        if text == "❌ خروج من Shell":
            shell_mode.discard(uid)
            bot.reply_to(m, "🔙 خرجت من Shell Mode.", reply_markup=admin_kb())
        elif role == ROLE_ADMIN:
            run_shell(m.chat.id, text)
        return

    # ── مستخدم عادي ─────────────────────────
    if role == ROLE_USER:
        if text == "📂 ملفاتي":      my_files(m)
        elif text == "ℹ️ المساعدة":  _help(m)
        return

    if role == ROLE_VIP:
        if text == "📂 ملفاتي":          my_files(m)
        elif text == "ℹ️ المساعدة":     _help(m)
        elif text == "📡 موارد السيرفر": _stats(m)
        return

    if role != ROLE_ADMIN: return

    # ══ أدمن ══

    if text == "⚡ الاستضافة":
        total_kb = sum(v.get("size", 0) for v in db["files"].values()) // 1024
        ar_count = sum(1 for v in db["files"].values() if v.get("auto_restart"))
        sched_pending = len([t for t in db.get("scheduled", []) if not t.get("done")])
        bot.reply_to(m,
            f"⚡ *نظام الاستضافة*\n━━━━━━━━━━━━━━━━━\n"
            f"📂 الملفات: `{len(db['files'])}` | 💾 `{total_kb} KB`\n"
            f"🔄 نشط: `{len(running_procs)}` | 🔁 Auto: `{ar_count}`\n"
            f"⏰ مجدولة: `{sched_pending}`",
            parse_mode="Markdown")

    elif text == "💀 إيقاف كل العمليات":
        count = 0
        for name in list(running_procs.keys()):
            _stop_file(name); count += 1
        db["stats"]["kills"] = db["stats"].get("kills", 0) + 1; save()
        bot.reply_to(m, f"💀 *تم إيقاف {count} عملية.*", parse_mode="Markdown")

    elif text == "📡 موارد السيرفر":
        _stats(m)

    elif text == "⚙️ الحاويات":
        if not db["files"]:
            bot.reply_to(m, "📂 لا توجد ملفات."); return
        for name, info in db["files"].items():
            state = "✅ يعمل" if info.get("active") else "❌ متوقف"
            ar    = " 🔁" if info.get("auto_restart") else ""
            bot.send_message(m.chat.id,
                f"📄 *{name}*{ar}\n{state} | 👤 `{info.get('owner','؟')}` | 📦 `{info.get('size',0)//1024} KB`",
                parse_mode="Markdown", reply_markup=make_file_kb(name))

    elif text == "👥 إدارة المستخدمين":
        lines = [("⭐ " if u in db.get("vip", []) else "👤 ") + f"`{u}`" for u in db["auth"][:10]]
        bot.reply_to(m,
            f"👥 *المستخدمون*\n━━━━━━━━━━━━━━━━━\n"
            f"✅ `{len(db['auth'])}` | ⭐ `{len(db.get('vip',[]))}` | "
            f"⏳ `{len(db['pending'])}` | 🚫 `{len(db.get('banned',[]))}`\n\n"
            + "\n".join(lines), parse_mode="Markdown")
        for uid_p in db["pending"][:5]:
            markup = types.InlineKeyboardMarkup(row_width=3)
            markup.add(
                types.InlineKeyboardButton("✅", callback_data=f"auth_{uid_p}"),
                types.InlineKeyboardButton("⭐", callback_data=f"vip_{uid_p}"),
                types.InlineKeyboardButton("❌", callback_data=f"ban_{uid_p}")
            )
            bot.send_message(m.chat.id, f"⏳ `{uid_p}`", parse_mode="Markdown", reply_markup=markup)

    elif text == "🧹 تطهير الذاكرة":
        for name in list(running_procs.keys()): _stop_file(name)
        try:
            shutil.rmtree("ELITE_HOST"); os.makedirs("ELITE_HOST", exist_ok=True)
            db["files"].clear(); save()
        except Exception as e: log.error(f"Clean: {e}")
        bot.reply_to(m, "🧹 *تم التطهير.*", parse_mode="Markdown")

    elif text == "📊 الإحصائيات":
        s = db["stats"]
        bot.reply_to(m,
            f"📊 *الإحصائيات*\n━━━━━━━━━━━━━━━━━\n"
            f"📤 الرفعات: `{s.get('uploads',0)}`\n"
            f"💀 الإيقافات: `{s.get('kills',0)}`\n"
            f"🖥️ أوامر Shell: `{s.get('commands',0)}`\n"
            f"🔁 إعادات تلقائية: `{s.get('restarts',0)}`\n"
            f"👤 المستخدمون: `{len(db['auth'])}`",
            parse_mode="Markdown")

    elif text == "📋 السجلات":
        path = "LOGS/bot.log"
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()[-25:]
            out = "".join(lines)
            if len(out) > 3500: out = out[-3500:]
            bot.reply_to(m, f"```\n{out}\n```", parse_mode="Markdown")
        else:
            bot.reply_to(m, "📋 لا يوجد سجل.")

    elif text == "🖥️ أوامر Shell":
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("❌ خروج من Shell")
        shell_mode.add(uid)
        bot.reply_to(m,
            "🖥️ *Shell Mode نشط*\nاكتب أي أمر Linux.\n`❌ خروج من Shell` للخروج.",
            parse_mode="Markdown", reply_markup=markup)

    elif text == "📁 متصفح الملفات":
        files_list = os.listdir("ELITE_HOST")
        if not files_list:
            bot.reply_to(m, "📁 المجلد فارغ."); return
        lines = []
        for f in files_list:
            size = os.path.getsize(f"ELITE_HOST/{f}") // 1024
            lines.append(f"📄 `{f}` — {size} KB")
        markup = types.InlineKeyboardMarkup()
        for f in files_list[:8]:
            markup.add(types.InlineKeyboardButton(f"📥 {f}", callback_data=f"dwn_{f}"))
        bot.reply_to(m,
            "📁 *ELITE\\_HOST:*\n" + "\n".join(lines),
            parse_mode="Markdown", reply_markup=markup)

    elif text == "⏰ المهام المجدولة":
        tasks = [t for t in db.get("scheduled", []) if not t.get("done")]
        lines = [f"📄 `{t['name']}` ← `{t['run_at']}`" for t in tasks] or ["لا توجد مهام مجدولة."]
        bot.reply_to(m, "⏰ *المهام المجدولة:*\n" + "\n".join(lines), parse_mode="Markdown")
        if db["files"]:
            markup = types.InlineKeyboardMarkup()
            for name in list(db["files"].keys())[:8]:
                markup.add(types.InlineKeyboardButton(f"⏰ {name}", callback_data=f"sched_{name}"))
            bot.send_message(m.chat.id, "اختر ملفاً لجدولته:", reply_markup=markup)

    elif text == "🔍 مراقبة العمليات":
        if not running_procs:
            bot.reply_to(m, "🔍 لا توجد عمليات نشطة."); return
        lines = []
        for name, info in running_procs.items():
            uptime = int(time.time() - info.get("started", time.time()))
            h, r = divmod(uptime, 3600); mins, s = divmod(r, 60)
            try:
                p = psutil.Process(info["pid"])
                lines.append(f"📄 `{name}`\nPID:`{info['pid']}` CPU:`{p.cpu_percent(interval=0.1)}%` RAM:`{p.memory_info().rss//1024//1024}MB` ⏱`{h:02d}:{mins:02d}:{s:02d}`")
            except: lines.append(f"📄 `{name}` — ⚠️ انتهت")
        bot.reply_to(m, "🔍 *العمليات:*\n\n" + "\n\n".join(lines), parse_mode="Markdown")

# ══════════════════════════════════════════
#           دوال مساعدة
# ══════════════════════════════════════════
def _stats(m):
    mem  = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    net  = psutil.net_io_counters()
    bot.reply_to(m,
        f"📊 *السيرفر*\n━━━━━━━━━━━━━━━━━\n"
        f"🖥️ CPU: `{psutil.cpu_percent(interval=1)}%`\n"
        f"💾 RAM: `{mem.percent}%` ({mem.used//1024//1024}/{mem.total//1024//1024} MB)\n"
        f"💿 Disk: `{disk.percent}%` ({disk.used//1024//1024//1024}/{disk.total//1024//1024//1024} GB)\n"
        f"🌐 ↑ `{net.bytes_sent//1024//1024} MB` | ↓ `{net.bytes_recv//1024//1024} MB`\n"
        f"⚡ عمليات: `{len(running_procs)}` | 🔧 Threads: `{threading.active_count()}`",
        parse_mode="Markdown")

def _help(m):
    bot.send_message(m.chat.id,
        "📖 *المساعدة*\n━━━━━━━━━━━━━━━━━\n"
        "• أرسل `.py` أو `.js` أو `.sh` لرفعه\n"
        "• `/start` — الرئيسية\n"
        "• `/myfiles` — ملفاتك\n",
        parse_mode="Markdown")

# ══════════════════════════════════════════
#           التشغيل
# ══════════════════════════════════════════
if __name__ == "__main__":
    log.info("🚀 ELITE HOST BOT v2 — بدء التشغيل")
    try:
        bot.send_message(ADMIN_ID,
            f"🟢 *البوت يعمل! v2*\n🕐 {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            parse_mode="Markdown", reply_markup=admin_kb())
    except Exception as e:
        log.warning(f"Startup: {e}")
    bot.infinity_polling(skip_pending=True, timeout=60, long_polling_timeout=60)
