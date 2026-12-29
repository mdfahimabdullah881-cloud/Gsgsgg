import os, time, uuid, math, sqlite3, asyncio, logging, threading, html, tempfile, datetime, calendar, secrets
import httpx
from telegram import (Update, ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton)
from telegram.ext import (Application, CommandHandler, MessageHandler,
                          CallbackQueryHandler, ContextTypes, filters)

logging.basicConfig(level=logging.INFO)

# ================= CONFIG =================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9051376244:AAHeivrAVSjUGos_3mR9pu6BLgnrEUFAJ_Q")
OTP_API_KEY = os.environ.get("OTP_API_KEY", "og_7f2501e76b85f2195742dac2498b7c1d86557182")
ADMINS = {int(x) for x in os.environ.get("ADMIN_IDS", "8667651231").split(",") if x.strip()}  # মাস্টার অ্যাডমিন
DB = os.environ.get("DB_PATH", "bot.db")
BASE = "https://otpgmail.net/v1"
TZ_OFFSET = float(os.environ.get("TZ_OFFSET", "6"))  # বাংলাদেশ সময়
START_TS = time.time()
DAILY_BACKUP_AFTER = 24 * 3600 - 600  # ২৪ ঘণ্টা শেষের ১০ মিনিট আগে

ROLE_BN = {"user": "ইউজার", "agent": "এজেন্ট", "reseller": "রিসেলার"}
PERMS = {"stats": "📊 স্ট্যাটাস", "bal": "💵 ব্যালেন্স/রিফান্ড", "users": "👥 ইউজার/অ্যাপ্লিকেশন",
         "bc": "📢 ব্রডকাস্ট", "prod": "📦 প্রোডাক্ট/প্রাইস", "pay": "💳 পেমেন্ট", "agents": "🤝 এজেন্ট/রিসেলার"}

# ================= BUTTONS =================
BTN_RENT, BTN_BAL, BTN_DEP = "📧 ইমেইল ভাড়া নিন", "💰 ব্যালেন্স", "➕ ডিপোজিট"
BTN_ORD, BTN_PROF, BTN_PROMO = "📋 আমার অর্ডার", "👤 প্রোফাইল", "🎁 প্রোমো কোড"
BTN_SUP, BTN_ADMIN, BTN_BACK = "📞 সাপোর্ট", "🛠 অ্যাডমিন প্যানেল", "⬅️ পিছনে"
BTN_AGENT, BTN_RESELL, BTN_DASH = "🤝 এজেন্ট হন", "🏪 রিসেলার হন", "📈 ড্যাশবোর্ড"
D_WD, D_TEAM, D_LINK, D_PAY = "💸 উইথড্র", "👥 আমার টিম", "🔗 টিম লিংক", "✏️ পেমেন্ট তথ্য"
D_KEY, D_DOC, D_NEWKEY = "🔑 API কী", "📘 API ডক", "🔄 নতুন API কী"
G_APPLY, G_KEY = "📝 অ্যাপ্লাই করুন", "🔑 কী দিন"
P_USER, P_AGENT, P_RES = "✏️ ইউজার প্রাইস", "✏️ এজেন্ট প্রাইস", "✏️ রিসেলার প্রাইস"
P_STOCK, P_RESET = "🔁 স্টক অন/অফ", "♻️ প্রাইস রিসেট"

A_STATS, A_ORD, A_BAL, A_REFUND, A_PROMO = "📊 স্ট্যাটাস", "🧾 সর্বশেষ অর্ডার", "💵 ব্যালেন্স যোগ/কাটা", "↩️ অর্ডার রিফান্ড", "🎁 প্রোমো তৈরি"
A_BAN, A_USER, A_KEY, A_BC = "🚫 ব্যান/আনব্যান", "🔎 ইউজার খুঁজুন", "🔑 অ্যাক্সেস কী", "📢 ব্রডকাস্ট"
A_PROD, A_MK, A_RATE = "📦 প্রোডাক্ট ম্যানেজ", "💹 ডিফল্ট মার্কআপ %", "💱 কারেন্সি রেট"
A_METH, A_MIN = "💳 পেমেন্ট মেথড", "💲 মিন ডিপোজিট"
A_ROLE, A_AGENTS, A_WD = "🎖 রোল/কমিশন", "📋 এজেন্ট/রিসেলার", "💸 উইথড্র সেটিং"
A_STAFF, A_PRIV, A_APIURL = "👮 স্টাফ ও রোল", "🔒 প্রাইভেট মোড", "🌐 API ইউআরএল"
A_SUP, A_MAINT, A_SUPBAL, A_JOIN = "📞 সাপোর্ট সেট", "🔧 মেইনটেন্যান্স", "🔑 সাপ্লায়ার ব্যালেন্স", "📣 ফোর্স জয়েন"
A_REF, A_WEL, A_LOW, A_BK = "👥 রেফার %", "📝 ওয়েলকাম মেসেজ", "⚠️ লো ব্যালেন্স অ্যালার্ট", "🗄 ব্যাকআপ"
ADMIN_BTNS = [  # (বাটন, দরকারি পারমিশন) master = শুধু মাস্টার অ্যাডমিন
    (A_STATS, "stats"), (A_ORD, "stats"), (A_BAL, "bal"), (A_REFUND, "bal"), (A_PROMO, "bal"),
    (A_BAN, "users"), (A_USER, "users"), (A_KEY, "users"), (A_BC, "bc"),
    (A_PROD, "prod"), (A_MK, "prod"), (A_RATE, "prod"), (A_METH, "pay"), (A_MIN, "pay"),
    (A_ROLE, "agents"), (A_AGENTS, "agents"), (A_WD, "master"), (A_STAFF, "master"),
    (A_PRIV, "master"), (A_APIURL, "master"), (A_SUP, "master"), (A_MAINT, "master"),
    (A_SUPBAL, "master"), (A_JOIN, "master"), (A_REF, "master"), (A_WEL, "master"),
    (A_LOW, "master"), (A_BK, "master")]
B_NOW, B_RESTORE, B_TOKEN = "📤 এখনই ব্যাকআপ", "♻️ রিস্টোর", "🤖 ব্যাকআপ বট টোকেন"
B_CHAT, B_INT, B_INFO = "🆔 ব্যাকআপ চ্যাট আইডি", "⏱ অতিরিক্ত ইন্টারভাল", "ℹ️ ব্যাকআপ স্ট্যাটাস"
BK_BTNS = [B_NOW, B_RESTORE, B_TOKEN, B_CHAT, B_INT, B_INFO]
ADMIN_PERM = dict(ADMIN_BTNS)
ADMIN_PERM.update({b: "master" for b in BK_BTNS})


# ================= DATABASE =================
def db():
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def q(sql, args=(), one=False, commit=False):
    c = db()
    cur = c.execute(sql, args)
    if commit:
        c.commit()
    rows = cur.fetchone() if one else cur.fetchall()
    n = cur.rowcount
    c.close()
    return n if commit else rows


def qi(sql, args=()):
    c = db()
    cur = c.execute(sql, args)
    c.commit()
    i = cur.lastrowid
    c.close()
    return i


