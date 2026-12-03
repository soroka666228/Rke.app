import io, re, pytesseract
from PIL import Image, ImageOps, ImageEnhance

def scan_photo(tk, cid, fid):
    send_msg(tk, cid, "🔍 Сканирую фото и собираю конспект...")
    try:
        fp = requests.get(f"{TG}{tk}/getFile?file_id={fid}").json()["result"]["file_path"]
        dl = requests.get("https://" + chr(97) + f"pi.telegram.org/file/bot{tk}/{fp}").content
        img = ImageEnhance.Sharpness(ImageOps.autocontrast(Image.open(io.BytesIO(dl)).convert("L"))).enhance(2.0)
        txt = pytesseract.image_to_string(img, lang="rus+eng")
        ls = [re.sub(r"\s+", " ", l).strip() for l in txt.splitlines() if len(l.strip()) > 12]
        if not ls:
            ans = "Не удалось разобрать текст. Сфотографируй ближе."
        else:
            ks = ("это ", "называется", "основн", "принцип", "метод", "формул", "закон", "определен", "важно", "—", "-")
            sc = sorted([(sum(2 for k in ks if k in l.lower()) + (1 if any(x.isdigit() for x in l) else 0), i, l) for i, l in enumerate(ls)], key=lambda x: (-x[0], x[1]))
            ans = "📝 <b>Главное из конспекта:</b>\n" + "\n".join(f"• {x[2]}" for x in sc[:5]) + "\n\n📄 <b>Полный текст:</b>\n" + "\n".join(ls)[:2000]
    except Exception as e:
        ans = f"Ошибка OCR: {e}"
    send_msg(tk, cid, ans)

import os, json, time, hashlib, datetime, requests

BASE = "https://" + "xn" + "--80a3ae8b." + "xn" + "--j1al4b." + "xn" + "--p1ai/api/schedules/public"
TG = "https://" + chr(97) + "pi.telegram.org/bot"
GROUP = "ССА-120"
TOKEN_FILE = os.path.expanduser("~/bot_token.txt")
CHATS_FILE = os.path.expanduser("~/bot_chats.json")

BELLS_MON = {1: "08:00–08:55", 2: "09:00–10:35", 3: "10:50–12:25", 4: "12:45–14:20", 5: "14:30–16:05", 6: "16:15–17:50"}
BELLS_TUE_FRI = {0: "08:00–08:55", 1: "09:00–10:35", 2: "10:50–12:25", 3: "12:45–14:20", 4: "14:30–16:05", 5: "16:15–17:50"}
BELLS_SAT = {1: "08:00–09:35", 2: "09:45–11:20", 3: "11:30–13:05", 4: "13:15–14:50", 5: "15:00–16:00"}

def get_token():
    return open(TOKEN_FILE).read().strip() if os.path.exists(TOKEN_FILE) else ""

def load_chats():
    try:
        return set(json.load(open(CHATS_FILE))) if os.path.exists(CHATS_FILE) else set()
    except Exception:
        return set()

def save_chats(chats):
    json.dump(list(chats), open(CHATS_FILE, "w"))

def get_bells(w):
    return BELLS_MON if w == 0 else (BELLS_SAT if w == 5 else BELLS_TUE_FRI)

def get_smart_date():
    dt = datetime.datetime.now()
    if dt.hour >= 15:
        dt += datetime.timedelta(days=1)
    if dt.weekday() == 6:
        dt += datetime.timedelta(days=1)
    return dt

