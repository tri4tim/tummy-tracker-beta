import streamlit as st
import sqlite3
import os
from datetime import date, datetime, timedelta
import calendar

# ── Config ──────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), "tummy.db")

st.set_page_config(
    page_title="Tummy Tracker",
    page_icon="🩺",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── Pain colors ─────────────────────────────────────────────────────
PAIN_COLORS = {
    1: "#4caf50", 2: "#4caf50",     # green
    3: "#8bc34a", 4: "#8bc34a",     # lime
    5: "#ffc107", 6: "#ffc107",     # amber
    7: "#ff5722", 8: "#ff5722",     # orange-red
    9: "#b71c1c", 10: "#b71c1c",    # deep red
}

PAIN_TIERS = [
    (range(1, 3), "#4caf50", "No / minimal"),
    (range(3, 5), "#8bc34a", "Mild"),
    (range(5, 7), "#ffc107", "Moderate"),
    (range(7, 9), "#ff5722", "Strong"),
    (range(9, 11), "#b71c1c", "Severe"),
]


def pain_color(val: int) -> str:
    return PAIN_COLORS.get(val, "#999")


def day_pain_score(pain_values: list[int]) -> tuple[int, bool]:
    """Returns (score, used_max). If any value >= 6, returns the max; else average."""
    if not pain_values:
        return 0, False
    mx = max(pain_values)
    if mx >= 6:
        return mx, True
    avg = round(sum(pain_values) / len(pain_values))
    return avg, False


# ── Database ────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS meals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('breakfast','lunch','dinner')),
            pain INTEGER NOT NULL CHECK(pain BETWEEN 1 AND 10),
            stress INTEGER NOT NULL CHECK(stress BETWEEN 1 AND 10),
            sleep_quality INTEGER CHECK(sleep_quality BETWEEN 1 AND 10),
            food_description TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            UNIQUE(date, type)
        );
        CREATE TABLE IF NOT EXISTS check_ins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            pain INTEGER NOT NULL CHECK(pain BETWEEN 1 AND 10),
            stress INTEGER NOT NULL CHECK(stress BETWEEN 1 AND 10),
            note TEXT,
            checked_in_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.close()


init_db()


# ── Data helpers ────────────────────────────────────────────────────
def get_meal(d: date, meal_type: str) -> dict | None:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM meals WHERE date = ? AND type = ?",
        (d.isoformat(), meal_type),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def save_meal(d: date, meal_type: str, pain: int, stress: int,
              food: str, sleep_quality: int | None = None):
    conn = get_db()
    conn.execute("""
        INSERT INTO meals (date, type, pain, stress, sleep_quality, food_description, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(date, type) DO UPDATE SET
            pain=excluded.pain, stress=excluded.stress,
            sleep_quality=excluded.sleep_quality,
            food_description=excluded.food_description,
            updated_at=datetime('now')
    """, (d.isoformat(), meal_type, pain, stress, sleep_quality, food))
    conn.commit()
    conn.close()


def get_check_ins(d: date) -> list[dict]:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM check_ins WHERE date = ? ORDER BY checked_in_at",
        (d.isoformat(),),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_check_in(d: date, pain: int, stress: int, note: str):
    conn = get_db()
    conn.execute(
        "INSERT INTO check_ins (date, pain, stress, note, checked_in_at) VALUES (?, ?, ?, ?, ?)",
        (d.isoformat(), pain, stress, note, datetime.now().strftime("%H:%M")),
    )
    conn.commit()
    conn.close()


def get_month_data(year: int, month: int) -> dict:
    """Returns {date_str: {'meals': [...], 'extras': [...]}} for a month."""
    conn = get_db()
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])

    meals = conn.execute(
        "SELECT * FROM meals WHERE date BETWEEN ? AND ? ORDER BY date",
        (first.isoformat(), last.isoformat()),
    ).fetchall()

    extras = conn.execute(
        "SELECT * FROM check_ins WHERE date BETWEEN ? AND ? ORDER BY date, checked_in_at",
        (first.isoformat(), last.isoformat()),
    ).fetchall()
    conn.close()

    data = {}
    for m in meals:
        m = dict(m)
        data.setdefault(m["date"], {"meals": [], "extras": []})
        data[m["date"]]["meals"].append(m)
    for e in extras:
        e = dict(e)
        data.setdefault(e["date"], {"meals": [], "extras": []})
        data[e["date"]]["extras"].append(e)
    return data


