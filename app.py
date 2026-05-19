import streamlit as st
import sqlite3
import json
import hashlib
import os
import io
from datetime import datetime
import pandas as pd

# ── страница ─────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="КЦ База знаний",
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── стили ─────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* скрываем стандартный header */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding-top: 1.5rem; padding-bottom: 2rem; }

/* карточки проектов */
.proj-card {
    background: #fff;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    padding: 14px 16px;
    margin-bottom: 10px;
    position: relative;
}
.proj-card:hover { border-color: #3b82f6; box-shadow: 0 2px 8px rgba(59,130,246,.12); transition:.2s; }
.badge {
    display: inline-block;
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 20px;
    font-weight: 500;
}
.badge-green  { background:#dcfce7; color:#15803d; }
.badge-amber  { background:#fef9c3; color:#854d0e; }
.badge-blue   { background:#dbeafe; color:#1d4ed8; }
.badge-gray   { background:#f3f4f6; color:#6b7280; }
.badge-red    { background:#fee2e2; color:#b91c1c; }
.badge-tash   { background:#dbeafe; color:#1e40af; }
.badge-bux    { background:#fef3c7; color:#92400e; }

.script-preview {
    background: #f8fafc;
    border-left: 3px solid #3b82f6;
    border-radius: 0 6px 6px 0;
    padding: 8px 12px;
    font-size: 13px;
    color: #475569;
    margin-top: 8px;
    line-height: 1.55;
}
.tg-msg {
    background: #f0f9ff;
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 13px;
    color: #0c4a6e;
    line-height: 1.5;
    margin-bottom: 6px;
}
.contact-avatar {
    width: 38px; height: 38px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 600;
}
.stat-card {
    background: #f8fafc;
    border-radius: 10px;
    padding: 14px 16px;
    text-align: center;
}
.stat-num { font-size: 28px; font-weight: 600; color: #1e293b; }
.stat-lbl { font-size: 12px; color: #64748b; margin-top: 2px; }
.answer-btn {
    width: 100%; text-align: left; padding: 9px 13px;
    border: 1px solid #e2e8f0; border-radius: 8px;
    background: white; cursor: pointer;
    font-size: 13px; color: #334155; margin-bottom: 6px;
    transition: .15s;
}
.answer-btn:hover { border-color: #3b82f6; background: #eff6ff; }
.answer-correct { border-color:#16a34a !important; background:#f0fdf4 !important; color:#15803d !important; }
.answer-wrong   { border-color:#dc2626 !important; background:#fef2f2 !important; color:#b91c1c !important; }
</style>
""", unsafe_allow_html=True)

# ── база данных ───────────────────────────────────────────────────────────────
DB = "callcenter.db"

def get_db():
    conn = sqlite3.connect(DB, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT,
        branch TEXT,
        display_name TEXT
    );
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY,
        name TEXT,
        status TEXT DEFAULT 'active',
        responsible TEXT,
        script_ru TEXT,
        script_uz TEXT,
        created_at TEXT,
        updated_at TEXT,
        tg_channel TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS contact_columns (
        id INTEGER PRIMARY KEY,
        project_id INTEGER,
        col_name TEXT,
        col_order INTEGER
    );
    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY,
        project_id INTEGER,
        data TEXT
    );
    CREATE TABLE IF NOT EXISTS quiz_questions (
        id INTEGER PRIMARY KEY,
        project_id INTEGER,
        question TEXT,
        options TEXT,
        correct_index INTEGER
    );
    CREATE TABLE IF NOT EXISTS quiz_results (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        project_id INTEGER,
        score INTEGER,
        total INTEGER,
        passed INTEGER,
        taken_at TEXT
    );
    CREATE TABLE IF NOT EXISTS tg_messages (
        id INTEGER PRIMARY KEY,
        project_id INTEGER,
        message TEXT,
        sent_at TEXT
    );
    """)
    # Дефолтные пользователи
    def add_user(username, password, role, branch, display_name):
        h = hashlib.sha256(password.encode()).hexdigest()
        try:
            c.execute("INSERT INTO users (username,password,role,branch,display_name) VALUES (?,?,?,?,?)",
                      (username, h, role, branch, display_name))
        except sqlite3.IntegrityError:
            pass

    add_user("admin",    "Admin123!",  "admin",    "all",      "Администратор")
    add_user("tashkent", "Tash2024!",  "operator", "tashkent", "Оператор Ташкент")
    add_user("bukhara",  "Bux2024!",   "operator", "bukhara",  "Оператор Бухара")
    conn.commit()
    conn.close()

init_db()

# ── helpers ───────────────────────────────────────────────────────────────────
def check_login(username, password):
    conn = get_db()
    h = hashlib.sha256(password.encode()).hexdigest()
    row = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, h)).fetchone()
    conn.close()
    return dict(row) if row else None

def is_admin():
    return st.session_state.get("user", {}).get("role") == "admin"

def now():
    return datetime.now().strftime("%d.%m.%Y %H:%M")

def short_date(dt_str):
    try:
        return dt_str[:10] if dt_str else "—"
    except:
        return "—"

AVATAR_COLORS = [
    ("#dbeafe","#1d4ed8"),("#dcfce7","#15803d"),
    ("#fef3c7","#92400e"),("#f3e8ff","#7e22ce"),
    ("#ffe4e6","#be123c"),("#d1fae5","#065f46"),
]
def avatar_style(idx):
    bg, fg = AVATAR_COLORS[idx % len(AVATAR_COLORS)]
    return f"background:{bg};color:{fg};"

def initials(name):
    parts = name.strip().split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return name[:2].upper() if name else "??"

# ── парсинг файлов ─────────────────────────────────────────────────────────────
def parse_docx(file_bytes):
    try:
        import docx
        doc = docx.Document(io.BytesIO(file_bytes))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        return f"[Ошибка чтения .docx: {e}]"

def parse_pdf(file_bytes):
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
        return "\n".join(text_parts)
    except Exception as e:
        return f"[Ошибка чтения .pdf: {e}]"

def translate_to_uz(text):
    """Простой перевод через MyMemory (бесплатный API, без ключа)."""
    try:
        import urllib.request, urllib.parse
        # Переводим по частям (лимит 500 символов за раз)
        chunks = [text[i:i+450] for i in range(0, len(text), 450)]
        result = []
        for chunk in chunks[:6]:  # максимум 6 кусков
            q = urllib.parse.quote(chunk)
            url = f"https://api.mymemory.translated.net/get?q={q}&langpair=ru|uz"
            with urllib.request.urlopen(url, timeout=5) as r:
                data = json.loads(r.read())
            result.append(data["responseData"]["translatedText"])
        return "\n".join(result)
    except Exception as e:
        return f"[Перевод недоступен: {e}]"

# ══════════════════════════════════════════════════════════════════════════════
#  ЭКРАН ЛОГИНА
# ══════════════════════════════════════════════════════════════════════════════
if "user" not in st.session_state:
    st.markdown("<br>", unsafe_allow_html=True)
    col_l, col_m, col_r = st.columns([1, 1.2, 1])
    with col_m:
        st.markdown("""
        <div style='text-align:center; margin-bottom:28px;'>
            <div style='font-size:38px;'>🎧</div>
            <h2 style='font-weight:600; margin:6px 0 4px;'>КЦ База знаний</h2>
            <p style='color:#64748b; font-size:14px;'>Войдите, чтобы продолжить</p>
        </div>
        """, unsafe_allow_html=True)

        username = st.text_input("Логин", placeholder="Ваш логин")
        password = st.text_input("Пароль", type="password", placeholder="Ваш пароль")
        if st.button("Войти", use_container_width=True, type="primary"):
            user = check_login(username, password)
            if user:
                st.session_state.user = user
                st.session_state.page = "dashboard"
                st.rerun()
            else:
                st.error("Неверный логин или пароль")

        st.markdown("""
        <div style='margin-top:20px; background:#f8fafc; border-radius:10px; padding:12px 14px; font-size:12px; color:#64748b;'>
            <b>Тестовые аккаунты:</b><br>
            admin / Admin123! &nbsp;·&nbsp; tashkent / Tash2024! &nbsp;·&nbsp; bukhara / Bux2024!
        </div>
        """, unsafe_allow_html=True)
    st.stop()

# ══════════════════════════════════════════════════════════════════════════════
#  САЙДБАР
# ══════════════════════════════════════════════════════════════════════════════
user = st.session_state.user
if "page" not in st.session_state:
    st.session_state.page = "dashboard"

with st.sidebar:
    st.markdown("""
    <div style='display:flex;align-items:center;gap:10px;padding:4px 0 16px;border-bottom:1px solid #e5e7eb;margin-bottom:12px;'>
        <div style='background:#2563eb;color:white;border-radius:8px;width:32px;height:32px;display:flex;align-items:center;justify-content:center;font-size:16px;'>🎧</div>
        <div>
            <div style='font-weight:600;font-size:14px;'>КЦ База знаний</div>
            <div style='font-size:11px;color:#94a3b8;'>call center portal</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    def nav(label, icon, page_key, admin_only=False):
        if admin_only and not is_admin():
            return
        active = st.session_state.page == page_key
        style = "background:#eff6ff;color:#1d4ed8;font-weight:500;border-radius:8px;" if active else "color:#374151;"
        if st.button(f"{icon}  {label}", key=f"nav_{page_key}",
                     use_container_width=True,
                     help=label):
            st.session_state.page = page_key
            st.rerun()

    st.markdown("**Главное**")
    nav("Дашборд",      "📊", "dashboard")
    nav("Проекты",      "📁", "projects")
    nav("Контакты",     "👥", "contacts")
    nav("Тесты",        "📝", "quiz")
    nav("Результаты",   "📈", "results", admin_only=True)

    st.markdown("---")
    st.markdown("**Интеграции**")
    nav("Telegram",     "✈️",  "telegram", admin_only=True)

    if is_admin():
        st.markdown("---")
        st.markdown("**Администратор**")
        nav("Загрузить файл", "⬆️", "upload")
        nav("Управление тестами", "🛠️", "quiz_edit")

    st.markdown("---")
    # Профиль
    branch_label = {"tashkent": "Ташкент", "bukhara": "Бухара", "all": "Все филиалы"}.get(user["branch"], user["branch"])
    role_label   = {"admin": "Администратор", "operator": "Оператор"}.get(user["role"], user["role"])
    av_bg, av_fg = AVATAR_COLORS[0] if user["role"] == "admin" else (AVATAR_COLORS[1] if user["branch"] == "tashkent" else AVATAR_COLORS[2])
    st.markdown(f"""
    <div style='display:flex;align-items:center;gap:10px;padding:8px 4px;'>
        <div style='width:34px;height:34px;border-radius:50%;background:{av_bg};color:{av_fg};display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;'>
            {initials(user["display_name"])}
        </div>
        <div>
            <div style='font-size:13px;font-weight:500;'>{user["display_name"]}</div>
            <div style='font-size:11px;color:#94a3b8;'>{role_label} · {branch_label}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    if st.button("Выйти", use_container_width=True):
        del st.session_state.user
        st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
#  СТРАНИЦЫ
# ══════════════════════════════════════════════════════════════════════════════
page = st.session_state.page
conn = get_db()

# ─── ДАШБОРД ──────────────────────────────────────────────────────────────────
if page == "dashboard":
    st.title("📊 Дашборд")

    n_proj     = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    n_contacts = conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
    n_tests    = conn.execute("SELECT COUNT(*) FROM quiz_results").fetchone()[0]
    n_today    = conn.execute("SELECT COUNT(*) FROM projects WHERE updated_at LIKE ?",
                              (datetime.now().strftime("%d.%m.%Y") + "%",)).fetchone()[0]

    c1, c2, c3, c4 = st.columns(4)
    for col, num, lbl in [
        (c1, n_proj, "Проектов"),
        (c2, n_contacts, "Контактов"),
        (c3, n_tests, "Тестов пройдено"),
        (c4, n_today, "Обновлено сегодня"),
    ]:
        with col:
            st.markdown(f"""
            <div class='stat-card'>
                <div class='stat-num'>{num}</div>
                <div class='stat-lbl'>{lbl}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("Последние проекты")
    rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC LIMIT 5").fetchall()
    if not rows:
        st.info("Пока нет проектов. Перейдите в «Загрузить файл» или «Проекты».")
    for row in rows:
        status_badge = {"active": '<span class="badge badge-green">Активен</span>',
                        "review": '<span class="badge badge-amber">На проверке</span>',
                        "draft":  '<span class="badge badge-gray">Черновик</span>'}.get(row["status"], "")
        st.markdown(f"""
        <div class='proj-card'>
            <div style='display:flex;align-items:center;justify-content:space-between;'>
                <div style='font-weight:500;font-size:14px;'>📁 {row["name"]} {status_badge}</div>
                <div style='font-size:11px;color:#94a3b8;'>{short_date(row["updated_at"])}</div>
            </div>
            <div style='font-size:12px;color:#64748b;margin-top:4px;'>Ответственный: {row["responsible"] or "—"}</div>
        </div>
        """, unsafe_allow_html=True)

# ─── ПРОЕКТЫ ──────────────────────────────────────────────────────────────────
elif page == "projects":
    st.title("📁 Проекты и скрипты")

    # Переключатель языка
    lang = st.radio("Язык скрипта", ["RU", "UZ"], horizontal=True, label_visibility="collapsed")

    if is_admin():
        with st.expander("➕ Создать проект вручную"):
            with st.form("new_proj"):
                pname  = st.text_input("Название проекта")
                presp  = st.text_input("Ответственный")
                pstat  = st.selectbox("Статус", ["active", "review", "draft"],
                                      format_func=lambda x: {"active":"Активен","review":"На проверке","draft":"Черновик"}[x])
                pscript = st.text_area("Скрипт (RU)", height=120)
                if st.form_submit_button("Создать"):
                    conn.execute(
                        "INSERT INTO projects (name,responsible,status,script_ru,script_uz,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                        (pname, presp, pstat, pscript, "", now(), now()))
                    conn.commit()
                    st.success("Проект создан!")
                    st.rerun()

    search = st.text_input("🔍 Поиск по проектам", placeholder="Название проекта...")
    rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
    if search:
        rows = [r for r in rows if search.lower() in r["name"].lower()]

    if not rows:
        st.info("Проектов пока нет.")

    for row in rows:
        st.markdown(f"""
        <div class='proj-card'>
            <div style='display:flex;align-items:center;justify-content:space-between;'>
                <div style='font-weight:500;font-size:14px;'>
                    📄 {row["name"]}
                    {'<span class="badge badge-green">Активен</span>' if row["status"]=="active" else
                     '<span class="badge badge-amber">На проверке</span>' if row["status"]=="review" else
                     '<span class="badge badge-gray">Черновик</span>'}
                </div>
                <div style='font-size:11px;color:#94a3b8;'>{short_date(row["updated_at"])}</div>
            </div>
            <div style='font-size:12px;color:#64748b;margin-top:3px;'>Ответственный: {row["responsible"] or "—"}</div>
        </div>
        """, unsafe_allow_html=True)

        script_text = (row["script_uz"] if lang == "UZ" else row["script_ru"]) or "—"
        st.markdown(f"<div class='script-preview'>{script_text[:400]}{'...' if len(script_text)>400 else ''}</div>",
                    unsafe_allow_html=True)

        col_a, col_b, col_c, col_d, col_e, _ = st.columns([1,1,1,1,1,3])
        with col_a:
            if st.button("📝 Тест", key=f"quiz_go_{row['id']}"):
                st.session_state.quiz_project_id = row["id"]
                st.session_state.page = "quiz"
                st.rerun()
        if is_admin():
            with col_b:
                if st.button("✏️ Ред.", key=f"edit_{row['id']}"):
                    st.session_state.edit_proj = row["id"]
            with col_c:
                # Перевод на узбекский
                if st.button("🇺🇿 UZ", key=f"tr_{row['id']}"):
                    with st.spinner("Перевожу..."):
                        uz = translate_to_uz(row["script_ru"] or "")
                    conn.execute("UPDATE projects SET script_uz=?, updated_at=? WHERE id=?",
                                 (uz, now(), row["id"]))
                    conn.commit()
                    st.success("Переведено!")
                    st.rerun()
            with col_d:
                if st.button("🗑️", key=f"del_{row['id']}"):
                    conn.execute("DELETE FROM projects WHERE id=?", (row["id"],))
                    conn.commit()
                    st.rerun()

        # Форма редактирования
        if is_admin() and st.session_state.get("edit_proj") == row["id"]:
            with st.form(f"edit_form_{row['id']}"):
                e_name   = st.text_input("Название",     value=row["name"])
                e_resp   = st.text_input("Ответственный", value=row["responsible"] or "")
                e_status = st.selectbox("Статус", ["active","review","draft"],
                                        index=["active","review","draft"].index(row["status"]),
                                        format_func=lambda x: {"active":"Активен","review":"На проверке","draft":"Черновик"}[x])
                e_script_ru = st.text_area("Скрипт RU", value=row["script_ru"] or "", height=150)
                e_script_uz = st.text_area("Скрипт UZ", value=row["script_uz"] or "", height=150)
                c1, c2 = st.columns(2)
                with c1:
                    if st.form_submit_button("💾 Сохранить"):
                        conn.execute(
                            "UPDATE projects SET name=?,responsible=?,status=?,script_ru=?,script_uz=?,updated_at=? WHERE id=?",
                            (e_name, e_resp, e_status, e_script_ru, e_script_uz, now(), row["id"]))
                        conn.commit()
                        del st.session_state.edit_proj
                        st.rerun()
                with c2:
                    if st.form_submit_button("Отмена"):
                        del st.session_state.edit_proj
                        st.rerun()
        st.markdown("<hr style='border:none;border-top:1px solid #f1f5f9;margin:4px 0 8px;'>", unsafe_allow_html=True)

# ─── ЗАГРУЗИТЬ ФАЙЛ ────────────────────────────────────────────────────────────
elif page == "upload":
    if not is_admin():
        st.error("Доступ только для администратора.")
        st.stop()

    st.title("⬆️ Загрузить скрипт из файла")
    st.info("Загрузите Word (.docx) или PDF — текст автоматически станет скриптом проекта.")

    uploaded = st.file_uploader("Выберите файл", type=["docx", "pdf"])
    if uploaded:
        ext = uploaded.name.rsplit(".", 1)[-1].lower()
        raw = uploaded.read()
        if ext == "docx":
            text = parse_docx(raw)
        else:
            text = parse_pdf(raw)

        st.subheader("Извлечённый текст")
        st.text_area("Скрипт (можно отредактировать)", value=text, height=250, key="parsed_text")

        with st.form("save_upload"):
            proj_name = st.text_input("Название проекта", value=uploaded.name.rsplit(".", 1)[0])
            responsible = st.text_input("Ответственный")
            status = st.selectbox("Статус", ["active","review","draft"],
                                  format_func=lambda x: {"active":"Активен","review":"На проверке","draft":"Черновик"}[x])
            auto_translate = st.checkbox("Автоперевод на узбекский (может занять 10–20 сек)")

            if st.form_submit_button("💾 Сохранить проект"):
                final_script = st.session_state.get("parsed_text", text)
                uz_script = ""
                if auto_translate:
                    with st.spinner("Перевожу на узбекский..."):
                        uz_script = translate_to_uz(final_script)
                conn.execute(
                    "INSERT INTO projects (name,responsible,status,script_ru,script_uz,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                    (proj_name, responsible, status, final_script, uz_script, now(), now()))
                conn.commit()
                st.success(f"Проект «{proj_name}» сохранён!")

# ─── КОНТАКТЫ ─────────────────────────────────────────────────────────────────
elif page == "contacts":
    st.title("👥 Контакты сотрудников")

    projects = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    if not projects:
        st.info("Сначала создайте хотя бы один проект.")
        st.stop()

    proj_names = {r["id"]: r["name"] for r in projects}
    selected_id = st.selectbox(
        "Выберите проект",
        options=list(proj_names.keys()),
        format_func=lambda x: proj_names[x],
    )

    # Получаем столбцы этого проекта
    cols_rows = conn.execute(
        "SELECT * FROM contact_columns WHERE project_id=? ORDER BY col_order", (selected_id,)
    ).fetchall()
    col_names = [r["col_name"] for r in cols_rows]

    if is_admin():
        with st.expander("⚙️ Управление столбцами"):
            c1, c2 = st.columns([3, 1])
            with c1:
                new_col = st.text_input("Название нового столбца", key="new_col_input")
            with c2:
                st.markdown("<br>", unsafe_allow_html=True)
                if st.button("➕ Добавить столбец"):
                    if new_col and new_col not in col_names:
                        order = len(col_names)
                        conn.execute(
                            "INSERT INTO contact_columns (project_id,col_name,col_order) VALUES (?,?,?)",
                            (selected_id, new_col, order))
                        conn.commit()
                        st.rerun()
                    elif new_col in col_names:
                        st.warning("Такой столбец уже есть.")

            if col_names:
                del_col = st.selectbox("Удалить столбец", [""] + col_names)
                if st.button("🗑️ Удалить столбец") and del_col:
                    conn.execute(
                        "DELETE FROM contact_columns WHERE project_id=? AND col_name=?",
                        (selected_id, del_col))
                    # Удаляем данные из контактов
                    contacts_raw = conn.execute("SELECT * FROM contacts WHERE project_id=?", (selected_id,)).fetchall()
                    for cr in contacts_raw:
                        d = json.loads(cr["data"])
                        d.pop(del_col, None)
                        conn.execute("UPDATE contacts SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), cr["id"]))
                    conn.commit()
                    st.rerun()

    # Контакты этого проекта
    contact_rows = conn.execute("SELECT * FROM contacts WHERE project_id=?", (selected_id,)).fetchall()
    contacts_data = [{"_id": r["id"], **json.loads(r["data"])} for r in contact_rows]

    if not col_names:
        st.warning("Сначала добавьте столбцы для этого проекта (кнопка «Управление столбцами»).")
    else:
        # Карточки
        if contacts_data:
            st.subheader("Карточки")
            card_cols = st.columns(3)
            name_col = col_names[0]  # первый столбец = имя
            for i, cd in enumerate(contacts_data):
                name_val = cd.get(name_col, "—")
                av_s = avatar_style(i)
                with card_cols[i % 3]:
                    st.markdown(f"""
                    <div style='background:white;border:1px solid #e5e7eb;border-radius:12px;padding:12px 13px;margin-bottom:8px;display:flex;align-items:center;gap:10px;'>
                        <div style='width:38px;height:38px;border-radius:50%;{av_s}display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;flex-shrink:0;'>
                            {initials(name_val)}
                        </div>
                        <div>
                            {''.join(f'<div style="font-size:{"13px" if j==0 else "11px"};{"font-weight:500;" if j==0 else "color:#64748b;"}">{cd.get(c,"—")}</div>' for j,c in enumerate(col_names[:3]))}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

        # Таблица — редактируемая
        st.subheader("Таблица (редактирование)")
        if contacts_data:
            df_data = [{c: cd.get(c, "") for c in col_names} for cd in contacts_data]
            ids     = [cd["_id"] for cd in contacts_data]
        else:
            df_data = []
            ids     = []

        if is_admin():
            edited_df = st.data_editor(
                pd.DataFrame(df_data, columns=col_names) if df_data else pd.DataFrame(columns=col_names),
                num_rows="dynamic",
                use_container_width=True,
                key=f"de_{selected_id}",
            )
            if st.button("💾 Сохранить изменения в таблице"):
                # Удаляем старые и записываем новые
                conn.execute("DELETE FROM contacts WHERE project_id=?", (selected_id,))
                for _, row_data in edited_df.iterrows():
                    d = {c: str(row_data.get(c, "")) for c in col_names}
                    conn.execute("INSERT INTO contacts (project_id,data) VALUES (?,?)",
                                 (selected_id, json.dumps(d, ensure_ascii=False)))
                conn.commit()
                st.success("Сохранено!")
                st.rerun()

            # Загрузка из Excel/CSV
            with st.expander("📥 Загрузить из Excel / CSV"):
                f = st.file_uploader("Excel или CSV", type=["xlsx","csv"], key="contact_import")
                if f:
                    try:
                        if f.name.endswith(".csv"):
                            imp_df = pd.read_csv(f)
                        else:
                            imp_df = pd.read_excel(f)
                        st.dataframe(imp_df.head(5))
                        col_map = {}
                        st.markdown("**Сопоставьте столбцы файла → столбцы проекта:**")
                        for col in col_names:
                            col_map[col] = st.selectbox(f"{col} ←", ["(пропустить)"] + list(imp_df.columns), key=f"map_{col}")
                        if st.button("Импортировать"):
                            conn.execute("DELETE FROM contacts WHERE project_id=?", (selected_id,))
                            for _, r in imp_df.iterrows():
                                d = {c: str(r[col_map[c]]) if col_map[c] != "(пропустить)" else "" for c in col_names}
                                conn.execute("INSERT INTO contacts (project_id,data) VALUES (?,?)",
                                             (selected_id, json.dumps(d, ensure_ascii=False)))
                            conn.commit()
                            st.success("Импорт завершён!")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Ошибка: {e}")
        else:
            # Только чтение для операторов
            if df_data:
                st.dataframe(pd.DataFrame(df_data, columns=col_names), use_container_width=True)
            else:
                st.info("Контакты пока не добавлены.")

# ─── ТЕСТЫ ───────────────────────────────────────────────────────────────────
elif page == "quiz":
    st.title("📝 Тесты")

    projects = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    if not projects:
        st.info("Нет проектов.")
        st.stop()

    # Если пришли с кнопки «Тест» из проектов
    default_id = st.session_state.get("quiz_project_id")
    proj_names = {r["id"]: r["name"] for r in projects}
    sel_id = st.selectbox(
        "Проект",
        list(proj_names.keys()),
        index=list(proj_names.keys()).index(default_id) if default_id in proj_names else 0,
        format_func=lambda x: proj_names[x],
    )

    questions = conn.execute(
        "SELECT * FROM quiz_questions WHERE project_id=?", (sel_id,)
    ).fetchall()

    if not questions:
        st.info("Тест для этого проекта ещё не создан. Обратитесь к администратору.")
        st.stop()

    # Инициализация состояния теста
    qkey = f"quiz_state_{sel_id}"
    if qkey not in st.session_state or st.session_state.get(f"quiz_proj_{sel_id}") != sel_id:
        st.session_state[qkey] = {
            "current": 0,
            "answers": {},
            "finished": False,
        }
        st.session_state[f"quiz_proj_{sel_id}"] = sel_id

    qs = st.session_state[qkey]

    if qs["finished"]:
        correct = sum(
            1 for q in questions
            if qs["answers"].get(q["id"]) == q["correct_index"]
        )
        total   = len(questions)
        pct     = int(correct / total * 100)
        passed  = pct >= 70

        st.markdown(f"""
        <div style='text-align:center;padding:30px 20px;background:{"#f0fdf4" if passed else "#fef2f2"};
             border-radius:16px;border:1px solid {"#bbf7d0" if passed else "#fecaca"};margin:20px 0;'>
            <div style='font-size:48px;'>{"✅" if passed else "❌"}</div>
            <div style='font-size:28px;font-weight:600;color:{"#15803d" if passed else "#b91c1c"};margin:10px 0;'>{pct}%</div>
            <div style='font-size:16px;color:{"#166534" if passed else "#991b1b"};'>
                {"Тест сдан! Отличная работа." if passed else "Тест не сдан. Нужно пересдать (порог 70%)."}
            </div>
            <div style='font-size:14px;color:#64748b;margin-top:8px;'>Правильных ответов: {correct} из {total}</div>
        </div>
        """, unsafe_allow_html=True)

        # Сохранение результата
        already = conn.execute(
            "SELECT id FROM quiz_results WHERE user_id=? AND project_id=? AND taken_at LIKE ?",
            (user["id"], sel_id, datetime.now().strftime("%d.%m.%Y") + "%")
        ).fetchone()
        if not already:
            conn.execute(
                "INSERT INTO quiz_results (user_id,project_id,score,total,passed,taken_at) VALUES (?,?,?,?,?,?)",
                (user["id"], sel_id, correct, total, int(passed), now()))
            conn.commit()

        if st.button("🔄 Пройти снова"):
            del st.session_state[qkey]
            st.rerun()
    else:
        idx  = qs["current"]
        q    = questions[idx]
        opts = json.loads(q["options"])
        total = len(questions)

        # Прогресс
        st.progress((idx) / total)
        st.markdown(f"<div style='font-size:12px;color:#64748b;margin-bottom:8px;'>Вопрос {idx+1} из {total} · {proj_names[sel_id]}</div>",
                    unsafe_allow_html=True)
        st.markdown(f"### {q['question']}")

        already_answered = q["id"] in qs["answers"]

        for i, opt in enumerate(opts):
            style_extra = ""
            if already_answered:
                if i == q["correct_index"]:
                    style_extra = "border:1.5px solid #16a34a;background:#f0fdf4;color:#15803d;"
                elif i == qs["answers"].get(q["id"]):
                    style_extra = "border:1.5px solid #dc2626;background:#fef2f2;color:#b91c1c;"
                else:
                    style_extra = "opacity:.6;"
            btn_disabled = already_answered
            if st.button(opt, key=f"ans_{sel_id}_{idx}_{i}", disabled=btn_disabled,
                         use_container_width=True):
                qs["answers"][q["id"]] = i
                st.rerun()

        if already_answered:
            correct_opt = opts[q["correct_index"]]
            user_opt    = opts[qs["answers"][q["id"]]]
            if qs["answers"][q["id"]] == q["correct_index"]:
                st.success("Верно!")
            else:
                st.error(f"Неверно. Правильный ответ: **{correct_opt}**")

            if st.button("Следующий вопрос →" if idx < total-1 else "Завершить тест"):
                if idx < total - 1:
                    qs["current"] += 1
                else:
                    qs["finished"] = True
                st.rerun()

# ─── РЕЗУЛЬТАТЫ ───────────────────────────────────────────────────────────────
elif page == "results":
    if not is_admin():
        st.error("Доступ только для администратора.")
        st.stop()

    st.title("📈 Результаты тестов")

    projects = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    proj_names = {r["id"]: r["name"] for r in projects}
    filter_proj = st.selectbox("Проект", ["Все"] + list(proj_names.keys()),
                               format_func=lambda x: "Все проекты" if x == "Все" else proj_names[x])

    query = """
        SELECT qr.*, u.display_name, u.branch, p.name as proj_name
        FROM quiz_results qr
        JOIN users u ON u.id = qr.user_id
        JOIN projects p ON p.id = qr.project_id
    """
    if filter_proj != "Все":
        rows = conn.execute(query + " WHERE qr.project_id=? ORDER BY qr.taken_at DESC", (filter_proj,)).fetchall()
    else:
        rows = conn.execute(query + " ORDER BY qr.taken_at DESC").fetchall()

    if not rows:
        st.info("Результатов пока нет.")
        st.stop()

    # Экспорт
    df_export = pd.DataFrame([{
        "Сотрудник":  r["display_name"],
        "Проект":     r["proj_name"],
        "Филиал":     r["branch"],
        "Балл":       f"{r['score']}/{r['total']}",
        "Результат":  "Сдал" if r["passed"] else "Не сдал",
        "Дата":       r["taken_at"],
    } for r in rows])

    c1, c2 = st.columns([4, 1])
    with c2:
        st.download_button("📥 Экспорт Excel",
                           data=df_export.to_csv(index=False).encode("utf-8-sig"),
                           file_name="results.csv", mime="text/csv")

    for r in rows:
        pct = int(r["score"] / r["total"] * 100) if r["total"] else 0
        passed = r["passed"]
        branch_label = {"tashkent": "Ташкент", "bukhara": "Бухара", "all": "Все"}.get(r["branch"], r["branch"])
        av_s = avatar_style(r["user_id"])
        badge = f'<span class="badge badge-green">Сдал</span>' if passed else f'<span class="badge badge-red">Не сдал</span>'
        st.markdown(f"""
        <div style='background:white;border:1px solid #e5e7eb;border-radius:12px;padding:12px 16px;
                    display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;'>
            <div style='display:flex;align-items:center;gap:12px;'>
                <div style='width:38px;height:38px;border-radius:50%;{av_s}display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;'>
                    {initials(r["display_name"])}
                </div>
                <div>
                    <div style='font-weight:500;font-size:14px;'>{r["display_name"]}</div>
                    <div style='font-size:12px;color:#64748b;'>{r["proj_name"]} · {branch_label} · {r["taken_at"]}</div>
                </div>
            </div>
            <div style='display:flex;align-items:center;gap:12px;'>
                <div style='font-size:22px;font-weight:600;
                    color:{"#15803d" if pct>=70 else "#b91c1c"};'>{pct}%</div>
                {badge}
            </div>
        </div>
        """, unsafe_allow_html=True)

# ─── УПРАВЛЕНИЕ ТЕСТАМИ ───────────────────────────────────────────────────────
elif page == "quiz_edit":
    if not is_admin():
        st.error("Доступ только для администратора.")
        st.stop()

    st.title("🛠️ Управление тестами")

    projects = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    if not projects:
        st.info("Нет проектов.")
        st.stop()

    proj_names = {r["id"]: r["name"] for r in projects}
    sel_id = st.selectbox("Проект", list(proj_names.keys()),
                          format_func=lambda x: proj_names[x], key="qe_sel")

    existing = conn.execute(
        "SELECT * FROM quiz_questions WHERE project_id=?", (sel_id,)
    ).fetchall()

    if existing:
        st.subheader(f"Вопросы ({len(existing)} шт.)")
        for q in existing:
            opts = json.loads(q["options"])
            with st.expander(f"❓ {q['question'][:60]}"):
                with st.form(f"edit_q_{q['id']}"):
                    eq_text = st.text_input("Вопрос", value=q["question"])
                    eq_opts = []
                    for j, o in enumerate(opts):
                        eq_opts.append(st.text_input(f"Вариант {j+1}", value=o, key=f"op_{q['id']}_{j}"))
                    eq_opts = [o for o in eq_opts if o.strip()]
                    while len(eq_opts) < 2:
                        eq_opts.append("")
                    eq_correct = st.selectbox("Правильный ответ", range(len(eq_opts)),
                                              index=q["correct_index"],
                                              format_func=lambda x: eq_opts[x])
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.form_submit_button("💾 Сохранить"):
                            conn.execute(
                                "UPDATE quiz_questions SET question=?,options=?,correct_index=? WHERE id=?",
                                (eq_text, json.dumps(eq_opts, ensure_ascii=False), eq_correct, q["id"]))
                            conn.commit()
                            st.rerun()
                    with c2:
                        if st.form_submit_button("🗑️ Удалить вопрос"):
                            conn.execute("DELETE FROM quiz_questions WHERE id=?", (q["id"],))
                            conn.commit()
                            st.rerun()

    st.markdown("---")
    st.subheader("➕ Добавить вопрос")
    with st.form("add_question"):
        q_text = st.text_input("Текст вопроса")
        st.markdown("**Варианты ответов (минимум 2):**")
        o1 = st.text_input("Вариант 1")
        o2 = st.text_input("Вариант 2")
        o3 = st.text_input("Вариант 3 (опционально)")
        o4 = st.text_input("Вариант 4 (опционально)")
        opts_list = [o for o in [o1, o2, o3, o4] if o.strip()]
        correct_idx = st.selectbox("Правильный ответ",
                                   range(len(opts_list)) if opts_list else [0],
                                   format_func=lambda x: opts_list[x] if opts_list else "—")
        if st.form_submit_button("Добавить вопрос"):
            if q_text and len(opts_list) >= 2:
                conn.execute(
                    "INSERT INTO quiz_questions (project_id,question,options,correct_index) VALUES (?,?,?,?)",
                    (sel_id, q_text, json.dumps(opts_list, ensure_ascii=False), correct_idx))
                conn.commit()
                st.success("Вопрос добавлен!")
                st.rerun()
            else:
                st.error("Заполните вопрос и минимум 2 варианта.")

# ─── TELEGRAM ─────────────────────────────────────────────────────────────────
elif page == "telegram":
    if not is_admin():
        st.error("Доступ только для администратора.")
        st.stop()

    st.title("✈️ Telegram интеграция")
    st.info("Подключите Telegram-канал проекта — последние 5 сообщений будут отображаться в базе знаний.")

    projects = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    for proj in projects:
        with st.expander(f"📁 {proj['name']} — {proj['tg_channel'] or 'не подключён'}"):
            with st.form(f"tg_{proj['id']}"):
                tg = st.text_input("Username канала (например @my_channel)",
                                   value=proj["tg_channel"] or "")
                if st.form_submit_button("💾 Сохранить"):
                    conn.execute("UPDATE projects SET tg_channel=? WHERE id=?", (tg, proj["id"]))
                    conn.commit()
                    st.success("Сохранено!")
                    st.rerun()

            # Показываем сохранённые сообщения из БД
            msgs = conn.execute(
                "SELECT * FROM tg_messages WHERE project_id=? ORDER BY sent_at DESC LIMIT 5",
                (proj["id"],)
            ).fetchall()

            if msgs:
                st.markdown("**Последние сообщения из канала:**")
                for m in msgs:
                    st.markdown(f"""
                    <div class='tg-msg'>
                        {m['message']}
                        <div style='font-size:11px;color:#64748b;margin-top:4px;text-align:right;'>{m['sent_at']}</div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.caption("Сообщений пока нет. Для автоматической загрузки нужен Telegram Bot API токен (настраивается отдельно).")

            # Ручное добавление новости
            with st.form(f"tg_msg_{proj['id']}"):
                msg_text = st.text_area("Добавить новость вручную")
                if st.form_submit_button("📢 Опубликовать"):
                    if msg_text.strip():
                        conn.execute(
                            "INSERT INTO tg_messages (project_id,message,sent_at) VALUES (?,?,?)",
                            (proj["id"], msg_text, now()))
                        conn.commit()
                        st.success("Новость добавлена!")
                        st.rerun()

conn.close()