def format_schedule(dt, prefix=""):
    date_str = dt.strftime("%Y-%m-%d")
    disp = dt.strftime("%d.%m")
    day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][dt.weekday()]
    bells = get_bells(dt.weekday())
    try:
        data = requests.get(f"{BASE}?date={date_str}", headers={"Accept": "application/json"}, timeout=10).json()
        s = next((x for x in data.get("schedules", []) if x.get("group_name") == GROUP), None)
        if not s:
            return f"📅 <b>{GROUP} | {day_name}, {disp}</b>\nРасписания пока нет.", ""
        is_ch = (s.get("type") == "changes")
        st = "⚡ <b>ИЗМЕНЕНИЯ</b>" if is_ch else "✅ Основное"
        lessons = sorted(s.get("lessons", []), key=lambda x: x.get("index", 0))
        lines = [prefix] if prefix else []
        lines.append(f"📚 <b>{GROUP} | {day_name}, {disp}</b> ({data.get('week_type', '')})\nСтатус: {st}\n")
        for l in lessons:
            idx = l.get("index", "")
            t = f"[{bells[idx]}] " if idx in bells else ""
            loc = f" — каб. {l['cabinet']}" if l.get("cabinet") else ""
            if l.get("building"):
                loc += f" ({l['building']} к.)"
            lines.append(f"<b>{idx}.</b> {t}{l.get('subject_name', '')}{loc}")
        sig = hashlib.md5((date_str + str(is_ch) + str(lessons)).encode()).hexdigest() if is_ch else ""
        return "\n".join(lines), sig
    except Exception as e:
        return f"⚠️ Ошибка: {e}", ""

def send_msg(token, cid, text):
    kb = {"keyboard": [[{"text": "📅 Пары"}, {"text": "📌 Сегодня"}, {"text": "➡️ Завтра"}], [{"text": "🔔 Звонки"}]], "resize_keyboard": True}
    requests.post(f"{TG}{token}/sendMessage", json={"chat_id": cid, "text": text, "parse_mode": "HTML", "reply_markup": kb}, timeout=10)

token = get_token()
chats = load_chats()
offset = 0
last_check = 0
last_sig = ""
sent_slots = set()

bells_txt = "🔔 <b>Звонки РКЭ:</b>\n<b>Пн:</b> 1) 08:00-08:55, 2) 09:00-10:35, 3) 10:50-12:25, 4) 12:45-14:20, 5) 14:30-16:05\n<b>Вт-Пт:</b> 0) 08:00-08:55, 1) 09:00-10:35, 2) 10:50-12:25, 3) 12:45-14:20, 4) 14:30-16:05\n<b>Сб:</b> 1) 08:00-09:35, 2) 09:45-11:20, 3) 11:30-13:05, 4) 13:15-14:50, 5) 15:00-16:00"

while True:
    now = datetime.datetime.now()
    try:
        res = requests.get(f"{TG}{token}/getUpdates", params={"offset": offset, "timeout": 10}, timeout=15).json()
        for u in res.get("result", []):
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            cid = m.get("chat", {}).get("id")
            txt = (m.get("text") or "").lower()
            if not cid:
                continue
            if cid not in chats:
                chats.add(cid)
                save_chats(chats)
            _o = locals().get("m") or locals().get("msg") or {}
            if "photo" in _o:
                scan_photo(token, cid, _o["photo"][-1]["file_id"])
            elif "start" in txt or "пары" in txt:
                send_msg(token, cid, format_schedule(get_smart_date())[0])
            elif "сегодня" in txt:
                send_msg(token, cid, format_schedule(now)[0])
            elif "завтра" in txt:
                send_msg(token, cid, format_schedule(now + datetime.timedelta(days=1))[0])
            elif "звонк" in txt:
                send_msg(token, cid, bells_txt)
    except Exception:
        time.sleep(3)

    slot = now.strftime("%Y-%m-%d_%H:%M")
    if now.strftime("%H:%M") == "18:00" and now.weekday() != 5 and slot not in sent_slots:
        sent_slots.add(slot)
        ans, _ = format_schedule(now + datetime.timedelta(days=1), "🌙 <b>Расписание на завтра:</b>")
        for c in chats:
            send_msg(token, c, ans)
    elif now.strftime("%H:%M") == "06:00" and now.weekday() != 6 and slot not in sent_slots:
        sent_slots.add(slot)
        ans, _ = format_schedule(now, "☀️ <b>Доброе утро! Пары на сегодня:</b>")
        for c in chats:
            send_msg(token, c, ans)

    if time.time() - last_check >= 180:
        last_check = time.time()
        ans, sig = format_schedule(get_smart_date(), "🚨 <b>Обновились замены:</b>")
        if sig and sig != last_sig:
            if last_sig:
                for c in chats:
                    send_msg(token, c, ans)
            last_sig = sig