def init_db():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, balance INTEGER DEFAULT 0,
        banned INTEGER DEFAULT 0, joined INTEGER, referred_by INTEGER, role TEXT DEFAULT 'user',
        status TEXT DEFAULT 'approved', username TEXT, phone TEXT, email TEXT, address TEXT,
        earnings INTEGER DEFAULT 0, comm_pct REAL, api_key TEXT, pay_method TEXT, pay_info TEXT);
    CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, user_id INTEGER, email TEXT, service TEXT,
        price INTEGER, codes_sent INTEGER DEFAULT 0, created INTEGER, closed INTEGER DEFAULT 0,
        refunded INTEGER DEFAULT 0, last_code TEXT, base INTEGER DEFAULT 0, comm INTEGER DEFAULT 0,
        comm_to INTEGER, comm_paid INTEGER DEFAULT 0, source TEXT DEFAULT 'bot');
    CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
        amount INTEGER, proof TEXT, status TEXT DEFAULT 'pending', created INTEGER, method TEXT);
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS promos(code TEXT PRIMARY KEY, amount INTEGER, max_uses INTEGER, used INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS promo_uses(code TEXT, user_id INTEGER, PRIMARY KEY(code, user_id));
    CREATE TABLE IF NOT EXISTS prod(code TEXT, domain TEXT, p_user INTEGER, p_agent INTEGER, p_reseller INTEGER,
        status TEXT DEFAULT 'on', PRIMARY KEY(code, domain));
    CREATE TABLE IF NOT EXISTS methods(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, info TEXT, enabled INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS staff(user_id INTEGER PRIMARY KEY, perms TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, kind TEXT,
        name TEXT, email TEXT, phone TEXT, address TEXT, photo TEXT, pay_method TEXT, pay_info TEXT,
        group_link TEXT, group_photo TEXT, status TEXT DEFAULT 'pending', created INTEGER);
    CREATE TABLE IF NOT EXISTS keys(key TEXT PRIMARY KEY, user_id INTEGER, used INTEGER DEFAULT 0, created INTEGER);
    CREATE TABLE IF NOT EXISTS withdrawals(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount INTEGER,
        method TEXT, info TEXT, status TEXT DEFAULT 'pending', created INTEGER);
    CREATE TABLE IF NOT EXISTS idem(k TEXT, user_id INTEGER, resp TEXT, created INTEGER, PRIMARY KEY(k, user_id));
    """)
    for sql in ["ALTER TABLE users ADD COLUMN referred_by INTEGER", "ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'user'",
                "ALTER TABLE users ADD COLUMN status TEXT DEFAULT 'approved'", "ALTER TABLE users ADD COLUMN username TEXT",
                "ALTER TABLE users ADD COLUMN phone TEXT", "ALTER TABLE users ADD COLUMN email TEXT",
                "ALTER TABLE users ADD COLUMN address TEXT", "ALTER TABLE users ADD COLUMN earnings INTEGER DEFAULT 0",
                "ALTER TABLE users ADD COLUMN comm_pct REAL", "ALTER TABLE users ADD COLUMN api_key TEXT",
                "ALTER TABLE users ADD COLUMN pay_method TEXT", "ALTER TABLE users ADD COLUMN pay_info TEXT",
                "ALTER TABLE orders ADD COLUMN last_code TEXT", "ALTER TABLE orders ADD COLUMN base INTEGER DEFAULT 0",
                "ALTER TABLE orders ADD COLUMN comm INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN comm_to INTEGER",
                "ALTER TABLE orders ADD COLUMN comm_paid INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN source TEXT DEFAULT 'bot'",
                "ALTER TABLE deposits ADD COLUMN method TEXT"]:
        try:
            c.execute(sql)
        except sqlite3.OperationalError:
            pass
    c.commit()
    c.close()


def get(k, default=""):
    r = q("SELECT v FROM settings WHERE k=?", (k,), one=True)
    return r["v"] if r else default


def setv(k, v):
    q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)), commit=True)


def urow(uid):
    return q("SELECT * FROM users WHERE id=?", (uid,), one=True)


def is_staff(uid):
    return uid in ADMINS or q("SELECT 1 FROM staff WHERE user_id=?", (uid,), one=True) is not None


def has_perm(uid, perm):
    if uid in ADMINS:
        return True
    if perm == "master":
        return False
    r = q("SELECT perms FROM staff WHERE user_id=?", (uid,), one=True)
    return bool(r) and perm in (r["perms"] or "").split(",")


def staff_ids(perm):
    ids = set(ADMINS)
    for r in q("SELECT user_id, perms FROM staff"):
        if perm in (r["perms"] or "").split(","):
            ids.add(r["user_id"])
    return ids


def ensure_user(u, ref=None):
    r = urow(u.id)
    if r:
        if r["username"] != u.username:
            q("UPDATE users SET username=? WHERE id=?", (u.username, u.id), commit=True)
        return False
    status = "new" if get("private", "1") == "1" else "approved"
    q("INSERT INTO users(id,name,joined,referred_by,status,username) VALUES(?,?,?,?,?,?)",
      (u.id, u.full_name, int(time.time()), ref, status, u.username), commit=True)
    return True


def charge(uid, amt):
    return q("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?", (amt, uid, amt), commit=True) == 1


def credit(uid, amt):
    q("UPDATE users SET balance=balance+? WHERE id=?", (amt, uid), commit=True)


def local_now():
    return datetime.datetime.fromtimestamp(time.time() + TZ_OFFSET * 3600, datetime.timezone.utc)


def month_start_ts():
    n = local_now()
    return calendar.timegm((n.year, n.month, 1, 0, 0, 0)) - TZ_OFFSET * 3600


def refund_order(oid):
    """একবারই রিফান্ড হবে। সফল হলে অর্ডারের রো রিটার্ন করে।"""
    o = q("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if not o:
        return None
    if q("UPDATE orders SET refunded=1, closed=1 WHERE id=? AND refunded=0", (oid,), commit=True) != 1:
        return None
    credit(o["user_id"], o["price"])
    if o["comm_paid"] and o["comm_to"] and o["comm"]:
        q("UPDATE users SET earnings=MAX(0,earnings-?) WHERE id=?", (o["comm"], o["comm_to"]), commit=True)
    return o


# ================= PRICING / CATALOG =================
def tier_price(role, it):
    col = {"agent": "p_agent", "reseller": "p_reseller"}.get(role, "p_user")
    p = it.get("p")
    if p is not None and p[col] is not None:
        return int(p[col])
    key, dflt = {"agent": ("mk_agent", "10"), "reseller": ("mk_reseller", "5")}.get(role, ("markup", "20"))
    return max(1, math.ceil(it["base"] * (1 + float(get(key, dflt)) / 100)))


def build_catalog(services):
    """সাপ্লায়ারের সার্ভিস লিস্ট থেকে প্রোডাক্ট (সার্ভিস + ডোমেইন) বানায়"""
    rate = float(get("rate", "0.005"))
    st = {(r["code"], r["domain"]): r for r in q("SELECT * FROM prod")}
    items = {}
    for s in services:
        best = {}
        for o in s.get("offers", []):
            key = (0 if (o.get("stock") or 0) > 0 else 1, o["price"])
            cur = best.get(o["domain"])
            if cur is None or key < cur[0]:
                best[o["domain"]] = (key, o)
        for dom, (key, o) in best.items():
            p = st.get((s["code"], dom))
            status = p["status"] if p else "on"
            items[(s["code"], dom)] = dict(
                code=s["code"], name=s["name"], domain=dom, base=max(1, math.ceil(o["price"] * rate)),
                stock=o.get("stock") or 0, warehouse=o["warehouse"], status=status, p=p,
                instock=(o.get("stock") or 0) > 0 and status != "out")
    return items


_SC = {"t": 0, "data": None}


async def fetch_catalog():
    if not _SC["data"] or time.time() - _SC["t"] > 15:
        res = await api("GET", "/services")
        if not res.get("success"):
            return None, err(res)
        _SC.update(t=time.time(), data=res["data"])
    return build_catalog(_SC["data"]), None


def fetch_catalog_sync():
    if not _SC["data"] or time.time() - _SC["t"] > 15:
        res = api_sync("GET", "/services")
        if not res.get("success"):
            return None, err(res)
        _SC.update(t=time.time(), data=res["data"])
    return build_catalog(_SC["data"]), None


def comm_info(uid, unit, base):
    """টিম মেম্বারের অর্ডারে আপলাইন এজেন্ট/রিসেলার কত কমিশন পাবে"""
    r = urow(uid)
    if not r or r["role"] != "user" or not r["referred_by"] or r["referred_by"] == uid:
        return None, 0
    up = urow(r["referred_by"])
    if not up or up["role"] not in ("agent", "reseller"):
        return None, 0
    pct = up["comm_pct"] if up["comm_pct"] is not None else float(get("comm_" + up["role"], "30" if up["role"] == "agent" else "20"))
    return up["id"], int(max(0, unit - base) * pct / 100)


# ================= SUPPLIER API =================
def _hdr(extra=None):
    return {"Authorization": f"Bearer {OTP_API_KEY}", "User-Agent": "Mozilla/5.0", **(extra or {})}


async def api(method, path, **kw):
    headers = _hdr(kw.pop("headers", None))
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.request(method, BASE + path, params={"lang": "en"}, headers=headers, **kw)
        return r.json()
    except Exception as e:
        return {"success": False, "error": {"code": "NETWORK", "message": str(e)[:100]}}


def api_sync(method, path, **kw):
    headers = _hdr(kw.pop("headers", None))
    try:
        r = httpx.request(method, BASE + path, params={"lang": "en"}, headers=headers, timeout=30, **kw)
        return r.json()
    except Exception as e:
        return {"success": False, "error": {"code": "NETWORK", "message": str(e)[:100]}}


def err(res):
    e = res.get("error") or {}
    return f'{e.get("code", "ERROR")}: {e.get("message", "")}'


# ================= KEYBOARDS =================
def kb(rows):
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def home_kb(uid):
    r = urow(uid)
    role = r["role"] if r else "user"
    rows = [[BTN_RENT], [BTN_BAL, BTN_DEP], [BTN_ORD, BTN_PROF], [BTN_PROMO, BTN_SUP]]
    rows.append([BTN_AGENT, BTN_RESELL] if role == "user" else [BTN_DASH])
    if is_staff(uid):
        rows.append([BTN_ADMIN])
    return kb(rows)


def admin_kb(uid):
    btns = [b for b, p in ADMIN_BTNS if has_perm(uid, p)]
    return kb([btns[i:i + 2] for i in range(0, len(btns), 2)] + [[BTN_BACK]])


def bk_kb():
    return kb([BK_BTNS[i:i + 2] for i in range(0, len(BK_BTNS), 2)] + [[BTN_ADMIN]])


def gate_kb():
    return kb([[G_APPLY, G_KEY], [BTN_SUP]])


async def home(update, text="🏠 মেইন মেনু"):
    await update.message.reply_text(text, reply_markup=home_kb(update.effective_user.id))


async def notify(bot, perm, text, markup=None, photo=None):
    for a in staff_ids(perm):
        try:
            if photo:
                await bot.send_photo(a, photo, caption=text[:1000], reply_markup=markup)
            else:
                await bot.send_message(a, text, reply_markup=markup)
        except Exception:
            pass


# ================= BACKUP SYSTEM =================
def make_backup_file(prefix="backup"):
    path = os.path.join(tempfile.gettempdir(), f"{prefix}_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.db")
    src, dst = sqlite3.connect(DB), sqlite3.connect(path)
    src.backup(dst)
    dst.close()
    src.close()
    return path


async def send_backup(app, reason="অটো"):
    path = await asyncio.to_thread(make_backup_file)
    u = q("SELECT COUNT(*) c, COALESCE(SUM(balance),0) b FROM users", one=True)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    caption = (f"🗄 ব্যাকআপ ({reason})\n👥 {u['c']} ইউজার | 💰 {u['b']}৳\n🕒 {now}\n\n"
               "রিস্টোর করতে: অ্যাডমিন প্যানেল > ব্যাকআপ > রিস্টোর এ এই ফাইলটা পাঠান।")
    with open(path, "rb") as f:
        data = f.read()
    fname = os.path.basename(path)
    token, chat, ok = get("bk_token"), get("bk_chat") or str(sorted(ADMINS)[0]), False
    if token:
        try:
            async with httpx.AsyncClient(timeout=120) as c:
                r = await c.post(f"https://api.telegram.org/bot{token}/sendDocument",
                                 data={"chat_id": chat, "caption": caption}, files={"document": (fname, data)})
            ok = r.json().get("ok", False)
        except Exception:
            logging.exception("backup bot send failed")
    if not ok:
        for a in ADMINS:
            try:
                await app.bot.send_document(a, document=data, filename=fname,
                                            caption=caption + "\n\n⚠️ ব্যাকআপ বট সেট নেই বা কাজ করেনি, তাই এখানে পাঠানো হলো।")
            except Exception:
                pass
    try:
        os.remove(path)
    except Exception:
        pass
    setv("last_backup", now)
    return ok


async def do_restore(update, ctx):
    doc = update.message.document
    f = await ctx.bot.get_file(doc.file_id)
    tmp = os.path.join(tempfile.gettempdir(), "restore_in.db")
    await f.download_to_drive(tmp)
    try:
        s = sqlite3.connect(tmp)
        names = {r[0] for r in s.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"users", "orders", "settings"} <= names:
            raise ValueError("not a backup")
        await asyncio.to_thread(make_backup_file, "before_restore")
        dst = sqlite3.connect(DB)
        s.backup(dst)
        dst.close()
        s.close()
        init_db()
        n = q("SELECT COUNT(*) c FROM users", one=True)["c"]
        await update.message.reply_text(f"✅ রিস্টোর সম্পন্ন! {n} জন ইউজারের ডাটা ফিরে এসেছে।", reply_markup=bk_kb())
    except Exception:
        await update.message.reply_text("❌ এটা সঠিক ব্যাকআপ ফাইল না। বট থেকে পাওয়া .db ফাইলটাই পাঠান।", reply_markup=bk_kb())
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass


# ================= RENT FLOW =================
async def show_services(update, ctx, only=None):
    items, e = await fetch_catalog()
    if e:
        return await update.message.reply_text("❌ " + e)
    role = urow(update.effective_user.id)["role"]
    svcs = {}
    for it in sorted(items.values(), key=lambda x: (not x["instock"], x["name"].lower())):
        if it["instock"]:
            label = f'{it["name"]} ({it["domain"]}) | {tier_price(role, it)}৳'
        else:
            label = f'❌ {it["name"]} ({it["domain"]}) | স্টক আউট'
        svcs[label] = it
    if only:
        svcs = {k: v for k, v in svcs.items() if only.lower() in k.lower()}
        if not svcs:
            return await update.message.reply_text("কিছু পাওয়া যায়নি, অন্য নাম লিখুন।")
    labels = list(svcs)[:60]
    ctx.user_data.update(state="svc", svcs=svcs)
    rows = [labels[i:i + 2] for i in range(0, len(labels), 2)] + [[BTN_BACK]]
    await update.message.reply_text("সার্ভিস বেছে নিন (নাম লিখে সার্চও করতে পারেন):", reply_markup=kb(rows))


async def do_rent(update, ctx, qty):
    d, uid = ctx.user_data, update.effective_user.id
    it = d["item"]
    role = urow(uid)["role"]
    unit = tier_price(role, it)
    total = unit * qty
    if not charge(uid, total):
        d.clear()
        return await home(update, f"❌ ব্যালেন্স কম। দরকার {total}৳, আপনার আছে {urow(uid)['balance']}৳")
    body = {"service": it["code"], "quantity": qty, "domain": it["domain"], "warehouse": it["warehouse"]}
    res = await api("POST", "/orders", json=body, headers={"Idempotency-Key": str(uuid.uuid4())})
    if not res.get("success") or not res.get("data"):
        credit(uid, total)
        d.clear()
        return await home(update, "❌ ইনবক্স পাওয়া যায়নি, টাকা ফেরত দেওয়া হয়েছে। একটু পরে চেষ্টা করুন।")
    orders = res["data"]
    credit(uid, unit * (qty - len(orders)))
    up, comm = comm_info(uid, unit, it["base"])
    for od in orders:
        q("INSERT OR IGNORE INTO orders(id,user_id,email,service,price,created,base,comm,comm_to,source) VALUES(?,?,?,?,?,?,?,?,?,'bot')",
          (od["orderId"], uid, od["email"], it["name"], unit, int(time.time()), it["base"], comm, up), commit=True)
        ik = InlineKeyboardMarkup([[InlineKeyboardButton("❌ বাতিল", callback_data=f'cx:{od["orderId"]}'),
                                    InlineKeyboardButton("🔄 নতুন কোড", callback_data=f'nc:{od["orderId"]}')]])
        await update.message.reply_text(
            f'✅ {html.escape(it["name"])}\n📧 <code>{html.escape(od["email"])}</code>\n'
            f'ওয়েবসাইটে এই ইমেইল দিন, কোড এলে এখানে চলে আসবে ⏳', parse_mode="HTML", reply_markup=ik)
    d.clear()
    await home(update, f"💰 বর্তমান ব্যালেন্স: {urow(uid)['balance']}৳")


# ================= BACKGROUND JOBS =================
async def poller(app):
    while True:
        try:
            for o in q("SELECT * FROM orders WHERE closed=0"):
                res = await api("GET", f'/orders/{o["id"]}')
                if not res.get("success"):
                    continue
                d = res["data"]
                otp = d.get("otp") or []
                if len(otp) > o["codes_sent"]:
                    for it in otp[o["codes_sent"]:]:
                        code = str(it.get("code"))
                        q("UPDATE orders SET last_code=? WHERE id=?", (code, o["id"]), commit=True)
                        if o["source"] == "bot":
                            try:
                                await app.bot.send_message(o["user_id"], f'🔑 কোড: <code>{html.escape(code)}</code>\n📧 {html.escape(o["email"])}', parse_mode="HTML")
                            except Exception:
                                pass
                    if o["codes_sent"] == 0 and o["comm"] and o["comm_to"] and not o["comm_paid"]:
                        q("UPDATE users SET earnings=earnings+? WHERE id=?", (o["comm"], o["comm_to"]), commit=True)
                        q("UPDATE orders SET comm_paid=1 WHERE id=?", (o["id"],), commit=True)
                        try:
                            await app.bot.send_message(o["comm_to"], f'💸 টিম কমিশন +{o["comm"]}৳')
                        except Exception:
                            pass
                    q("UPDATE orders SET codes_sent=? WHERE id=?", (len(otp), o["id"]), commit=True)
                if d.get("status") == "cancelled":
                    if o["codes_sent"] == 0 and refund_order(o["id"]) and o["source"] == "bot":
                        try:
                            await app.bot.send_message(o["user_id"], f'↩️ কোড আসেনি, {o["price"]}৳ ফেরত দেওয়া হয়েছে ({o["email"]})')
                        except Exception:
                            pass
                    q("UPDATE orders SET closed=1 WHERE id=?", (o["id"],), commit=True)
                elif time.time() - o["created"] > 3600:
                    q("UPDATE orders SET closed=1 WHERE id=?", (o["id"],), commit=True)
                await asyncio.sleep(0.3)
        except Exception:
            logging.exception("poller")
        await asyncio.sleep(4)


async def scheduler(app):
    did_daily, last_int, last_low = False, time.time(), 0
    while True:
        await asyncio.sleep(30)
        try:
            if not did_daily and time.time() - START_TS >= DAILY_BACKUP_AFTER:
                did_daily = True
                await send_backup(app, "২৪ ঘণ্টা শেষের ১০ মিনিট আগে")
            hrs = float(get("bk_int", "0") or 0)
            if hrs > 0 and time.time() - last_int >= hrs * 3600:
                last_int = time.time()
                await send_backup(app, f"প্রতি {hrs:g} ঘণ্টা")
            if time.time() - last_low > 6 * 3600:
                res = await api("GET", "/balance")
                if res.get("success") and res["data"]["balance"] < int(get("low_bal", "2000")):
                    last_low = time.time()
                    for a in ADMINS:
                        await app.bot.send_message(a, f"⚠️ সাপ্লায়ার ব্যালেন্স কমে গেছে: {res['data']['balance']} (VND)। রিচার্জ করুন।")
        except Exception:
            logging.exception("scheduler")


# ================= APPLICATIONS (access / agent / reseller) =================
STEPS = {
    "access": [("name", "আপনার পূর্ণ নাম লিখুন", "t"), ("address", "আপনার ঠিকানা লিখুন", "t"),
               ("email", "আপনার ইমেইল অ্যাড্রেস লিখুন", "t")],
    "agent": [("name", "আপনার পূর্ণ নাম লিখুন", "t"), ("email", "ইমেইল অ্যাড্রেস লিখুন", "t"),
              ("phone", "ফোন নাম্বার লিখুন", "t"), ("address", "ঠিকানা লিখুন", "t"),
              ("photo", "নিজের একটা পরিষ্কার ছবি পাঠান 📷", "p"),
              ("pay_method", "পেমেন্ট মেথড কী? (যেমন বিকাশ, নগদ, ব্যাংক)", "t"),
              ("pay_info", "পেমেন্ট নাম্বার/অ্যাকাউন্ট তথ্য লিখুন", "t")],
}
STEPS["reseller"] = STEPS["agent"] + [("group_link", "আপনার গ্রুপের লিংক দিন", "t"), ("group_photo", "গ্রুপের একটা ছবি/স্ক্রিনশট পাঠান 📷", "p")]


async def start_app(update, ctx, kind):
    uid = update.effective_user.id
    if q("SELECT 1 FROM applications WHERE user_id=? AND kind=? AND status='pending'", (uid, kind), one=True):
        return await update.message.reply_text("⏳ আপনার আবেদন আগে থেকেই রিভিউতে আছে।")
    ctx.user_data.update(state="app", app={"kind": kind, "i": 0, "data": {}})
    intro = {"access": "📝 অ্যাক্সেসের আবেদন", "agent": "🤝 এজেন্ট আবেদন", "reseller": "🏪 রিসেলার আবেদন"}[kind]
    await update.message.reply_text(f"{intro}\nবাতিল করতে পিছনে চাপুন।\n\n{STEPS[kind][0][1]}", reply_markup=kb([[BTN_BACK]]))


async def app_step(update, ctx, t):
    m, d, u = update.message, ctx.user_data, update.effective_user
    a = d["app"]
    steps = STEPS[a["kind"]]
    key, prompt, typ = steps[a["i"]]
    if typ == "p":
        if not m.photo:
            return await m.reply_text("ছবি পাঠান 📷")
        a["data"][key] = m.photo[-1].file_id
    else:
        if not t:
            return await m.reply_text("লিখে পাঠান।")
        if key == "email" and "@" not in t:
            return await m.reply_text("সঠিক ইমেইল দিন।")
        a["data"][key] = t[:150]
    a["i"] += 1
    if a["i"] < len(steps):
        return await m.reply_text(steps[a["i"]][1])
    dt, kind = a["data"], a["kind"]
    d.clear()
    aid = qi("INSERT INTO applications(user_id,kind,name,email,phone,address,photo,pay_method,pay_info,group_link,group_photo,created)"
             " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
             (u.id, kind, dt.get("name"), dt.get("email"), dt.get("phone"), dt.get("address"), dt.get("photo"),
              dt.get("pay_method"), dt.get("pay_info"), dt.get("group_link"), dt.get("group_photo"), int(time.time())))
    if kind == "access":
        q("UPDATE users SET status='pending' WHERE id=?", (u.id,), commit=True)
    text = (f"📥 নতুন আবেদন #{aid} ({ {'access': 'অ্যাক্সেস', 'agent': 'এজেন্ট', 'reseller': 'রিসেলার'}[kind] })\n"
            f"🆔 {u.id} | @{u.username or '-'} | {u.full_name}\n")
    for k, lbl in [("name", "নাম"), ("email", "ইমেইল"), ("phone", "ফোন"), ("address", "ঠিকানা"),
                   ("pay_method", "পেমেন্ট মেথড"), ("pay_info", "পেমেন্ট তথ্য"), ("group_link", "গ্রুপ লিংক")]:
        if dt.get(k):
            text += f"{lbl}: {dt[k]}\n"
    ik = InlineKeyboardMarkup([[InlineKeyboardButton("✅ অ্যাপ্রুভ", callback_data=f"ap:{aid}"),
                                InlineKeyboardButton("❌ রিজেক্ট", callback_data=f"ar:{aid}")]])
    perm = "users" if kind == "access" else "agents"
    if dt.get("group_photo"):
        await notify(ctx.bot, perm, f"🏪 আবেদন #{aid} এর গ্রুপের ছবি", photo=dt["group_photo"])
    await notify(ctx.bot, perm, text, markup=ik, photo=dt.get("photo"))
    back = gate_kb() if kind == "access" else home_kb(u.id)
    await m.reply_text("✅ আবেদন জমা হয়েছে। অ্যাডমিন রিভিউ করে জানাবেন।", reply_markup=back)


async def gate(update, ctx, t):
    m, u, d = update.message, update.effective_user, ctx.user_data
    r = urow(u.id)
    if t.startswith("/start") or t == BTN_BACK:
        d.clear()
        return await m.reply_text("🔒 এটা একটি প্রাইভেট বট। ব্যবহার করতে অ্যাপ্লাই করুন, অ্যাডমিন অ্যাপ্রুভ করলে একটা কী পাবেন, ওটা দিয়ে আনলক হবে।", reply_markup=gate_kb())
    if t == G_APPLY:
        if r["status"] == "pending":
            return await m.reply_text("⏳ আপনার আবেদন রিভিউতে আছে। কী পেলে 🔑 কী দিন চাপুন।")
        return await start_app(update, ctx, "access")
    if t == G_KEY:
        d["state"] = "key"
        return await m.reply_text("অ্যাডমিনের দেওয়া কী টা পেস্ট করুন:", reply_markup=kb([[BTN_BACK]]))
    if t == BTN_SUP:
        return await m.reply_text("📞 সাপোর্ট: " + (get("sup") or "এখনো সেট করা হয়নি"))
    st = d.get("state")
    if st == "app":
        return await app_step(update, ctx, t)
    if st == "key":
        k = t.strip().upper()
        row = q("SELECT * FROM keys WHERE key=? AND used=0", (k,), one=True)
        if row and (row["user_id"] is None or row["user_id"] == u.id):
            q("UPDATE keys SET used=1 WHERE key=?", (k,), commit=True)
            q("UPDATE users SET status='approved' WHERE id=?", (u.id,), commit=True)
            d.clear()
            return await home(update, "✅ আনলক হয়েছে! স্বাগতম 🎉")
        return await m.reply_text("❌ কী ভুল বা আগেই ব্যবহার হয়ে গেছে।")
    await m.reply_text("🔒 আগে অ্যাপ্লাই করুন বা কী দিন।", reply_markup=gate_kb())


# ================= AGENT / RESELLER DASHBOARD =================
def dash_kb(role):
    rows = [[D_WD, D_TEAM], [D_LINK, D_PAY]]
    if role == "reseller":
        rows += [[D_KEY, D_DOC], [D_NEWKEY]]
    return kb(rows + [[BTN_BACK]])


def comm_pct_of(r):
    if r["comm_pct"] is not None:
        return r["comm_pct"]
    return float(get("comm_" + r["role"], "30" if r["role"] == "agent" else "20"))


def next_wd_text():
    day = int(get("wd_day", "10"))
    n = local_now()
    y, mo = (n.year, n.month) if n.day <= day else ((n.year + 1, 1) if n.month == 12 else (n.year, n.month + 1))
    return f"{day}/{mo}/{y}"


async def show_dash(update, ctx):
    uid = update.effective_user.id
    r = urow(uid)
    team = q("SELECT COUNT(*) c FROM users WHERE referred_by=?", (uid,), one=True)["c"]
    txt = (f"📈 {ROLE_BN[r['role']]} ড্যাশবোর্ড\n💰 আয় (উইথড্র যোগ্য): {r['earnings']}৳\n👥 আপনার টিম: {team} জন\n"
           f"📊 কমিশন: {comm_pct_of(r):g}% (টিমের প্রতিটা অর্ডারের লাভ থেকে)\n"
           f"💸 উইথড্র: প্রতি মাসের {get('wd_day', '10')} তারিখ ({'চালু' if get('wd_on', '1') == '1' else 'বন্ধ'}) | মিনিমাম {get('wd_min', '100')}৳\n"
           f"📅 পরবর্তী উইথড্র: {next_wd_text()}\n"
           f"💳 পেমেন্ট তথ্য: {r['pay_method'] or '-'} {r['pay_info'] or ''}\n"
           f"🏷 আপনার প্রাইস: প্রোডাক্ট লিস্টে {ROLE_BN[r['role']]} রেটে দেখাবে")
    await update.message.reply_text(txt, reply_markup=dash_kb(r["role"]))


async def request_withdraw(update, ctx):
    m, uid = update.message, update.effective_user.id
    r = urow(uid)
    if get("wd_on", "1") != "1":
        return await m.reply_text("❌ উইথড্র এখন বন্ধ আছে।")
    if local_now().day != int(get("wd_day", "10")):
        return await m.reply_text(f"❌ উইথড্র শুধু প্রতি মাসের {get('wd_day', '10')} তারিখে। পরবর্তী: {next_wd_text()}")
    if q("SELECT 1 FROM withdrawals WHERE user_id=? AND status!='rejected' AND created>=?", (uid, month_start_ts()), one=True):
        return await m.reply_text("❌ এই মাসে আপনি আগেই উইথড্র করেছেন।")
    mn = int(get("wd_min", "100"))
    if r["earnings"] < mn:
        return await m.reply_text(f"❌ মিনিমাম {mn}৳ লাগবে। আপনার আয় {r['earnings']}৳")
    if not r["pay_method"] or not r["pay_info"]:
        return await m.reply_text("আগে ✏️ পেমেন্ট তথ্য সেট করুন।")
    amt = r["earnings"]
    if q("UPDATE users SET earnings=earnings-? WHERE id=? AND earnings>=?", (amt, uid, amt), commit=True) != 1:
        return await m.reply_text("❌ আবার চেষ্টা করুন।")
    wid = qi("INSERT INTO withdrawals(user_id,amount,method,info,created) VALUES(?,?,?,?,?)", (uid, amt, r["pay_method"], r["pay_info"], int(time.time())))
    ik = InlineKeyboardMarkup([[InlineKeyboardButton("✅ পেমেন্ট করেছি", callback_data=f"wa:{wid}"),
                                InlineKeyboardButton("❌ রিজেক্ট", callback_data=f"wr:{wid}")]])
    await notify(ctx.bot, "agents", f"💸 উইথড্র #{wid}\n👤 {r['name']} ({uid}) {ROLE_BN[r['role']]}\n💰 {amt}৳\n💳 {r['pay_method']}: {r['pay_info']}", markup=ik)
    await m.reply_text(f"✅ {amt}৳ উইথড্রের অনুরোধ পাঠানো হয়েছে।")


def api_doc_text():
    base = get("api_url") or "https://YOUR-BOT-URL"
    return build_api_doc(base)


# ================= PRODUCT MANAGER (admin) =================
async def prod_list(update, ctx, only=None):
    items, e = await fetch_catalog()
    if e:
        return await update.message.reply_text("❌ " + e)
    labels = {f'{it["name"]} ({it["domain"]})': k for k, it in sorted(items.items(), key=lambda x: x[1]["name"].lower())}
    if only:
        labels = {k: v for k, v in labels.items() if only.lower() in k.lower()}
        if not labels:
            return await update.message.reply_text("কিছু পাওয়া যায়নি, অন্য নাম লিখুন।")
    ctx.user_data.update(state="ap_list", aplist=labels)
    ls = list(labels)[:70]
    rows = [ls[i:i + 2] for i in range(0, len(ls), 2)] + [[BTN_ADMIN]]
    await update.message.reply_text("প্রোডাক্ট বেছে নিন (নাম লিখে সার্চ করুন):", reply_markup=kb(rows))


async def prod_detail(update, ctx, key):
    items, e = await fetch_catalog()
    it = items.get(key) if items else None
    if not it:
        return await update.message.reply_text("❌ প্রোডাক্ট পাওয়া যায়নি" + (f" ({e})" if e else ""))
    ctx.user_data.update(state="ap_item", pk=key)

    def line(role, lbl, col):
        custom = it["p"] is not None and it["p"][col] is not None
        return f"{lbl}: {tier_price(role, it)}৳{' (কাস্টম)' if custom else ' (অটো)'}"
    txt = (f"📦 {it['name']} ({it['domain']})\nসাপ্লায়ার খরচ: {it['base']}৳ | সাপ্লায়ার স্টক: {it['stock']}\n"
           f"{line('user', '👤 ইউজার', 'p_user')}\n{line('agent', '🤝 এজেন্ট', 'p_agent')}\n{line('reseller', '🏪 রিসেলার', 'p_reseller')}\n"
           f"স্ট্যাটাস: {'❌ স্টক আউট (অ্যাডমিন)' if it['status'] == 'out' else '✅ চালু'}")
    await update.message.reply_text(txt, reply_markup=kb([[P_USER, P_AGENT], [P_RES, P_STOCK], [P_RESET], [BTN_ADMIN]]))


def prod_set(code, dom, **cols):
    q("INSERT OR IGNORE INTO prod(code,domain) VALUES(?,?)", (code, dom), commit=True)
    for k, v in cols.items():
        q(f"UPDATE prod SET {k}=? WHERE code=? AND domain=?", (v, code, dom), commit=True)


async def prod_state(update, ctx, st, t):
    d, m = ctx.user_data, update.message
    if st == "ap_list":
        key = d["aplist"].get(t)
        return await prod_detail(update, ctx, key) if key else await prod_list(update, ctx, only=t)
    code, dom = d["pk"]
    if st == "ap_item":
        col = {P_USER: "p_user", P_AGENT: "p_agent", P_RES: "p_reseller"}.get(t)
        if col:
            d.update(state="ap_price", col=col)
            return await m.reply_text("নতুন প্রাইস লিখুন (শুধু সংখ্যা)। অটো প্রাইসে ফিরতে auto লিখুন।")
        if t == P_STOCK:
            r = q("SELECT status FROM prod WHERE code=? AND domain=?", (code, dom), one=True)
            prod_set(code, dom, status="on" if (r and r["status"] == "out") else "out")
        elif t == P_RESET:
            prod_set(code, dom, p_user=None, p_agent=None, p_reseller=None)
        else:
            return await m.reply_text("নিচের বাটন ব্যবহার করুন।")
        return await prod_detail(update, ctx, (code, dom))
    if st == "ap_price":
        if t.lower() == "auto":
            prod_set(code, dom, **{d["col"]: None})
        elif t.isdigit() and int(t) > 0:
            prod_set(code, dom, **{d["col"]: int(t)})
        else:
            return await m.reply_text("সংখ্যা লিখুন, যেমন 15 (অথবা auto)।")
        return await prod_detail(update, ctx, (code, dom))


# ================= STAFF MANAGER =================
def staff_editor(uid):
    r = q("SELECT perms FROM staff WHERE user_id=?", (uid,), one=True)
    perms = set((r["perms"] if r else "").split(","))
    rows = [[InlineKeyboardButton(("✅ " if k in perms else "❌ ") + v, callback_data=f"sp:{uid}:{k}")] for k, v in PERMS.items()]
    rows.append([InlineKeyboardButton("🗑 স্টাফ থেকে সরান", callback_data=f"sx:{uid}")])
    return InlineKeyboardMarkup(rows)


# ================= ADMIN PANEL =================
async def admin_btn(update, ctx, t):
    d, m, uid = ctx.user_data, update.message, update.effective_user.id
    d.clear()
    if t == BTN_ADMIN:
        return await m.reply_text("🛠 অ্যাডমিন প্যানেল", reply_markup=admin_kb(uid))
    if not has_perm(uid, ADMIN_PERM.get(t, "master")):
        return await m.reply_text("⛔ এই অপশনের অনুমতি আপনার নেই।")
    if t == A_BK:
        return await m.reply_text("🗄 ব্যাকআপ সেটিংস", reply_markup=bk_kb())
    if t == A_PROD:
        return await prod_list(update, ctx)
    if t == A_STATS:
        u = q("SELECT COUNT(*) c, COALESCE(SUM(balance),0) b FROM users", one=True)
        o = q("SELECT COUNT(*) c, COALESCE(SUM(price),0) s FROM orders WHERE refunded=0", one=True)
        t24 = q("SELECT COUNT(*) c, COALESCE(SUM(price),0) s FROM orders WHERE refunded=0 AND created>?", (time.time() - 86400,), one=True)
        n24 = q("SELECT COUNT(*) c FROM users WHERE joined>?", (time.time() - 86400,), one=True)["c"]
        pd = q("SELECT COUNT(*) c FROM deposits WHERE status='pending'", one=True)["c"]
        pw = q("SELECT COUNT(*) c FROM withdrawals WHERE status='pending'", one=True)["c"]
        ag = q("SELECT COUNT(*) c FROM users WHERE role='agent'", one=True)["c"]
        rs = q("SELECT COUNT(*) c FROM users WHERE role='reseller'", one=True)["c"]
        return await m.reply_text(
            f"👥 ইউজার: {u['c']} (আজ নতুন {n24}) | 🤝 এজেন্ট {ag} | 🏪 রিসেলার {rs}\n💰 ইউজারদের মোট ব্যালেন্স: {u['b']}৳\n"
            f"📦 মোট অর্ডার: {o['c']} | বিক্রি {o['s']}৳\n📆 গত ২৪ ঘণ্টা: {t24['c']} অর্ডার | {t24['s']}৳\n"
            f"⏳ পেন্ডিং ডিপোজিট: {pd} | পেন্ডিং উইথড্র: {pw}\n"
            f"🔒 প্রাইভেট মোড: {'ON' if get('private', '1') == '1' else 'OFF'} | 🔧 মেইনটেন্যান্স: {'ON' if get('maint') == '1' else 'OFF'}")
    if t == A_MAINT:
        setv("maint", "0" if get("maint") == "1" else "1")
        return await m.reply_text("মেইনটেন্যান্স এখন " + ("ON" if get("maint") == "1" else "OFF"))
    if t == A_PRIV:
        setv("private", "0" if get("private", "1") == "1" else "1")
        return await m.reply_text("🔒 প্রাইভেট মোড এখন " + ("ON (অ্যাপ্লাই + কী লাগবে)" if get("private", "1") == "1" else "OFF (সবাই ঢুকতে পারবে)"))
    if t == A_KEY:
        k = secrets.token_hex(4).upper()
        q("INSERT INTO keys(key,user_id,created) VALUES(?,NULL,?)", (k, int(time.time())), commit=True)
        return await m.reply_text(f"🔑 নতুন অ্যাক্সেস কী (একবার ব্যবহার করা যাবে, যে কেউ):\n{k}")
    if t == A_SUPBAL:
        res = await api("GET", "/balance")
        return await m.reply_text(f"🔑 সাপ্লায়ার ব্যালেন্স: {res['data']['balance']} (VND)" if res.get("success") else err(res))
    if t == A_ORD:
        rows = q("SELECT * FROM orders ORDER BY created DESC LIMIT 15")
        return await m.reply_text("\n".join(f"{r['id'][:8]} | {r['user_id']} | {r['service']} | {r['price']}৳ | {r['email']}" for r in rows) or "কোনো অর্ডার নেই")
    if t == A_AGENTS:
        rows = q("SELECT * FROM users WHERE role IN ('agent','reseller') ORDER BY earnings DESC LIMIT 30")
        lines = []
        for r in rows:
            tm = q("SELECT COUNT(*) c FROM users WHERE referred_by=?", (r["id"],), one=True)["c"]
            lines.append(f"{ROLE_BN[r['role']]} | {r['id']} | {r['name']} | আয় {r['earnings']}৳ | কমিশন {comm_pct_of(r):g}% | টিম {tm}")
        return await m.reply_text("\n".join(lines) or "কেউ নেই")
    if t == A_STAFF:
        rows = q("SELECT user_id FROM staff")
        ik = InlineKeyboardMarkup([[InlineKeyboardButton(f"✏️ {r['user_id']}", callback_data=f"se:{r['user_id']}")] for r in rows]) if rows else None
        d["state"] = "a_staffadd"
        return await m.reply_text("👮 স্টাফ লিস্ট। নতুন স্টাফ যোগ করতে তার ইউজার আইডি লিখুন (সে আগে বটে /start দিয়ে থাকতে হবে)।", reply_markup=ik)
    if t == A_METH:
        ms = q("SELECT * FROM methods")
        lst = "\n".join(f"{'✅' if r['enabled'] else '⛔'} {r['name']} | {r['info']}" for r in ms) or "এখনো কোনো মেথড নেই"
        d["state"] = "a_meth"
        return await m.reply_text(f"💳 পেমেন্ট মেথড\n{lst}\n\nযোগ করতে: নাম | তথ্য (যেমন: বিকাশ | 017XXXXXXXX Personal)\nমুছতে: del নাম\nচালু/বন্ধ: toggle নাম", reply_markup=kb([[BTN_ADMIN]]))
    prompts = {
        A_BAL: ("a_bal", "ইউজার আইডি আর পরিমাণ লিখুন, যেমন: 123456 500 (কাটতে মাইনাস দিন: 123456 -200)"),
        A_REFUND: ("a_refund", "রিফান্ড করতে অর্ডার আইডি (প্রথম ৮ অক্ষর হলেও চলবে) অথবা ইমেইল লিখুন"),
        A_PROMO: ("a_promo", "এভাবে লিখুন: কোড পরিমাণ সর্বোচ্চ_ব্যবহার\nযেমন: WELCOME 50 100"),
        A_BAN: ("a_ban", "যার ব্যান/আনব্যান করবেন তার ইউজার আইডি লিখুন"),
        A_USER: ("a_user", "ইউজার আইডি লিখুন"),
        A_BC: ("a_bc", "সব ইউজারকে যে মেসেজ পাঠাবেন সেটা লিখুন"),
        A_MK: ("a_mk", f"বর্তমান মার্কআপ: ইউজার {get('markup', '20')}% | এজেন্ট {get('mk_agent', '10')}% | রিসেলার {get('mk_reseller', '5')}%\nতিনটা সংখ্যা লিখুন, যেমন: 20 10 5"),
        A_RATE: ("a_rate", f"সাপ্লায়ারের দাম VND এ। আপনার কারেন্সিতে রূপান্তরের রেট লিখুন (1 VND = কত ৳)। বর্তমান {get('rate', '0.005')}"),
        A_MIN: ("a_min", f"বর্তমান মিনিমাম ডিপোজিট {get('min_dep', '10')}৳। নতুন সংখ্যা লিখুন"),
        A_ROLE: ("a_role", "লিখুন: ইউজার_আইডি রোল কমিশন%\nযেমন: 123456 agent 30 | 123456 reseller 20 | 123456 user\nডিফল্ট কমিশন বদলাতে: default agent 30"),
        A_WD: ("a_wd", f"বর্তমান: প্রতি মাসের {get('wd_day', '10')} তারিখ, {'চালু' if get('wd_on', '1') == '1' else 'বন্ধ'}, মিনিমাম {get('wd_min', '100')}৳\nলিখুন: দিন on/off মিনিমাম (যেমন: 10 on 100)"),
        A_APIURL: ("a_apiurl", "আপনার বটের পাবলিক URL লিখুন (যেমন https://mybot.onrender.com)। এটা রিসেলারদের API ডকে বসবে"),
        A_SUP: ("a_sup", "সাপোর্টের তথ্য লিখুন, যেমন @username"),
        A_JOIN: ("a_join", "চ্যানেল ইউজারনেম লিখুন, যেমন @mychannel (বটকে চ্যানেলের অ্যাডমিন বানাতে হবে)। বন্ধ করতে off লিখুন"),
        A_REF: ("a_ref", f"সাধারণ ইউজার রেফারে ডিপোজিটের কত % বোনাস? বর্তমান {get('ref_pct', '5')}%। 0 দিলে বন্ধ"),
        A_WEL: ("a_wel", "নতুন ওয়েলকাম মেসেজ লিখুন"),
        A_LOW: ("a_low", f"সাপ্লায়ার ব্যালেন্স (VND) কত নিচে নামলে জানাবে? বর্তমান {get('low_bal', '2000')}"),
        B_TOKEN: ("a_bktok", "ব্যাকআপ বটের টোকেন পাঠান (BotFather থেকে নতুন একটা বট বানিয়ে)। ওই বটে আগে একবার Start চাপতে ভুলবেন না"),
        B_CHAT: ("a_bkchat", "ব্যাকআপ যে চ্যাটে যাবে তার আইডি লিখুন (আপনার নিজের আইডি দিলেই হবে)"),
        B_INT: ("a_bkint", "অটো ব্যাকআপের বাইরে প্রতি কত ঘণ্টা পর পর ব্যাকআপ চান? সংখ্যা লিখুন, বন্ধ রাখতে 0"),
        B_RESTORE: ("a_restore", "♻️ রিস্টোর করতে বট থেকে পাওয়া ব্যাকআপ .db ফাইলটা এখানে পাঠান"),
    }
    if t == B_NOW:
        await m.reply_text("⏳ ব্যাকআপ তৈরি হচ্ছে...")
        ok = await send_backup(ctx.application, "ম্যানুয়াল")
        return await m.reply_text("✅ ব্যাকআপ বটে পাঠানো হয়েছে" if ok else "⚠️ ব্যাকআপ বটে যায়নি, মেইন বটে পাঠানো হয়েছে", reply_markup=bk_kb())
    if t == B_INFO:
        up = int(time.time() - START_TS)
        return await m.reply_text(
            f"🤖 ব্যাকআপ বট: {'সেট আছে ✅' if get('bk_token') else 'সেট নেই ❌ (মেইন বটে আসবে)'}\n"
            f"🆔 চ্যাট আইডি: {get('bk_chat') or sorted(ADMINS)[0]}\n⏱ অতিরিক্ত ইন্টারভাল: {get('bk_int', '0')} ঘণ্টা (0 = বন্ধ)\n"
            f"🕒 শেষ ব্যাকআপ: {get('last_backup') or 'এখনো হয়নি'}\n⏳ বট চলছে: {up // 3600} ঘণ্টা {up % 3600 // 60} মিনিট\n"
            f"📅 অটো ব্যাকআপ হবে: ২৪ ঘণ্টা পূর্ণ হওয়ার ১০ মিনিট আগে", reply_markup=bk_kb())
    d["state"] = prompts[t][0]
    await m.reply_text(prompts[t][1], reply_markup=kb([[BTN_ADMIN]]))


async def admin_state(update, ctx, st, t):
    m, d, uid = update.message, ctx.user_data, update.effective_user.id
    d.clear()
    back = bk_kb() if st.startswith("a_bk") else admin_kb(uid)
    try:
        if st == "a_bal":
            tid, amt = t.split()
            tid, amt = int(tid), int(amt)
            if not urow(tid):
                return await m.reply_text("ইউজার পাওয়া যায়নি", reply_markup=back)
            if amt >= 0:
                credit(tid, amt)
            else:
                q("UPDATE users SET balance=MAX(0,balance+?) WHERE id=?", (amt, tid), commit=True)
            await m.reply_text(f"✅ হয়ে গেছে। নতুন ব্যালেন্স {urow(tid)['balance']}৳", reply_markup=back)
            await ctx.bot.send_message(tid, f"💰 আপনার ব্যালেন্স আপডেট হয়েছে: {urow(tid)['balance']}৳")
        elif st == "a_refund":
            o = q("SELECT * FROM orders WHERE id LIKE ? OR email=? ORDER BY created DESC", (t + "%", t), one=True)
            if not o:
                return await m.reply_text("অর্ডার পাওয়া যায়নি", reply_markup=back)
            if refund_order(o["id"]):
                await m.reply_text(f"✅ {o['price']}৳ রিফান্ড হয়েছে ({o['email']}) → ইউজার {o['user_id']}", reply_markup=back)
                try:
                    await ctx.bot.send_message(o["user_id"], f"↩️ আপনার অর্ডারের {o['price']}৳ রিফান্ড করা হয়েছে ({o['email']})")
                except Exception:
                    pass
            else:
                await m.reply_text("এই অর্ডার আগেই রিফান্ড হয়েছে।", reply_markup=back)
        elif st == "a_ban":
            tid = int(t)
            r = urow(tid)
            if not r:
                return await m.reply_text("ইউজার পাওয়া যায়নি", reply_markup=back)
            q("UPDATE users SET banned=? WHERE id=?", (0 if r["banned"] else 1, tid), commit=True)
            await m.reply_text("🚫 ব্যান করা হয়েছে" if not r["banned"] else "✅ আনব্যান করা হয়েছে", reply_markup=back)
        elif st == "a_bc":
            ok = 0
            for r in q("SELECT id FROM users WHERE banned=0"):
                try:
                    await ctx.bot.send_message(r["id"], t)
                    ok += 1
                    await asyncio.sleep(0.05)
                except Exception:
                    pass
            await m.reply_text(f"📢 {ok} জনকে পাঠানো হয়েছে", reply_markup=back)
        elif st == "a_mk":
            a, b, c = [float(x) for x in t.split()]
            setv("markup", a), setv("mk_agent", b), setv("mk_reseller", c)
            await m.reply_text(f"✅ সেভ: ইউজার {a:g}% | এজেন্ট {b:g}% | রিসেলার {c:g}%", reply_markup=back)
        elif st in ("a_rate", "a_ref", "a_min", "a_low"):
            key = {"a_rate": "rate", "a_ref": "ref_pct", "a_min": "min_dep", "a_low": "low_bal"}[st]
            setv(key, float(t) if st in ("a_rate", "a_ref") else int(t))
            _SC["t"] = 0
            await m.reply_text("✅ সেভ হয়েছে", reply_markup=back)
        elif st in ("a_sup", "a_wel", "a_apiurl"):
            setv({"a_sup": "sup", "a_wel": "welcome", "a_apiurl": "api_url"}[st], t.rstrip("/") if st == "a_apiurl" else t)
            await m.reply_text("✅ সেভ হয়েছে", reply_markup=back)
        elif st == "a_user":
            r = urow(int(t))
            if not r:
                return await m.reply_text("ইউজার পাওয়া যায়নি", reply_markup=back)
            n = q("SELECT COUNT(*) c FROM orders WHERE user_id=?", (r["id"],), one=True)["c"]
            await m.reply_text(f"👤 {r['name']} (@{r['username'] or '-'})\n🆔 {r['id']}\n🎖 {ROLE_BN[r['role']]} | স্ট্যাটাস {r['status']}\n💰 {r['balance']}৳ | আয় {r['earnings']}৳\n📦 অর্ডার: {n}\n🚫 ব্যান: {bool(r['banned'])}", reply_markup=back)
        elif st == "a_promo":
            code, amt, mx = t.split()
            q("INSERT OR REPLACE INTO promos(code,amount,max_uses,used) VALUES(?,?,?,0)", (code.upper(), int(amt), int(mx)), commit=True)
            await m.reply_text(f"✅ প্রোমো {code.upper()} তৈরি: {amt}৳, সর্বোচ্চ {mx} জন", reply_markup=back)
        elif st == "a_join":
            setv("force_ch", "" if t.lower() == "off" else t)
            await m.reply_text("✅ ফোর্স জয়েন " + ("বন্ধ" if t.lower() == "off" else f"চালু: {t}"), reply_markup=back)
        elif st == "a_meth":
            low = t.lower()
            if low.startswith("del "):
                q("DELETE FROM methods WHERE name=?", (t[4:].strip(),), commit=True)
            elif low.startswith("toggle "):
                q("UPDATE methods SET enabled=1-enabled WHERE name=?", (t[7:].strip(),), commit=True)
            else:
                name, info = [x.strip() for x in t.split("|", 1)]
                q("INSERT OR REPLACE INTO methods(name,info,enabled) VALUES(?,?,1)", (name, info), commit=True)
            await m.reply_text("✅ হয়ে গেছে", reply_markup=back)
        elif st == "a_role":
            p = t.split()
            if p[0] == "default":
                setv("comm_" + p[1], float(p[2]))
                return await m.reply_text(f"✅ ডিফল্ট কমিশন {p[1]}: {p[2]}%", reply_markup=back)
            tid, role = int(p[0]), p[1]
            if role not in ROLE_BN or not urow(tid):
                raise ValueError
            q("UPDATE users SET role=? WHERE id=?", (role, tid), commit=True)
            if len(p) > 2:
                q("UPDATE users SET comm_pct=? WHERE id=?", (float(p[2]), tid), commit=True)
            if role == "reseller" and not urow(tid)["api_key"]:
                q("UPDATE users SET api_key=? WHERE id=?", ("kc_" + secrets.token_hex(20), tid), commit=True)
            await m.reply_text(f"✅ {tid} এখন {ROLE_BN[role]}", reply_markup=back)
            try:
                await ctx.bot.send_message(tid, f"🎖 আপনার রোল আপডেট হয়েছে: {ROLE_BN[role]}", reply_markup=home_kb(tid))
            except Exception:
                pass
        elif st == "a_wd":
            day, onoff, mn = t.split()
            if not 1 <= int(day) <= 28 or onoff not in ("on", "off"):
                raise ValueError
            setv("wd_day", int(day)), setv("wd_on", "1" if onoff == "on" else "0"), setv("wd_min", int(mn))
            await m.reply_text(f"✅ উইথড্র: প্রতি মাসের {day} তারিখ, {onoff}, মিনিমাম {mn}৳", reply_markup=back)
        elif st == "a_staffadd":
            tid = int(t)
            if not urow(tid):
                return await m.reply_text("ইউজার পাওয়া যায়নি (আগে বটে /start দিতে হবে)", reply_markup=back)
            q("INSERT OR IGNORE INTO staff(user_id,perms) VALUES(?,'')", (tid,), commit=True)
            await m.reply_text(f"👮 {tid} কে কোন কোন সেকশন দেবেন বেছে নিন:", reply_markup=staff_editor(tid))
        elif st == "a_bktok":
            async with httpx.AsyncClient(timeout=20) as c:
                r = (await c.get(f"https://api.telegram.org/bot{t}/getMe")).json()
            if not r.get("ok"):
                return await m.reply_text("❌ টোকেন ঠিক না", reply_markup=back)
            setv("bk_token", t)
            await m.reply_text(f"✅ ব্যাকআপ বট সেট: @{r['result']['username']}\nওই বটে একবার /start দিন, নাহলে ফাইল পাঠাতে পারবে না।", reply_markup=back)
        elif st == "a_bkchat":
            setv("bk_chat", str(int(t)))
            await m.reply_text("✅ সেভ হয়েছে", reply_markup=back)
        elif st == "a_bkint":
            setv("bk_int", float(t))
            await m.reply_text("✅ সেভ হয়েছে", reply_markup=back)
    except Exception:
        logging.exception("admin_state")
        await m.reply_text("❌ ফরম্যাট ঠিক নেই, আবার চেষ্টা করুন", reply_markup=back)


# ================= MAIN HANDLER =================
async def joined_ok(ctx, uid):
    ch = get("force_ch")
    if not ch:
        return True
    try:
        mem = await ctx.bot.get_chat_member(ch, uid)
        return mem.status in ("member", "administrator", "creator", "owner")
    except Exception:
        return True


async def on_msg(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    m, u = update.message, update.effective_user
    if not m:
        return
    t, d = (m.text or m.caption or "").strip(), ctx.user_data
    ref = None
    if t.startswith("/start") and ctx.args and ctx.args[0].startswith("ref_"):
        try:
            ref = int(ctx.args[0][4:])
        except ValueError:
            pass
    if ensure_user(u, ref if ref and ref != u.id and urow(ref) else None):
        await notify(ctx.bot, "users", f"🆕 নতুন ইউজার ঢুকেছে\n🆔 {u.id}\n👤 {u.full_name}\n@{u.username or '-'}" + (f"\n🔗 রেফার: {ref}" if ref else ""))
    r = urow(u.id)
    if r["banned"]:
        return await m.reply_text("🚫 আপনাকে ব্যান করা হয়েছে।")
    staff = is_staff(u.id)
    if get("maint") == "1" and not staff:
        return await m.reply_text("🔧 বট এখন মেইনটেন্যান্সে আছে, একটু পরে আসুন।")
    if not staff and not await joined_ok(ctx, u.id):
        ch = get("force_ch")
        ik = InlineKeyboardMarkup([[InlineKeyboardButton("📣 চ্যানেলে জয়েন করুন", url=f"https://t.me/{ch.lstrip('@')}")],
                                   [InlineKeyboardButton("✅ জয়েন করেছি", callback_data="fj:x")]])
        return await m.reply_text("বট ব্যবহার করতে আগে আমাদের চ্যানেলে জয়েন করুন 👇", reply_markup=ik)
    if not staff and get("private", "1") == "1" and r["status"] != "approved":
        return await gate(update, ctx, t)

    if t.startswith("/start") or t == BTN_BACK:
        d.clear()
        txt = get("welcome") or "👋 স্বাগতম! নিচের বাটন থেকে বেছে নিন।"
        return await home(update, txt if t.startswith("/start") else "🏠 মেইন মেনু")
    role = r["role"]
    if t == BTN_RENT:
        return await show_services(update, ctx)
    if t == BTN_BAL:
        return await m.reply_text(f"💰 আপনার ব্যালেন্স: {urow(u.id)['balance']}৳")
    if t == BTN_DEP:
        ms = q("SELECT * FROM methods WHERE enabled=1")
        if not ms:
            return await m.reply_text("এখনো কোনো পেমেন্ট মেথড চালু নেই, সাপোর্টে যোগাযোগ করুন।")
        d.update(state="dep_m", meths={x["name"]: x for x in ms})
        return await m.reply_text("পেমেন্ট মেথড বেছে নিন:", reply_markup=kb([[x["name"]] for x in ms] + [[BTN_BACK]]))
    if t == BTN_ORD:
        rows = q("SELECT * FROM orders WHERE user_id=? ORDER BY created DESC LIMIT 10", (u.id,))
        txt = "\n\n".join(f"{x['service']} | {x['price']}৳\n{x['email']}" + (f"\n🔑 শেষ কোড: {x['last_code']}" if x['last_code'] else "") for x in rows)
        return await m.reply_text(txt or "কোনো অর্ডার নেই")
    if t == BTN_PROF:
        n = q("SELECT COUNT(*) c, COALESCE(SUM(price),0) s FROM orders WHERE user_id=? AND refunded=0", (u.id,), one=True)
        refs = q("SELECT COUNT(*) c FROM users WHERE referred_by=?", (u.id,), one=True)["c"]
        return await m.reply_text(
            f"👤 {r['name']}\n🆔 {u.id}\n🎖 {ROLE_BN[role]}\n💰 ব্যালেন্স: {r['balance']}৳\n📦 অর্ডার: {n['c']} | খরচ {n['s']}৳\n"
            f"👥 রেফার করেছেন: {refs} জন\n🔗 আপনার রেফার লিংক:\nhttps://t.me/{ctx.bot.username}?start=ref_{u.id}")
    if t == BTN_PROMO:
        d["state"] = "promo"
        return await m.reply_text("প্রোমো কোড লিখুন:", reply_markup=kb([[BTN_BACK]]))
    if t == BTN_SUP:
        return await m.reply_text("📞 সাপোর্ট: " + (get("sup") or "এখনো সেট করা হয়নি"))
    if t in (BTN_AGENT, BTN_RESELL) and role == "user":
        return await start_app(update, ctx, "agent" if t == BTN_AGENT else "reseller")
    if role in ("agent", "reseller"):
        if t == BTN_DASH:
            return await show_dash(update, ctx)
        if t == D_WD:
            return await request_withdraw(update, ctx)
        if t == D_TEAM:
            rows = q("SELECT id,name FROM users WHERE referred_by=? ORDER BY joined DESC LIMIT 15", (u.id,))
            cnt = q("SELECT COUNT(*) c FROM users WHERE referred_by=?", (u.id,), one=True)["c"]
            return await m.reply_text(f"👥 আপনার টিম: {cnt} জন\n" + "\n".join(f"{x['name']} ({x['id']})" for x in rows))
        if t == D_LINK:
            return await m.reply_text(f"🔗 আপনার টিম লিংক (এই লিংকে যারা ঢুকবে তাদের অর্ডারে কমিশন পাবেন):\nhttps://t.me/{ctx.bot.username}?start=ref_{u.id}")
        if t == D_PAY:
            d["state"] = "d_pay"
            return await m.reply_text("এভাবে লিখুন: মেথড | নাম্বার/তথ্য (যেমন: বিকাশ | 017XXXXXXXX)", reply_markup=kb([[BTN_BACK]]))
        if role == "reseller" and t in (D_KEY, D_DOC, D_NEWKEY):
            if t == D_NEWKEY or not r["api_key"]:
                q("UPDATE users SET api_key=? WHERE id=?", ("kc_" + secrets.token_hex(20), u.id), commit=True)
                r = urow(u.id)
            if t == D_DOC:
                return await m.reply_document(document=api_doc_text().encode(), filename="API_DOCS.md", caption="📘 আপনার বটে/AI এজেন্টে এই ফাইলটা দিন, সাথে নিচের API কী।")
            return await m.reply_text(f"🔑 আপনার API কী (গোপন রাখুন):\n{r['api_key']}\n\n🌐 Base URL: {(get('api_url') or 'অ্যাডমিন এখনো সেট করেননি')}/v1\n📘 পুরো ডকুমেন্ট পেতে API ডক বাটন চাপুন।")
    if staff and (t == BTN_ADMIN or t in ADMIN_PERM):
        return await admin_btn(update, ctx, t)

    st = d.get("state")
    if staff and st == "a_restore":
        if m.document:
            d.clear()
            return await do_restore(update, ctx)
        return await m.reply_text("ব্যাকআপ .db ফাইলটা পাঠান।")
    if staff and st and st.startswith("a_"):
        return await admin_state(update, ctx, st, t)
    if staff and st in ("ap_list", "ap_item", "ap_price") and has_perm(u.id, "prod"):
        return await prod_state(update, ctx, st, t)
    if st == "app":
        return await app_step(update, ctx, t)
    if st == "d_pay":
        try:
            mth, info = [x.strip() for x in t.split("|", 1)]
            q("UPDATE users SET pay_method=?, pay_info=? WHERE id=?", (mth, info, u.id), commit=True)
            d.clear()
            return await show_dash(update, ctx)
        except Exception:
            return await m.reply_text("ফরম্যাট: মেথড | তথ্য")
    if st == "svc":
        it = d["svcs"].get(t)
        if not it:
            return await show_services(update, ctx, only=t)
        if not it["instock"]:
            return await m.reply_text("❌ এই প্রোডাক্ট এখন স্টক আউট।")
        d.update(item=it, state="qty")
        return await m.reply_text(f"{it['name']} ({it['domain']})\nপ্রতিটি {tier_price(role, it)}৳। কয়টা নেবেন?", reply_markup=kb([["1", "2", "3"], ["5", "10"], [BTN_BACK]]))
    if st == "qty" and t.isdigit() and 1 <= int(t) <= 10:
        return await do_rent(update, ctx, int(t))
    if st == "promo":
        code = t.upper()
        p = q("SELECT * FROM promos WHERE code=?", (code,), one=True)
        d.clear()
        if not p or p["used"] >= p["max_uses"]:
            return await home(update, "❌ কোডটা ভুল বা শেষ হয়ে গেছে।")
        if q("SELECT 1 FROM promo_uses WHERE code=? AND user_id=?", (code, u.id), one=True):
            return await home(update, "❌ আপনি আগেই এই কোড ব্যবহার করেছেন।")
        q("INSERT INTO promo_uses(code,user_id) VALUES(?,?)", (code, u.id), commit=True)
        q("UPDATE promos SET used=used+1 WHERE code=?", (code,), commit=True)
        credit(u.id, p["amount"])
        return await home(update, f"🎉 {p['amount']}৳ যোগ হয়েছে! ব্যালেন্স {urow(u.id)['balance']}৳")
    if st == "dep_m":
        mt = d["meths"].get(t)
        if not mt:
            return await m.reply_text("তালিকা থেকে বেছে নিন।")
        d.update(state="dep_amt", dep_method=mt["name"], dep_info=mt["info"])
        return await m.reply_text(f"💳 {mt['name']}\n{mt['info']}\n\nকত টাকা পাঠাবেন? শুধু সংখ্যা লিখুন (মিনিমাম {get('min_dep', '10')}৳)।", reply_markup=kb([[BTN_BACK]]))
    if st == "dep_amt":
        if not t.isdigit() or int(t) < int(get("min_dep", "10")):
            return await m.reply_text(f"সঠিক সংখ্যা লিখুন, মিনিমাম {get('min_dep', '10')}৳।")
        d.update(state="dep_proof", dep_amt=int(t))
        return await m.reply_text(f"উপরের নাম্বারে {t}৳ পাঠিয়ে ট্রানজেকশন আইডি লিখুন অথবা স্ক্রিনশট পাঠান।")
    if st == "dep_proof":
        amt, mth, info = d["dep_amt"], d["dep_method"], d["dep_info"]
        d.clear()
        did = qi("INSERT INTO deposits(user_id,amount,proof,created,method) VALUES(?,?,?,?,?)", (u.id, amt, t or "স্ক্রিনশট", int(time.time()), mth))
        ik = InlineKeyboardMarkup([[InlineKeyboardButton("✅ অ্যাপ্রুভ", callback_data=f"da:{did}"),
                                    InlineKeyboardButton("❌ রিজেক্ট", callback_data=f"dr:{did}")]])
        cap = f"💳 নতুন ডিপোজিট #{did}\n👤 {u.full_name} ({u.id}) {ROLE_BN[role]}\n💰 {amt}৳\n🏦 মেথড: {mth} ({info})\n📝 {t or 'স্ক্রিনশট'}"
        await notify(ctx.bot, "pay", cap, markup=ik, photo=(m.photo[-1].file_id if m.photo else None))
        return await home(update, "✅ অনুরোধ পাঠানো হয়েছে, অ্যাডমিন চেক করে ব্যালেন্স যোগ করবেন।")
    await home(update, "নিচের বাটন ব্যবহার করুন 👇")


# ================= INLINE CALLBACKS =================
async def mark(cq, text):
    try:
        if cq.message.caption is not None:
            await cq.message.edit_caption(cq.message.caption + "\n\n" + text)
        else:
            await cq.message.edit_text(cq.message.text + "\n\n" + text)
    except Exception:
        pass


async def on_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cq = update.callback_query
    act, _, ref = cq.data.partition(":")
    uid = cq.from_user.id
    bot = ctx.bot
    if act == "fj":
        if await joined_ok(ctx, uid):
            await cq.answer("✅ ধন্যবাদ!")
            await cq.message.delete()
            return await bot.send_message(uid, "🏠 মেইন মেনু", reply_markup=home_kb(uid))
        return await cq.answer("আগে চ্যানেলে জয়েন করুন", show_alert=True)

    # ---- ডিপোজিট ----
    if act in ("da", "dr"):
        if not has_perm(uid, "pay"):
            return await cq.answer("⛔ অনুমতি নেই", show_alert=True)
        dep = q("SELECT * FROM deposits WHERE id=?", (int(ref),), one=True)
        if not dep or dep["status"] != "pending":
            return await cq.answer("আগেই প্রসেস হয়েছে", show_alert=True)
        if act == "da":
            if q("UPDATE deposits SET status='approved' WHERE id=? AND status='pending'", (dep["id"],), commit=True) != 1:
                return await cq.answer("আগেই প্রসেস হয়েছে", show_alert=True)
            credit(dep["user_id"], dep["amount"])
            await bot.send_message(dep["user_id"], f"✅ {dep['amount']}৳ ডিপোজিট অ্যাপ্রুভ হয়েছে।")
            r = urow(dep["user_id"])
            pct = float(get("ref_pct", "5"))
            if r and r["referred_by"] and pct > 0:
                up = urow(r["referred_by"])
                bonus = int(dep["amount"] * pct / 100)
                if up and up["role"] == "user" and bonus > 0:
                    credit(up["id"], bonus)
                    try:
                        await bot.send_message(up["id"], f"🎉 রেফার বোনাস {bonus}৳ যোগ হয়েছে!")
                    except Exception:
                        pass
            res = "✅ অ্যাপ্রুভ হয়েছে (" + str(uid) + ")"
        else:
            q("UPDATE deposits SET status='rejected' WHERE id=?", (dep["id"],), commit=True)
            await bot.send_message(dep["user_id"], "❌ আপনার ডিপোজিট রিজেক্ট হয়েছে।")
            res = "❌ রিজেক্ট হয়েছে (" + str(uid) + ")"
        await cq.answer(res)
        return await mark(cq, res)

    # ---- অ্যাপ্লিকেশন ----
    if act in ("ap", "ar"):
        a = q("SELECT * FROM applications WHERE id=?", (int(ref),), one=True)
        if not a or a["status"] != "pending":
            return await cq.answer("আগেই প্রসেস হয়েছে", show_alert=True)
        if not has_perm(uid, "users" if a["kind"] == "access" else "agents"):
            return await cq.answer("⛔ অনুমতি নেই", show_alert=True)
        tid, kind = a["user_id"], a["kind"]
        if act == "ar":
            q("UPDATE applications SET status='rejected' WHERE id=?", (a["id"],), commit=True)
            if kind == "access":
                q("UPDATE users SET status='new' WHERE id=?", (tid,), commit=True)
            await bot.send_message(tid, "❌ দুঃখিত, আপনার আবেদন অ্যাপ্রুভ হয়নি।")
            await cq.answer("রিজেক্ট")
            return await mark(cq, f"❌ রিজেক্ট ({uid})")
        q("UPDATE applications SET status='approved' WHERE id=?", (a["id"],), commit=True)
        if kind == "access":
            k = secrets.token_hex(4).upper()
            q("INSERT INTO keys(key,user_id,created) VALUES(?,?,?)", (k, tid, int(time.time())), commit=True)
            await bot.send_message(tid, "✅ আপনার আবেদন অ্যাপ্রুভ হয়েছে! অ্যাডমিনের কাছ থেকে কী সংগ্রহ করে 🔑 কী দিন বাটনে পেস্ট করুন।", reply_markup=gate_kb())
            await cq.answer("অ্যাপ্রুভ")
            await mark(cq, f"✅ অ্যাপ্রুভ ({uid})")
            return await bot.send_message(uid, f"🔑 কী: {k}\n(আবেদনকারী {tid} কে এই কী টা দিন। একবারই কাজ করবে)")
        q("UPDATE users SET role=?, phone=?, email=?, address=?, pay_method=?, pay_info=? WHERE id=?",
          (kind, a["phone"], a["email"], a["address"], a["pay_method"], a["pay_info"], tid), commit=True)
        if kind == "reseller" and not urow(tid)["api_key"]:
            q("UPDATE users SET api_key=? WHERE id=?", ("kc_" + secrets.token_hex(20), tid), commit=True)
        await bot.send_message(tid, f"🎉 অভিনন্দন! আপনি এখন {ROLE_BN[kind]}। ড্যাশবোর্ড বাটন থেকে সব দেখুন।", reply_markup=home_kb(tid))
        await cq.answer("অ্যাপ্রুভ")
        return await mark(cq, f"✅ {ROLE_BN[kind]} অ্যাপ্রুভ ({uid})")

    # ---- উইথড্র ----
    if act in ("wa", "wr"):
        if not has_perm(uid, "agents"):
            return await cq.answer("⛔ অনুমতি নেই", show_alert=True)
        w = q("SELECT * FROM withdrawals WHERE id=?", (int(ref),), one=True)
        if not w or w["status"] != "pending":
            return await cq.answer("আগেই প্রসেস হয়েছে", show_alert=True)
        if act == "wa":
            q("UPDATE withdrawals SET status='paid' WHERE id=?", (w["id"],), commit=True)
            await bot.send_message(w["user_id"], f"✅ আপনার {w['amount']}৳ উইথড্র পেমেন্ট করা হয়েছে।")
            res = f"✅ পেইড ({uid})"
        else:
            q("UPDATE withdrawals SET status='rejected' WHERE id=?", (w["id"],), commit=True)
            q("UPDATE users SET earnings=earnings+? WHERE id=?", (w["amount"], w["user_id"]), commit=True)
            await bot.send_message(w["user_id"], f"❌ আপনার উইথড্র রিজেক্ট হয়েছে, {w['amount']}৳ আয়ে ফেরত গেছে।")
            res = f"❌ রিজেক্ট ({uid})"
        await cq.answer(res)
        return await mark(cq, res)

    # ---- স্টাফ ----
    if act in ("se", "sp", "sx"):
        if uid not in ADMINS:
            return await cq.answer("⛔ শুধু মাস্টার অ্যাডমিন", show_alert=True)
        parts = ref.split(":")
        tid = int(parts[0])
        if act == "sx":
            q("DELETE FROM staff WHERE user_id=?", (tid,), commit=True)
            await cq.answer("সরানো হয়েছে")
            return await cq.message.edit_text(f"🗑 {tid} আর স্টাফ নন।")
        if act == "sp":
            r = q("SELECT perms FROM staff WHERE user_id=?", (tid,), one=True)
            perms = {p for p in (r["perms"] if r else "").split(",") if p}
            perms ^= {parts[1]}
            q("UPDATE staff SET perms=? WHERE user_id=?", (",".join(sorted(perms)), tid), commit=True)
        await cq.answer()
        try:
            await cq.message.edit_text(f"👮 {tid} এর রোল/পারমিশন (ট্যাপ করে অন/অফ করুন):", reply_markup=staff_editor(tid))
        except Exception:
            pass
        return

    # ---- অর্ডার বাতিল / নতুন কোড ----
    if act in ("cx", "nc"):
        o = q("SELECT * FROM orders WHERE id=?", (ref,), one=True)
        if not o or (o["user_id"] != uid and not is_staff(uid)):
            return await cq.answer("অর্ডার পাওয়া যায়নি", show_alert=True)
        if act == "cx":
            res = await api("POST", f"/orders/{ref}/cancel")
            if res.get("success"):
                if o["codes_sent"] == 0 and refund_order(ref):
                    return await cq.answer(f"বাতিল হয়েছে, {o['price']}৳ ফেরত", show_alert=True)
                return await cq.answer("বাতিল হয়েছে", show_alert=True)
            return await cq.answer("এখন বাতিল করা যাচ্ছে না (কোড এসে গেছে হতে পারে)", show_alert=True)
        res = await api("POST", f"/orders/{ref}/next-code", json={})
        if res.get("success"):
            q("UPDATE orders SET closed=0, created=? WHERE id=?", (int(time.time()), ref), commit=True)
            return await cq.answer("নতুন কোডের জন্য অপেক্ষা করুন ⏳", show_alert=True)
        return await cq.answer("এই মুহূর্তে নতুন কোড নেওয়া যাচ্ছে না", show_alert=True)


# ================= RESELLER REST API (Flask) =================
from flask import Flask, request, jsonify

web = Flask(__name__)
STOCK_ERRS = {"NO_MAILS_AVAILABLE", "OUT_OF_STOCK", "WAREHOUSE_UNAVAILABLE", "ALL_WAREHOUSES_EXHAUSTED"}


def jerr(code, message, status=400, retryable=False, retry=None):
    return jsonify({"success": False, "error": {"code": code, "message": message, "retryable": retryable, "retryAfterSec": retry}}), status


def jok(data, **extra):
    return jsonify({"success": True, "data": data, **extra})


def api_auth():
    h = request.headers.get("Authorization", "")
    key = h[7:].strip() if h.lower().startswith("bearer ") else request.args.get("api_key", "")
    if not key:
        return None
    return q("SELECT * FROM users WHERE api_key=? AND banned=0 AND role='reseller'", (key,), one=True)


@web.errorhandler(Exception)
def on_error(e):
    logging.exception("api error")
    return jerr("INTERNAL_ERROR", "Something went wrong, try again.", 500, True, 3)


@web.get("/")
def root():
    return "ok"


@web.get("/v1/balance")
def api_balance():
    u = api_auth()
    if not u:
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    return jok({"balance": u["balance"]})


@web.get("/v1/services")
def api_services():
    if not api_auth():
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    items, e = fetch_catalog_sync()
    if e:
        return jerr("SERVICE_UNAVAILABLE", "Try again shortly", 503, True, 5)
    out = {}
    for it in items.values():
        s = out.setdefault(it["code"], {"code": it["code"], "name": it["name"], "price": None, "stock": 0, "icloud": None, "offers": []})
        price, stock = tier_price("reseller", it), (it["stock"] if it["instock"] else 0)
        s["offers"].append({"domain": it["domain"], "price": price, "stock": stock})
        if it["domain"] == "gmail.com":
            s["price"], s["stock"] = price, stock
        if it["domain"] == "icloud.com":
            s["icloud"] = {"price": price, "stock": stock}
    for s in out.values():
        if s["price"] is None and s["offers"]:
            s["price"], s["stock"] = s["offers"][0]["price"], s["offers"][0]["stock"]
    return jok(list(out.values()))


@web.post("/v1/orders")
def api_create():
    u = api_auth()
    if not u:
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    idem = request.headers.get("Idempotency-Key", "").strip()
    if not idem:
        return jerr("VALIDATION_ERROR", "Idempotency-Key header is required", 400)
    old = q("SELECT resp FROM idem WHERE k=? AND user_id=?", (idem, u["id"]), one=True)
    if old:
        return web.response_class(old["resp"], mimetype="application/json")
    body = request.get_json(silent=True) or {}
    service, domain = str(body.get("service", "")), str(body.get("domain", "gmail.com"))
    try:
        qty = int(body.get("quantity", 1))
    except (TypeError, ValueError):
        qty = 0
    if not service or not 1 <= qty <= 50:
        return jerr("VALIDATION_ERROR", "service is required and quantity must be 1-50", 400)
    items, e = fetch_catalog_sync()
    if e:
        return jerr("SERVICE_UNAVAILABLE", "Try again shortly", 503, True, 5)
    it = items.get((service, domain))
    if not it:
        return jerr("SERVICE_NOT_FOUND", "Unknown service or domain", 404)
    if not it["instock"]:
        return jerr("OUT_OF_STOCK", "Out of stock, retry shortly", 409, True, 5)
    unit = tier_price("reseller", it)
    total = unit * qty
    if not charge(u["id"], total):
        return jerr("INSUFFICIENT_BALANCE", "Not enough balance", 402)
    res = api_sync("POST", "/orders", json={"service": service, "quantity": qty, "domain": domain, "warehouse": it["warehouse"]},
                   headers={"Idempotency-Key": str(uuid.uuid4())})
    if not res.get("success") or not res.get("data"):
        credit(u["id"], total)
        code = ((res.get("error") or {}).get("code")) or ""
        if code in STOCK_ERRS:
            return jerr("OUT_OF_STOCK", "Out of stock, retry shortly", 409, True, 5)
        return jerr("SERVICE_UNAVAILABLE", "Try again shortly", 503, True, 5)
    orders = res["data"]
    credit(u["id"], unit * (qty - len(orders)))
    data = []
    for od in orders:
        q("INSERT OR IGNORE INTO orders(id,user_id,email,service,price,created,base,source) VALUES(?,?,?,?,?,?,?,'api')",
          (od["orderId"], u["id"], od["email"], it["name"], unit, int(time.time()), it["base"]), commit=True)
        data.append({"orderId": od["orderId"], "email": od["email"], "domain": domain, "service": service, "price": unit, "status": "waiting_code"})
    extra = {}
    if len(orders) < qty:
        extra["partial"] = {"requested": qty, "delivered": len(orders), "missing": qty - len(orders),
                            "reason": {"code": "OUT_OF_STOCK", "message": "Out of stock midway", "retryable": True, "retryAfterSec": 5}}
    resp = jsonify({"success": True, "data": data, **extra})
    q("INSERT OR REPLACE INTO idem(k,user_id,resp,created) VALUES(?,?,?,?)", (idem, u["id"], resp.get_data(as_text=True), int(time.time())), commit=True)
    return resp


def _own_order(u, oid):
    return q("SELECT * FROM orders WHERE id=? AND user_id=? AND source='api'", (oid, u["id"]), one=True)


@web.get("/v1/orders/<oid>")
def api_order(oid):
    u = api_auth()
    if not u:
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    o = _own_order(u, oid)
    if not o:
        return jerr("ORDER_NOT_FOUND", "Order not found", 404)
    res = api_sync("GET", f"/orders/{oid}")
    if not res.get("success"):
        return jerr("SERVICE_UNAVAILABLE", "Try again shortly", 503, True, 3)
    d = res["data"]
    status = "cancelled" if o["refunded"] else d.get("status")
    return jok({"orderId": oid, "service": o["service"], "email": o["email"], "domain": d.get("domain"), "price": o["price"],
                "status": status, "otp": d.get("otp") or [], "codeDeadlineAt": d.get("codeDeadlineAt"), "createdAt": o["created"]})


@web.post("/v1/orders/<oid>/cancel")
def api_cancel(oid):
    u = api_auth()
    if not u:
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    o = _own_order(u, oid)
    if not o:
        return jerr("ORDER_NOT_FOUND", "Order not found", 404)
    res = api_sync("POST", f"/orders/{oid}/cancel")
    if not res.get("success"):
        return jerr("CANNOT_CANCEL", "Order cannot be cancelled (code may already have arrived)", 409)
    refunded = o["price"] if refund_order(oid) else 0
    return jok({"orderId": oid, "status": "cancelled", "refunded": refunded})


@web.post("/v1/orders/<oid>/next-code")
def api_next(oid):
    u = api_auth()
    if not u:
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    o = _own_order(u, oid)
    if not o:
        return jerr("ORDER_NOT_FOUND", "Order not found", 404)
    res = api_sync("POST", f"/orders/{oid}/next-code", json={})
    if not res.get("success"):
        return jerr("NEXT_CODE_UNAVAILABLE", "Cannot request another code for this order now", 409)
    q("UPDATE orders SET closed=0, created=? WHERE id=?", (int(time.time()), oid), commit=True)
    return jok({"orderId": oid, "status": "waiting_code"})


@web.get("/v1/orders")
def api_list():
    u = api_auth()
    if not u:
        return jerr("UNAUTHORIZED", "Invalid API key", 401)
    rows = q("SELECT * FROM orders WHERE user_id=? AND source='api' ORDER BY created DESC LIMIT 100", (u["id"],))
    return jok([{"orderId": r["id"], "service": r["service"], "email": r["email"], "price": r["price"], "createdAt": r["created"],
                 "status": "cancelled" if r["refunded"] else ("completed" if r["codes_sent"] else "waiting_code")} for r in rows])


def build_api_doc(base):
    doc = """# Reseller API v1 - inbox rental (email OTP): reference for AI agents

> Rent real @gmail.com / @icloud.com inboxes and read the verification codes they receive.
> This file alone is enough to integrate it. Base URL: `__BASE__/v1`

## Quick start for agents

- Base URL: `__BASE__/v1`
- Auth: header `Authorization: Bearer <API_KEY>` (or query `?api_key=<API_KEY>`). Keys start with `kc_`. Keep it server-side.
- Every response is JSON: success `{"success": true, "data": ...}`, error `{"success": false, "error": {"code": "...", "message": "...", "retryable": false, "retryAfterSec": null}}`. Branch on `error.code`. If `error.retryable` is true, wait `error.retryAfterSec` seconds and retry.
- Money is an integer in the platform currency. Times are unix seconds.
- Prices you see in `GET /v1/services` are YOUR reseller prices. Your balance is topped up by the platform admin.

Typical flow:

1. `GET /v1/services` -> pick a service `code` and a `domain` from `offers[]` (stock > 0).
2. `POST /v1/orders` with a NEW `Idempotency-Key` (UUID) -> `data[]` = orders with `orderId` and `email`. Type that email into the target website. `quantity` is a maximum: fewer orders than requested => a top-level `partial` field says how many are missing; wait `partial.reason.retryAfterSec` seconds and request the rest with a new key.
3. Poll `GET /v1/orders/{orderId}` every 3-5 s. When `status` is `completed`, the newest code is `otp[otp.length - 1].code`.
4. If no code arrives in time the order cancels itself and your balance is refunded 100% (`status` = `cancelled`). To give up earlier: `POST /v1/orders/{id}/cancel` (only before the first code).
5. Need another code on the same inbox? Keep polling `GET /v1/orders/{id}` (new codes are appended to `otp[]`), or call `POST /v1/orders/{id}/next-code`.

Minimal Python client:

```python
import time, uuid, requests

API = "__BASE__/v1"
H = {"Authorization": "Bearer kc_xxx..."}

r = requests.post(f"{API}/orders", headers={**H, "Idempotency-Key": str(uuid.uuid4())},
                  json={"service": "fb", "quantity": 1, "domain": "gmail.com"}, timeout=60)
body = r.json()
if not body["success"]:
    raise SystemExit(f'{r.status_code} {body["error"]["code"]}: {body["error"]["message"]}')
order = body["data"][0]
print("email:", order["email"])

while True:
    o = requests.get(f"{API}/orders/{order['orderId']}", headers=H, timeout=30).json()["data"]
    if o["status"] == "completed":
        print("code:", o["otp"][-1]["code"])
        break
    if o["status"] == "cancelled":
        print("no code - refunded")
        break
    time.sleep(4)
```

## Endpoint summary

| Method | Path | Purpose | Idempotency-Key |
|---|---|---|---|
| GET | `/v1/balance` | Your balance | - |
| GET | `/v1/services` | Services with your price and stock per domain (offers[]) | - |
| POST | `/v1/orders` | Rent inboxes (charged immediately) | required |
| GET | `/v1/orders/{id}` | Order details + every code received (otp[]) - poll this | - |
| GET | `/v1/orders` | Your latest 100 orders | - |
| POST | `/v1/orders/{id}/cancel` | Cancel before the first code - 100% refund | - |
| POST | `/v1/orders/{id}/next-code` | Ask for another code on the same inbox | - |

## Endpoints

### GET /v1/balance

```bash
curl "__BASE__/v1/balance" -H "Authorization: Bearer kc_xxx..."
```

```json
{ "success": true, "data": { "balance": 2500 } }
```

### GET /v1/services

```json
{
  "success": true,
  "data": [
    {
      "code": "fb",
      "name": "Facebook",
      "price": 12,
      "stock": 88,
      "icloud": { "price": 20, "stock": 10 },
      "offers": [
        { "domain": "gmail.com", "price": 12, "stock": 88 },
        { "domain": "icloud.com", "price": 20, "stock": 10 }
      ]
    }
  ]
}
```

`price`/`stock` describe the gmail.com inbox. `icloud` is null when the service has no iCloud inbox. A product with `stock` = 0 cannot be rented right now.

### POST /v1/orders

Body: `service` (string, required), `quantity` (1-50, default 1, a maximum), `domain` (`gmail.com` default or `icloud.com`). Header `Idempotency-Key: <new UUID per order>` is REQUIRED. If the request times out, resend with the SAME key; the original response is returned and no duplicate order is created. Set your client timeout to about 15-60 seconds.

```bash
curl -X POST "__BASE__/v1/orders" \\
  -H "Authorization: Bearer kc_xxx..." \\
  -H "Content-Type: application/json" \\
  -H "Idempotency-Key: $(uuidgen)" \\
  -d '{"service":"fb","quantity":1,"domain":"gmail.com"}'
```

```json
{
  "success": true,
  "data": [
    { "orderId": "Q3vX9kL2mP0aB7cD", "email": "user123@gmail.com", "domain": "gmail.com", "service": "fb", "price": 12, "status": "waiting_code" }
  ]
}
```

Partial delivery: if stock runs out midway, you get HTTP 200 with fewer orders and a top-level `partial` = `{requested, delivered, missing, reason}`; you are charged only for delivered orders.

### GET /v1/orders/{id}

```json
{
  "success": true,
  "data": {
    "orderId": "Q3vX9kL2mP0aB7cD", "service": "Facebook", "email": "user123@gmail.com", "domain": "gmail.com",
    "price": 12, "status": "completed",
    "otp": [ { "code": "529170" } ],
    "codeDeadlineAt": 1760001800, "createdAt": 1760000400
  }
}
```

`status`: `waiting_code` | `completed` (at least one code) | `cancelled` (refunded).

### POST /v1/orders/{id}/cancel

Only before the first code. Response: `{"success": true, "data": {"orderId": "...", "status": "cancelled", "refunded": 12}}`.

### POST /v1/orders/{id}/next-code

Asks for another code on the same inbox. Response: `{"success": true, "data": {"orderId": "...", "status": "waiting_code"}}`. Then keep polling `GET /v1/orders/{id}`.

### GET /v1/orders

Latest 100 orders of your key: `orderId`, `service`, `email`, `price`, `createdAt`, `status`.

## Error codes

| HTTP | code | retryable | meaning |
|---|---|---|---|
| 401 | `UNAUTHORIZED` | no | missing or invalid API key |
| 400 | `VALIDATION_ERROR` | no | bad body, quantity outside 1-50, or Idempotency-Key missing |
| 404 | `SERVICE_NOT_FOUND` | no | unknown service/domain |
| 404 | `ORDER_NOT_FOUND` | no | order does not belong to your key |
| 402 | `INSUFFICIENT_BALANCE` | no | top up your balance |
| 409 | `OUT_OF_STOCK` | yes | wait `retryAfterSec`, retry with a NEW Idempotency-Key |
| 409 | `CANNOT_CANCEL` | no | a code already arrived |
| 409 | `NEXT_CODE_UNAVAILABLE` | no | another code cannot be requested right now |
| 503 | `SERVICE_UNAVAILABLE` | yes | temporary, retry shortly |
| 500 | `INTERNAL_ERROR` | yes | retry shortly |

## Notes for AI agents

- Never log or expose the API key. Generate a fresh UUID per new order; reuse it only for retries of the same order.
- Poll every 3-5 seconds, not faster. Many orders: poll each open order in turn.
- Treat `partial` as normal. Request the missing amount again after `retryAfterSec`.
"""
    return doc.replace("__BASE__", base)


# ================= STARTUP =================
def keepalive():
    port = int(os.environ.get("PORT", "8080"))
    threading.Thread(target=lambda: web.run(host="0.0.0.0", port=port, threaded=True), daemon=True).start()


async def post_init(app):
    asyncio.create_task(poller(app))
    asyncio.create_task(scheduler(app))


async def post_shutdown(app):
    if get("bk_token"):
        try:
            await asyncio.wait_for(send_backup(app, "বট বন্ধ হওয়ার সময়"), timeout=60)
        except Exception:
            pass


def main():
    init_db()
    keepalive()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.add_handler(CommandHandler("start", on_msg))
    app.add_handler(CallbackQueryHandler(on_cb))
    app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND, on_msg))
    app.run_polling()


if __name__ == "__main__":
    main()
