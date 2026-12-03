import os
import datetime, threading, time, requests
import flet as ft

BASE = "https://" + "xn" + "--80a3ae8b." + "xn" + "--j1al4b." + "xn" + "--p1ai/api/schedules/public"
BELLS_MON = {1: ("08:00", "08:55"), 2: ("09:00", "10:35"), 3: ("10:50", "12:25"), 4: ("12:45", "14:20"), 5: ("14:30", "16:05"), 6: ("16:15", "17:50")}
BELLS_TUE = {0: ("08:00", "08:55"), 1: ("09:00", "10:35"), 2: ("10:50", "12:25"), 3: ("12:45", "14:20"), 4: ("14:30", "16:05"), 5: ("16:15", "17:50")}
BELLS_SAT = {1: ("08:00", "09:35"), 2: ("09:45", "11:20"), 3: ("11:30", "13:05"), 4: ("13:15", "14:50"), 5: ("15:00", "16:00")}

def to_sec(s):
    h, m = map(int, s.split(":"))
    return h * 3600 + m * 60

def fmt_t(sec):
    m, s = divmod(max(0, sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"

def main(page: ft.Page):
    page.title = "Расписание РКЭ"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#0F172A"
    page.padding = 16
    page.scroll = ft.ScrollMode.AUTO

    saved_group = (open(os.path.expanduser("~/rke_grp.txt")).read().strip() if os.path.exists(os.path.expanduser("~/rke_grp.txt")) else None) or "ССА-120"
    state = {"mode": "smart", "group": saved_group, "data": None, "weather": ""}

    group_input = ft.TextField(value=saved_group, label="Группа", width=130, height=45, text_size=14, border_color="#38BDF8")
    header_txt = ft.Text("Загрузка...", size=18, weight=ft.FontWeight.BOLD, color="#F8FAFC")
    status_badge = ft.Container(padding=ft.padding.symmetric(6, 10), border_radius=8, bgcolor="#1E293B", content=ft.Text("Проверка...", size=13, weight=ft.FontWeight.BOLD))
    timer_txt = ft.Text("", size=15, weight=ft.FontWeight.BOLD, color="#FACC15")
    progress_bar = ft.ProgressBar(value=0, color="#38BDF8", bgcolor="#1E293B", height=8, border_radius=4)
    progress_lbl = ft.Text("", size=12, color="#94A3B8")
    weather_txt = ft.Text("", size=13, color="#CBD5E1")
    lessons_col = ft.Column(spacing=8)

    def get_dt():
        now = datetime.datetime.now()
        if state["mode"] == "today":
            return now
        elif state["mode"] == "tomorrow":
            return now + datetime.timedelta(days=1)
        dt = now + datetime.timedelta(days=1) if now.hour >= 15 else now
        if dt.weekday() == 6:
            dt += datetime.timedelta(days=1)
        return dt

    def fetch_data(e=None):
        dt = get_dt()
        d_str = dt.strftime("%Y-%m-%d")
        try:
            r = requests.get(f"{BASE}?date={d_str}", headers={"Accept": "application/json"}, timeout=10).json()
            state["data"] = r
        except Exception:
            state["data"] = None
        try:
            u = "https://api." + chr(111) + "://pen-meteo.com"
            w = requests.get(u, params={"latitude": 54.629, "longitude": 39.742, "hourly": "temperature_2m,apparent_temperature", "timezone": "Europe/Moscow", "forecast_days": 2}, timeout=8).json()
            h = w["hourly"]
            i = [k for k, x in enumerate(h["time"]) if x.endswith("T08:00")][-1 if dt.date() > datetime.datetime.now().date() else 0]
            state["weather"] = f"🌡 Утром (08:00): {round(h['temperature_2m'][i]):+d}°C (ощ. {round(h['apparent_temperature'][i]):+d}°C)"
        except Exception:
            state["weather"] = ""
        render_ui()

    def save_group(e):
        g = group_input.value.strip().upper()
        if g:
            state["group"] = g
            open(os.path.expanduser("~/rke_grp.txt"), "w").write(g)
            fetch_data()

    def set_mode(m):
        state["mode"] = m
        fetch_data()

    def render_ui():
        now = datetime.datetime.now()
        dt = get_dt()
        is_today = (dt.date() == now.date())
        now_sec = now.hour * 3600 + now.minute * 60 + now.second
        day_name = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][dt.weekday()]
        bells = BELLS_MON if dt.weekday() == 0 else (BELLS_SAT if dt.weekday() == 5 else BELLS_TUE)

        data = state["data"]
        if not data:
            header_txt.value = f"{state['group']} | {day_name}, {dt.strftime('%d.%m')}"
            status_badge.content.value = "Нет связи с сервером"
            lessons_col.controls.clear()
            page.update()
            return

        w_type = data.get("week_type", "")
        header_txt.value = f"{state['group']} | {day_name}, {dt.strftime('%d.%m')} ({w_type})"
        my_s = next((s for s in data.get("schedules", []) if s.get("group_name") == state["group"]), None)

        lessons_col.controls.clear()
        if not my_s:
            status_badge.content.value = "Расписания на эту дату нет"
            status_badge.bgcolor = "#1E293B"
            timer_txt.value = ""
            progress_bar.value = 0
            progress_lbl.value = ""
            weather_txt.value = state["weather"]
            page.update()
            return

        is_ch = (my_s.get("type") == "changes")
        status_badge.content.value = "⚡ ИЗМЕНЕНИЯ" if is_ch else "✓ Основное расписание"
        status_badge.content.color = "#FFEDD5" if is_ch else "#DCFCE7"
        status_badge.bgcolor = "#C2410C" if is_ch else "#15803D"

        lessons = sorted(my_s.get("lessons", []), key=lambda x: x.get("index", 0))
        valid_b = [bells[l["index"]] for l in lessons if l.get("index") in bells]
        if valid_b:
            f_st, l_en = to_sec(valid_b[0][0]), to_sec(valid_b[-1][1])
            if not is_today or now_sec < f_st:
                progress_bar.value = 0
                progress_lbl.value = f"День: 0% (старт в {valid_b[0][0]})"
            elif now_sec >= l_en:
                progress_bar.value = 1
                progress_lbl.value = "День: 100% — Пары закончились!"
            else:
                pct = (now_sec - f_st) / (l_en - f_st)
                progress_bar.value = pct
                progress_lbl.value = f"Прогресс дня: {int(pct * 100)}%"

        banner = ""
        for i, l in enumerate(lessons):
            idx = l.get("index", "")
            subj = l.get("subject_name", "")
            cab = l.get("cabinet")
            bld = l.get("building")
            loc = f"Каб. {cab}" + (f" ({bld} к.)" if bld else "") if cab else ""
            card_bg = "#1E293B"
            border_c = "#334155"
            time_label = ""
            extra = ""

            if idx in bells:
                st_s, en_s = bells[idx]
                st_sec, en_sec = to_sec(st_s), to_sec(en_s)
                time_label = f"{st_s} – {en_s}"
                if is_today:
                    if st_sec <= now_sec < en_sec:
                        card_bg = "#0C4A6E"
                        border_c = "#38BDF8"
                        extra = f" • Ост. {fmt_t(en_sec - now_sec)}"
                    elif now_sec >= en_sec:
                        card_bg = "#0F172A"
                    elif now_sec < st_sec and not banner:
                        prev_e = to_sec(bells[lessons[i-1]["index"]][1]) if i > 0 and lessons[i-1]["index"] in bells else 0
                        if prev_e <= now_sec:
                            lbl = f"До {idx} пары" if i == 0 else f"Перемена до {idx} пары"
                            banner = f"⏳ {lbl}: {fmt_t(st_sec - now_sec)}"
                elif i == 0:
                    t_ts = datetime.datetime.combine(dt.date(), datetime.time(*map(int, st_s.split(":"))))
                    banner = f"⏳ До {idx} пары: {fmt_t(int((t_ts - now).total_seconds()))}"

            lessons_col.controls.append(
                ft.Container(
                    bgcolor=card_bg,
                    border=ft.border.all(1, border_c),
                    border_radius=12,
                    padding=12,
                    content=ft.Column(spacing=4, controls=[
                        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                            ft.Text(f"{idx} пара • {time_label}{extra}", size=12, color="#38BDF8", weight=ft.FontWeight.BOLD),
                            ft.Text(loc, size=12, color="#94A3B8")
                        ]),
                        ft.Text(subj, size=15, weight=ft.FontWeight.W_600, color="#F8FAFC")
                    ])
                )
            )

        timer_txt.value = banner
        weather_txt.value = state["weather"]
        page.update()

    def ticker():
        last_f = 0
        while True:
            if time.time() - last_f >= 300:
                last_f = time.time()
                fetch_data()
            else:
                render_ui()
            time.sleep(1)

    page.add(
        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            group_input,
            ft.ElevatedButton("Сохранить", on_click=save_group, bgcolor="#0284C7", color="white"),
            ft.IconButton(ft.Icons.REFRESH, on_click=fetch_data, icon_color="#38BDF8")
        ]),
        ft.Row(spacing=8, controls=[
            ft.OutlinedButton("Авто", on_click=lambda _: set_mode("smart")),
            ft.OutlinedButton("Сегодня", on_click=lambda _: set_mode("today")),
            ft.OutlinedButton("Завтра", on_click=lambda _: set_mode("tomorrow"))
        ]),
        header_txt,
        status_badge,
        timer_txt,
        lessons_col,
        progress_lbl,
        progress_bar,
        weather_txt
    )
    threading.Thread(target=ticker, daemon=True).start()

ft.run(main)