# ── Styling ─────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&display=swap');

/* Global brutalist overrides */
.stApp { background: #f5f5f0; font-family: 'Space Mono', monospace; }
.stMainBlockContainer { max-width: 480px; padding: 1rem 1rem 2rem; }
header[data-testid="stHeader"] { background: #f5f5f0; }

/* Hide Streamlit chrome */
#MainMenu, footer, .stDeployButton { display: none; }

/* Cards */
.meal-card {
    border: 4px solid #111; padding: 16px; margin-bottom: 12px;
    cursor: pointer; transition: transform 0.1s; background: #f5f5f0;
}
.meal-card:hover { transform: translate(-2px, -2px); box-shadow: 4px 4px 0 #111; }
.summary-card {
    border: 4px solid #111; padding: 16px; margin-bottom: 12px; background: #f5f5f0;
}
.summary-row {
    display: flex; justify-content: space-between; align-items: center;
    padding: 4px 0; font-size: 0.85rem;
}
.summary-row .label { opacity: 0.6; }
.summary-row .value { font-weight: 700; font-size: 1.1rem; }
.pain-bar { height: 6px; margin-top: 4px; }
.food-block {
    font-size: 0.8rem; margin-top: 8px; padding: 10px;
    background: #111; color: #f5f5f0; line-height: 1.4;
    font-family: 'Space Mono', monospace;
}
.card-title {
    font-size: 0.8rem; text-transform: uppercase; letter-spacing: 1px;
    margin-bottom: 10px; padding-bottom: 8px; border-bottom: 2px solid #111;
    font-weight: 700;
}
.no-data { opacity: 0.3; font-size: 0.8rem; text-transform: uppercase; }

/* Calendar grid */
.cal-grid {
    display: grid; grid-template-columns: repeat(7, 1fr); gap: 3px;
    font-family: 'Space Mono', monospace; margin-bottom: 16px;
}
.cal-header {
    font-size: 0.6rem; text-transform: uppercase; text-align: center;
    padding: 4px 0; font-weight: 700; opacity: 0.4;
}
.cal-day {
    border: 2px solid #111; aspect-ratio: 1; display: flex;
    flex-direction: column; overflow: hidden; cursor: pointer;
    position: relative;
}
.cal-day.today { border-width: 4px; }
.cal-day.empty { border-color: transparent; }
.cal-day-num {
    font-size: 0.55rem; font-weight: 700; padding: 2px 3px; line-height: 1;
}
.cal-day-block { flex: 1; margin: 1px 2px 2px; }
.cal-no-data {
    flex: 1; background: repeating-linear-gradient(45deg,
    transparent, transparent 2px, rgba(0,0,0,0.06) 2px, rgba(0,0,0,0.06) 4px);
}

/* Score banner */
.day-score-card {
    padding: 16px; margin-bottom: 12px; text-align: center;
    border: 4px solid; font-family: 'Space Mono', monospace;
}
.day-score-card .score { font-size: 2.5rem; font-weight: 700; padding: 4px 0; }
.day-score-card .note {
    font-size: 0.7rem; opacity: 0.7; text-transform: uppercase;
}

/* Legend */
.legend-row {
    display: flex; align-items: center; gap: 8px;
    margin-bottom: 4px; font-size: 0.75rem;
    font-family: 'Space Mono', monospace;
}
.legend-swatch {
    width: 20px; height: 20px; border: 2px solid #111; flex-shrink: 0;
}

/* Buttons */
div.stButton > button {
    font-family: 'Space Mono', monospace !important;
    text-transform: uppercase; letter-spacing: 1px;
    border: 4px solid #111 !important; border-radius: 0 !important;
    font-weight: 700;
}
div.stButton > button[kind="primary"] {
    background: #111 !important; color: #f5f5f0 !important;
}
div.stButton > button[kind="secondary"] {
    background: #f5f5f0 !important; color: #111 !important;
}

/* Slider */
div[data-testid="stSlider"] label { font-family: 'Space Mono', monospace; font-weight: 700; text-transform: uppercase; font-size: 0.8rem; letter-spacing: 1px; }
div[data-testid="stSlider"] [data-testid="stThumbValue"] { font-family: 'Space Mono', monospace; font-weight: 700; }

/* Text area */
div[data-testid="stTextArea"] textarea {
    font-family: 'Space Mono', monospace !important;
    border: 4px solid #111 !important; border-radius: 0 !important;
    background: #f5f5f0 !important;
}
div[data-testid="stTextArea"] label { font-family: 'Space Mono', monospace; font-weight: 700; text-transform: uppercase; font-size: 0.8rem; letter-spacing: 1px; }

/* Page title */
h1, h2, h3 { font-family: 'Space Mono', monospace !important; }
</style>
""", unsafe_allow_html=True)


# ── Navigation ──────────────────────────────────────────────────────
if "page" not in st.session_state:
    st.session_state.page = "today"
if "view_date" not in st.session_state:
    st.session_state.view_date = None
if "month_offset" not in st.session_state:
    st.session_state.month_offset = 0


def go(page, **kwargs):
    st.session_state.page = page
    for k, v in kwargs.items():
        st.session_state[k] = v


# ── Render helpers ──────────────────────────────────────────────────
def render_summary_card(label: str, icon: str, data: dict):
    pc = pain_color(data["pain"])
    sleep_html = ""
    if data.get("sleep_quality"):
        sleep_html = f'<div class="summary-row"><span class="label">Sleep</span><span class="value">{data["sleep_quality"]}/10</span></div>'
    food_html = ""
    if data.get("food_description"):
        food_html = f'<div class="food-block">{data["food_description"]}</div>'
    if data.get("note"):
        food_html = f'<div class="food-block">{data["note"]}</div>'

    st.markdown(f"""
    <div class="summary-card">
        <div class="card-title">{icon} {label}</div>
        <div class="summary-row"><span class="label">Pain</span><span class="value" style="color:{pc}">{data['pain']}/10</span></div>
        <div class="pain-bar" style="background:{pc}"></div>
        <div class="summary-row"><span class="label">Stress</span><span class="value">{data['stress']}/10</span></div>
        {sleep_html}
        {food_html}
    </div>
    """, unsafe_allow_html=True)


# ── PAGE: Today ─────────────────────────────────────────────────────
def page_today():
    today = date.today()
    st.markdown(f"# TUMMY TRACKER")
    st.markdown(f"**{today.strftime('%A, %d %B %Y')}**")
    st.markdown("---")

    meals_config = [
        ("breakfast", "Breakfast", "☕", "Morning check-in + sleep"),
        ("lunch", "Lunch", "☀️", "Midday check-in"),
        ("dinner", "Dinner", "🌙", "Evening check-in"),
    ]

    for meal_type, label, icon, subtitle in meals_config:
        existing = get_meal(today, meal_type)
        if existing:
            render_summary_card(label, icon, existing)
            if st.button(f"Edit {label.lower()}", key=f"edit_{meal_type}", type="secondary"):
                go("meal_form", meal_type=meal_type)
                st.rerun()
        else:
            if st.button(f"{icon}  {label}\n{subtitle}", key=f"go_{meal_type}",
                         type="secondary", use_container_width=True):
                go("meal_form", meal_type=meal_type)
                st.rerun()

    # Extra check-ins
    extras = get_check_ins(today)
    for x in extras:
        time_label = x.get("checked_in_at", "")
        render_summary_card(f"Extra ({time_label})", "➕", x)

    st.markdown("")
    if st.button("➕  Extra check-in\nLog pain outside of meals",
                 key="go_extra", type="secondary", use_container_width=True):
        go("extra_form")
        st.rerun()


# ── PAGE: Meal form ─────────────────────────────────────────────────
def page_meal_form():
    meal_type = st.session_state.get("meal_type", "breakfast")
    icons = {"breakfast": "☕", "lunch": "☀️", "dinner": "🌙"}
    today = date.today()
    existing = get_meal(today, meal_type)

    col1, col2 = st.columns([1, 8])
    with col1:
        if st.button("←", key="back_meal"):
            go("today")
            st.rerun()
    with col2:
        st.markdown(f"## {icons.get(meal_type, '')} {meal_type.upper()}")

    defaults = existing or {}

    pain = st.slider("Tummy pain", 1, 10, defaults.get("pain", 5),
                     help="1 = no pain, 10 = very painful")
    st.markdown(f'<div style="text-align:center;font-size:2rem;font-weight:700;color:{pain_color(pain)};margin-top:-10px">{pain}</div>',
                unsafe_allow_html=True)

    stress = st.slider("Stress level", 1, 10, defaults.get("stress", 5),
                       help="1 = relaxed, 10 = very stressed")

    sleep_quality = None
    if meal_type == "breakfast":
        sleep_quality = st.slider("How did you sleep?", 1, 10,
                                  defaults.get("sleep_quality", 5) or 5,
                                  help="1 = terrible, 10 = amazing")

    food = st.text_area("What did you eat?",
                        value=defaults.get("food_description", "") or "",
                        placeholder="e.g. toast with butter, glass of milk...")

    if st.button(f"SAVE {meal_type.upper()}", type="primary", use_container_width=True):
        save_meal(today, meal_type, pain, stress, food, sleep_quality)
        go("today")
        st.rerun()


# ── PAGE: Extra check-in form ──────────────────────────────────────
def page_extra_form():
    col1, col2 = st.columns([1, 8])
    with col1:
        if st.button("←", key="back_extra"):
            go("today")
            st.rerun()
    with col2:
        st.markdown("## ➕ EXTRA CHECK-IN")

    pain = st.slider("Tummy pain", 1, 10, 5, key="extra_pain",
                     help="1 = no pain, 10 = very painful")
    st.markdown(f'<div style="text-align:center;font-size:2rem;font-weight:700;color:{pain_color(pain)};margin-top:-10px">{pain}</div>',
                unsafe_allow_html=True)

    stress = st.slider("Stress level", 1, 10, 5, key="extra_stress",
                       help="1 = relaxed, 10 = very stressed")

    note = st.text_area("What's going on?", key="extra_note",
                        placeholder="e.g. snack, feeling unwell, after sports...")

    if st.button("SAVE CHECK-IN", type="primary", use_container_width=True):
        save_check_in(date.today(), pain, stress, note)
        go("today")
        st.rerun()


# ── PAGE: Monthly overview ──────────────────────────────────────────
def page_monthly():
    st.markdown("## MONTHLY OVERVIEW")

    # Legend
    legend_html = '<div style="border:4px solid #111;padding:12px;margin-bottom:16px"><div style="font-size:0.75rem;text-transform:uppercase;letter-spacing:1px;font-weight:700;margin-bottom:8px;font-family:\'Space Mono\',monospace">Pain scale</div>'
    for rng, color, label in PAIN_TIERS:
        legend_html += f'<div class="legend-row"><div class="legend-swatch" style="background:{color}"></div>{rng.start}-{rng.stop-1} — {label}</div>'
    legend_html += "</div>"
    st.markdown(legend_html, unsafe_allow_html=True)

    # Month navigation
    offset = st.session_state.month_offset
    ref = date.today().replace(day=1)
    # Apply offset
    year = ref.year + (ref.month - 1 + offset) // 12
    month = (ref.month - 1 + offset) % 12 + 1
    month_name = date(year, month, 1).strftime("%B %Y").upper()

    col1, col2, col3 = st.columns([1, 4, 1])
    with col1:
        if st.button("←", key="prev_month"):
            st.session_state.month_offset -= 1
            st.rerun()
    with col2:
        st.markdown(f"<h3 style='text-align:center;margin:0'>{month_name}</h3>",
                    unsafe_allow_html=True)
    with col3:
        if st.button("→", key="next_month"):
            st.session_state.month_offset += 1
            st.rerun()

    # Build calendar
    month_data = get_month_data(year, month)
    num_days = calendar.monthrange(year, month)[1]
    first_weekday = (date(year, month, 1).weekday())  # 0=Mon
    today_str = date.today().isoformat()

    cal_html = '<div class="cal-grid">'
    for d_name in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]:
        cal_html += f'<div class="cal-header">{d_name}</div>'

    for _ in range(first_weekday):
        cal_html += '<div class="cal-day empty"></div>'

    for d in range(1, num_days + 1):
        ds = date(year, month, d).isoformat()
        is_today = ds == today_str
        day_class = "cal-day today" if is_today else "cal-day"
        day_data = month_data.get(ds)

        cal_html += f'<div class="{day_class}" data-date="{ds}">'
        cal_html += f'<div class="cal-day-num">{d}</div>'

        if day_data:
            pains = [m["pain"] for m in day_data["meals"]] + [e["pain"] for e in day_data["extras"]]
            if pains:
                score, _ = day_pain_score(pains)
                cal_html += f'<div class="cal-day-block" style="background:{pain_color(score)}"></div>'
            else:
                cal_html += '<div class="cal-no-data"></div>'
        else:
            cal_html += '<div class="cal-no-data"></div>'

        cal_html += '</div>'

    cal_html += '</div>'
    st.markdown(cal_html, unsafe_allow_html=True)

    # Day selector
    st.markdown("")
    selected = st.date_input("Tap a date to see details",
                             value=None, min_value=date(year, month, 1),
                             max_value=date(year, month, num_days),
                             key="cal_date_pick")

    if selected:
        if selected == date.today():
            go("today")
            st.rerun()
        else:
            go("day_detail", view_date=selected.isoformat())
            st.rerun()


# ── PAGE: Day detail ────────────────────────────────────────────────
def page_day_detail():
    ds = st.session_state.get("view_date")
    if not ds:
        go("today")
        st.rerun()
        return

    d = date.fromisoformat(ds)
    col1, col2 = st.columns([1, 8])
    with col1:
        if st.button("←", key="back_day"):
            go("monthly")
            st.rerun()
    with col2:
        st.markdown(f"## {d.strftime('%a %d %b')}")

    meals_data = {}
    for mt in ("breakfast", "lunch", "dinner"):
        m = get_meal(d, mt)
        if m:
            meals_data[mt] = m

    extras = get_check_ins(d)

    all_pains = [m["pain"] for m in meals_data.values()] + [e["pain"] for e in extras]

    if not all_pains:
        st.markdown('<div class="no-data" style="padding:40px 0;text-align:center">No data logged for this day</div>',
                    unsafe_allow_html=True)
        return

    score, used_max = day_pain_score(all_pains)
    avg = round(sum(all_pains) / len(all_pains))
    note_text = f"Worst score (avg was {avg})" if used_max else "Average across entries"

    st.markdown(f"""
    <div class="day-score-card" style="background:{pain_color(score)};color:#f5f5f0;border-color:{pain_color(score)}">
        <div class="card-title" style="color:#f5f5f0;border-color:rgba(255,255,255,0.3)">Day score</div>
        <div class="score">{score}/10</div>
        <div class="note">{note_text}</div>
    </div>
    """, unsafe_allow_html=True)

    icons = {"breakfast": "☕", "lunch": "☀️", "dinner": "🌙"}
    for mt in ("breakfast", "lunch", "dinner"):
        label = mt.capitalize()
        if mt in meals_data:
            render_summary_card(label, icons[mt], meals_data[mt])
        else:
            st.markdown(f'<div class="summary-card"><div class="card-title">{icons[mt]} {label}</div><div class="no-data">Not logged</div></div>',
                        unsafe_allow_html=True)

    for x in extras:
        time_label = x.get("checked_in_at", "")
        render_summary_card(f"Extra ({time_label})", "➕", x)


# ── Bottom navigation ──────────────────────────────────────────────
def bottom_nav():
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        btn_type = "primary" if st.session_state.page in ("today", "meal_form", "extra_form") else "secondary"
        if st.button("📋 TODAY", use_container_width=True, type=btn_type, key="nav_today"):
            go("today")
            st.rerun()
    with col2:
        btn_type = "primary" if st.session_state.page in ("monthly", "day_detail") else "secondary"
        if st.button("📅 MONTH", use_container_width=True, type=btn_type, key="nav_month"):
            go("monthly")
            st.rerun()


# ── Router ──────────────────────────────────────────────────────────
page = st.session_state.page

if page == "today":
    page_today()
elif page == "meal_form":
    page_meal_form()
elif page == "extra_form":
    page_extra_form()
elif page == "monthly":
    page_monthly()
elif page == "day_detail":
    page_day_detail()

bottom_nav()
