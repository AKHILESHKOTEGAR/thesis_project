import streamlit as st
import pandas as pd
import sqlite3
import os
import re
import json
import hashlib
import uuid
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import date, timedelta
from openai import OpenAI

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
ADMIN_USERNAME = st.secrets.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = st.secrets.get("ADMIN_PASSWORD", "password123")
DB_PATH = "data/thesis_data.db"
MODEL_NAME = "openai/gpt-oss-120b:free"
_PW_PEPPER = st.secrets.get("PW_PEPPER", "tib_research_2024")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=st.secrets["OPENROUTER_API_KEY"],
)

if not os.path.exists("data"):
    os.makedirs("data")

# ---------------------------------------------------------------------------
# GLOBAL CSS
# ---------------------------------------------------------------------------
def inject_css():
    st.markdown("""
    <style>
    .block-container { padding: 2.5rem 3rem 3rem; max-width: 1100px; }
    section[data-testid="stSidebar"] > div {
        background: #0d1117; border-right: 1px solid rgba(255,255,255,0.06);
    }
    h1 { font-size: 2rem !important; font-weight: 700 !important; letter-spacing: -0.02em; }
    h2 { font-size: 1.4rem !important; font-weight: 600 !important; }
    h3 { font-size: 1.1rem !important; font-weight: 600 !important; }
    .stButton > button {
        border-radius: 10px !important; font-weight: 600 !important;
        font-size: 0.9rem !important; padding: 0.55rem 1.4rem !important;
        transition: all 0.18s ease !important; border: 1px solid transparent !important;
    }
    .stButton > button:hover { transform: translateY(-1px) !important; }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #6366f1, #4f46e5) !important;
        box-shadow: 0 2px 14px rgba(99,102,241,0.35) !important;
    }
    .stButton > button[kind="primary"]:hover {
        box-shadow: 0 4px 22px rgba(99,102,241,0.55) !important;
    }
    .stButton > button[kind="secondary"] {
        background: rgba(255,255,255,0.05) !important;
        border-color: rgba(255,255,255,0.12) !important; color: #e6edf3 !important;
    }
    .stButton > button[kind="secondary"]:hover {
        background: rgba(255,255,255,0.1) !important;
        border-color: rgba(255,255,255,0.2) !important;
    }
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea,
    .stSelectbox > div > div {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        border-radius: 10px !important; color: #e6edf3 !important;
    }
    .stTextInput > div > div > input:focus,
    .stTextArea > div > div > textarea:focus {
        border-color: rgba(99,102,241,0.6) !important;
        box-shadow: 0 0 0 2px rgba(99,102,241,0.15) !important;
    }
    [data-testid="metric-container"] {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 14px !important; padding: 18px 20px !important;
    }
    [data-testid="metric-container"] [data-testid="stMetricValue"] {
        font-size: 1.8rem !important; font-weight: 700 !important;
    }
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #6366f1, #a855f7) !important;
        border-radius: 10px !important;
    }
    .stProgress > div > div > div {
        background: rgba(255,255,255,0.07) !important; border-radius: 10px !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"] > div > div {
        border-radius: 14px !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        background: rgba(255,255,255,0.025) !important; padding: 6px !important;
    }
    hr { border-color: rgba(255,255,255,0.07) !important; margin: 1.5rem 0 !important; }
    .streamlit-expanderHeader {
        background: rgba(255,255,255,0.04) !important; border-radius: 10px !important;
        border: 1px solid rgba(255,255,255,0.08) !important; font-weight: 500 !important;
    }
    .streamlit-expanderHeader:hover { background: rgba(255,255,255,0.07) !important; }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px; border-bottom: 1px solid rgba(255,255,255,0.08) !important;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0 !important; background: transparent !important;
        color: #94a3b8 !important; font-weight: 500 !important; padding: 8px 18px !important;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(99,102,241,0.15) !important; color: #a5b4fc !important;
        border-bottom: 2px solid #6366f1 !important;
    }
    [data-testid="stChatMessage"] {
        border-radius: 14px !important;
        border: 1px solid rgba(255,255,255,0.07) !important; margin: 6px 0 !important;
    }
    .stAlert { border-radius: 12px !important; border: none !important; }
    [data-testid="stDataFrame"] { border-radius: 12px !important; overflow: hidden !important; }
    section[data-testid="stSidebar"] .stButton > button {
        width: 100% !important; text-align: left !important;
        background: rgba(255,255,255,0.04) !important;
        border-color: rgba(255,255,255,0.08) !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background: rgba(99,102,241,0.15) !important;
        border-color: rgba(99,102,241,0.3) !important;
    }
    </style>
    """, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# DATABASE
# ---------------------------------------------------------------------------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 name TEXT, email TEXT UNIQUE, password_hash TEXT,
                 university TEXT, course TEXT, semester TEXT,
                 mobile TEXT, dob TEXT, location TEXT, created_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS study_logs (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 timestamp TEXT, name TEXT, email TEXT, university TEXT,
                 course TEXT, semester TEXT, question TEXT,
                 attempt_1 TEXT, attempt_2 TEXT, teach_back TEXT,
                 ai_feedback TEXT, score_1 TEXT, score_2 TEXT, final_grade TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS quiz_sessions (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 student_email TEXT, student_name TEXT, topic TEXT, mode TEXT,
                 questions_json TEXT, immediate_score INTEGER, date_studied TEXT,
                 delayed_score INTEGER, delayed_quiz_done INTEGER DEFAULT 0,
                 retention_rate REAL)''')
    conn.commit()
    conn.close()

# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------
def _hash(pw: str) -> str:
    return hashlib.sha256((_PW_PEPPER + pw).encode()).hexdigest()

def register_user(name, email, password, university, course, semester, mobile, dob, location):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            '''INSERT INTO users (name,email,password_hash,university,course,semester,
                                  mobile,dob,location,created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)''',
            (name, email, _hash(password), university, course, semester,
             mobile, dob, location, pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        conn.close()
        return True, None
    except sqlite3.IntegrityError:
        return False, "Email already registered — please log in."
    except Exception as e:
        return False, str(e)

def login_user(email: str, password: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT name,email,university,course,semester,mobile,dob,location "
              "FROM users WHERE email=? AND password_hash=?", (email, _hash(password)))
    row = c.fetchone()
    conn.close()
    if not row:
        return None, "Incorrect email or password."
    keys = ["Name", "Email", "University", "Course", "Semester", "Mobile", "DOB", "Location"]
    return dict(zip(keys, row)), None

def verify_email_dob(email: str, dob: str):
    """Returns (name, None) if email+DOB match, else (None, error)."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT name FROM users WHERE email=? AND dob=?", (email, dob))
    row = c.fetchone()
    conn.close()
    if not row:
        return None, "No account found with that email and date of birth."
    return row[0], None

def reset_password(email: str, new_password: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE users SET password_hash=? WHERE email=?", (_hash(new_password), email))
    conn.commit()
    conn.close()

def admin_reset_password(email: str, new_password: str):
    reset_password(email, new_password)

# ---------------------------------------------------------------------------
# QUIZ DB HELPERS
# ---------------------------------------------------------------------------
def save_quiz_session(email, name, topic, mode, questions_json, immediate_score):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        '''INSERT INTO quiz_sessions
           (student_email,student_name,topic,mode,questions_json,
            immediate_score,date_studied,delayed_quiz_done)
           VALUES (?,?,?,?,?,?,?,0)''',
        (email, name, topic, mode, questions_json, immediate_score, date.today().isoformat()),
    )
    sid = c.lastrowid
    conn.commit()
    conn.close()
    return sid

def get_due_sessions(email):
    cutoff = (date.today() - timedelta(days=5)).isoformat()
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT * FROM quiz_sessions "
        "WHERE student_email=? AND delayed_quiz_done=0 AND date_studied<=?",
        conn, params=(email, cutoff),
    )
    conn.close()
    return df

def update_delayed_quiz(session_id, delayed_score, retention_rate):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE quiz_sessions SET delayed_score=?,delayed_quiz_done=1,retention_rate=? WHERE id=?",
        (delayed_score, retention_rate, session_id),
    )
    conn.commit()
    conn.close()

def get_all_quiz_sessions(email):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT * FROM quiz_sessions WHERE student_email=? ORDER BY date_studied DESC",
        conn, params=(email,),
    )
    conn.close()
    return df

def calculate_retention(immediate, delayed):
    if not immediate:
        return 0.0
    return round((delayed / immediate) * 100, 1)

init_db()

# ---------------------------------------------------------------------------
# REMINDER HELPERS
# ---------------------------------------------------------------------------
def generate_ics(name: str, topic: str, due: date) -> str:
    uid = f"tib-{uuid.uuid4()}@teachitback"
    dt  = due.strftime("%Y%m%d")
    return (
        "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Teach It Back AI//EN\nMETHOD:PUBLISH\n"
        "BEGIN:VEVENT\n"
        f"UID:{uid}\nDTSTART;VALUE=DATE:{dt}\nDTEND;VALUE=DATE:{dt}\n"
        f"SUMMARY:Retention Quiz Due: {topic[:60]}\n"
        f"DESCRIPTION:Hi {name}! Your 5-day retention quiz for \"{topic}\" is due today. "
        "Log in to Teach It Back AI to take it.\n"
        "STATUS:CONFIRMED\nEND:VEVENT\nEND:VCALENDAR"
    )

def send_reminder_email(to_email: str, name: str, topic: str, due: date):
    """Requires SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS in .streamlit/secrets.toml"""
    try:
        host = st.secrets.get("SMTP_HOST", "")
        port = int(st.secrets.get("SMTP_PORT", 587))
        user = st.secrets.get("SMTP_USER", "")
        pw   = st.secrets.get("SMTP_PASS", "")
        frm  = st.secrets.get("SMTP_FROM", user)
        if not (host and user and pw):
            return False, "SMTP not configured"
        msg = MIMEMultipart()
        msg["From"]    = frm
        msg["To"]      = to_email
        msg["Subject"] = f"Reminder: Retention Quiz Due — {topic[:45]}"
        msg.attach(MIMEText(
            f"Hi {name},\n\n"
            f"Your 5-day retention quiz for:\n\n  \"{topic}\"\n\n"
            f"is due on {due.strftime('%B %d, %Y')}.\n\n"
            "Log back in to Teach It Back AI — you'll see a banner on the home page.\n\n"
            "Good luck!\n— Teach It Back AI",
            "plain",
        ))
        with smtplib.SMTP(host, port, timeout=10) as srv:
            srv.ehlo(); srv.starttls(); srv.login(user, pw); srv.send_message(msg)
        return True, None
    except Exception as e:
        return False, str(e)

# ---------------------------------------------------------------------------
# AI FUNCTIONS
# ---------------------------------------------------------------------------
def generate_quiz(topic):
    prompt = (
        f"Generate exactly 5 multiple-choice questions to test understanding of: \"{topic}\"\n\n"
        "Return ONLY a valid JSON array. No markdown, no code fences.\n\n"
        '[{{"question":"?","options":["A","B","C","D"],"correctIndex":0}}]\n\n'
        "correctIndex is 0-based. Test genuine conceptual understanding."
    )
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": "Output ONLY valid JSON. No markdown, no explanation."},
            {"role": "user",   "content": prompt},
        ],
    )
    raw = resp.choices[0].message.content.strip()
    for text in [raw, (lambda m: m.group() if m else None)(re.search(r"\[.*\]", raw, re.DOTALL))]:
        if not text:
            continue
        try:
            qs = json.loads(text)
            if isinstance(qs, list) and qs:
                return qs[:5]
        except Exception:
            pass
    return None

def stream_hints(question, attempt1):
    stream = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": "You are a University Professor. Teach by explaining deep logic without giving the final answer."},
            {"role": "user",   "content": (
                f"Student studying: {question}. First attempt: {attempt1}. "
                "Provide a high-depth conceptual guide — components, mechanisms, analogies. "
                "Do NOT give the final answer. 200-300 words min."
            )},
        ],
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta

def stream_evaluation(question, attempt1, attempt2, teach_back):
    stream = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": (
                "You are a senior university professor grading a student's learning session. "
                "CRITICAL: Your response MUST start with these three lines — no preamble, no markdown before them:\n"
                "SCORE1: 6/10\n"
                "SCORE2: 8/10\n"
                "FINAL: 7/10\n"
                "Replace the numbers with your actual grades (integers 0-10). "
                "Then write a detailed academic evaluation."
            )},
            {"role": "user", "content": (
                f"Topic: {question}\n\n"
                f"Attempt 1 (before hints): {attempt1}\n\n"
                f"Attempt 2 (after hints): {attempt2}\n\n"
                f"ELI5 explanation: {teach_back}\n\n"
                "Grade each attempt and provide a detailed academic report. "
                "Remember: begin with SCORE1, SCORE2, FINAL lines exactly as instructed."
            )},
        ],
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta

def stream_chat(topic, messages):
    stream = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": f"You are a knowledgeable AI tutor for: {topic}. Answer directly, thoroughly, no restrictions."},
        ] + messages,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta

def extract_score(label, text):
    # Try: SCORE1: 7/10  |  SCORE1: 7  |  SCORE1 - 7  |  **SCORE1: 7**
    patterns = [
        rf"\*{{0,2}}{re.escape(label)}\*{{0,2}}\s*[:\-]\s*\*{{0,2}}(\d{{1,2}})\b",
        rf"{re.escape(label)}\s*[:\-]\s*(\d{{1,2}})\s*/\s*10",
        rf"{re.escape(label)}\s*[:\-]\s*(\d{{1,2}})",
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            val = int(m.group(1))
            return f"{min(val, 10)}/10"
    return "—/10"

# ---------------------------------------------------------------------------
# STREAMLIT SETUP + SESSION STATE
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Teach It Back AI", page_icon="🎓", layout="wide")
inject_css()

_defaults = {
    "page": "auth", "step": 1, "admin_logged_in": False,
    "user_info": {}, "study_session": {}, "mode": None,
    "chat_history": [], "chat_topic": "", "quiz_questions": [],
    "quiz_answers": {}, "immediate_score": 0,
    "quiz_topic": "", "quiz_mode": "", "delayed_quiz_session": None,
    "reset_verified_email": None,
}
for _k, _v in _defaults.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ---------------------------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🎓 Teach It Back")
    st.caption("AI Research Tool")
    st.divider()
    if not st.session_state.admin_logged_in:
        with st.expander("Admin Login"):
            _u  = st.text_input("Username", key="admin_user")
            _pw = st.text_input("Password", type="password", key="admin_pw")
            if st.button("Login", key="admin_login_btn"):
                if _u == ADMIN_USERNAME and _pw == ADMIN_PASSWORD:
                    st.session_state.admin_logged_in = True
                    st.session_state.page = "admin_dashboard"
                    st.rerun()
                else:
                    st.error("Incorrect credentials")
    else:
        st.success("Admin logged in")
        if st.button("Open Dashboard"):
            st.session_state.page = "admin_dashboard"
            st.rerun()
        if st.button("Logout Admin"):
            st.session_state.admin_logged_in = False
            st.session_state.page = "auth"
            st.rerun()
    if st.session_state.user_info:
        st.divider()
        st.markdown(f"**{st.session_state.user_info.get('Name', '')}**")
        st.caption(st.session_state.user_info.get("Course", ""))
        st.markdown("")
        if st.button("My Analytics",  key="sb_analytics"): st.session_state.page = "results_dashboard"; st.rerun()
        if st.button("Choose Mode",   key="sb_mode"):      st.session_state.page = "mode_select";       st.rerun()
        if st.button("Logout",        key="sb_logout"):
            for _k in list(st.session_state.keys()): del st.session_state[_k]
            st.rerun()

# ===========================================================================
# PAGE: ADMIN DASHBOARD
# ===========================================================================
if st.session_state.page == "admin_dashboard":
    if not st.session_state.admin_logged_in:
        st.session_state.page = "auth"; st.rerun()

    st.markdown("# Admin Dashboard")
    st.caption("Authorized access only — thesis research data")
    if st.button("Refresh"): st.rerun()

    tab0, tab1, tab2, tab3 = st.tabs(["Manage Students", "Study Logs — Mode 1", "Quiz Sessions — All Modes", "Research Analytics"])

    with tab0:
        conn     = sqlite3.connect(DB_PATH)
        users_df = pd.read_sql_query(
            "SELECT id,name,email,university,course,semester,mobile,dob,location,created_at FROM users",
            conn,
        )
        conn.close()

        if users_df.empty:
            st.info("No registered students yet.")
        else:
            st.metric("Registered Students", len(users_df))
            st.dataframe(users_df, use_container_width=True, hide_index=True)
            opts = users_df.apply(lambda x: f"{x['name']} — {x['email']}", axis=1).tolist()

            st.divider()
            st.markdown("#### Reset Student Password")
            st.warning("Use this when a student can't recover via Forgot Password.")
            pr_sel = st.selectbox("Select student", options=opts, key="pr_student_sel")
            pr_pw1 = st.text_input("New Password",     type="password", key="pr_pw1")
            pr_pw2 = st.text_input("Confirm Password", type="password", key="pr_pw2")
            if st.button("Reset Password", key="pr_btn"):
                if not pr_pw1:
                    st.warning("Enter a new password.")
                elif len(pr_pw1) < 6:
                    st.error("Password must be at least 6 characters.")
                elif pr_pw1 != pr_pw2:
                    st.error("Passwords do not match.")
                else:
                    pr_email = pr_sel.split(" — ")[1].strip()
                    admin_reset_password(pr_email, pr_pw1)
                    st.success(f"Password reset for {pr_email}.")

            st.divider()
            st.markdown("#### Delete Student Account")
            st.error(
                "**Permanent.** Deletes the account plus ALL their study logs and quiz sessions. Cannot be undone."
            )
            to_del = st.selectbox("Select student to delete", options=opts, key="del_student_sel")
            confirm_email = st.text_input(
                "Type the student's email to confirm", placeholder="email@university.de",
                key="del_confirm_email",
            )
            if st.button("Delete Account & All Data", type="primary", key="del_student_btn"):
                sel_email = to_del.split(" — ")[1].strip()
                if confirm_email.strip().lower() != sel_email.lower():
                    st.error("Email does not match. Nothing deleted.")
                else:
                    try:
                        conn = sqlite3.connect(DB_PATH)
                        conn.execute("DELETE FROM study_logs    WHERE email=?", (sel_email,))
                        conn.execute("DELETE FROM quiz_sessions WHERE student_email=?", (sel_email,))
                        conn.execute("DELETE FROM users         WHERE email=?", (sel_email,))
                        conn.commit()
                        conn.close()
                        st.success(f"Account '{sel_email}' and all associated data deleted.")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))

    with tab1:
        conn   = sqlite3.connect(DB_PATH)
        fl_df  = pd.read_sql_query("SELECT * FROM study_logs", conn)
        conn.close()
        if not fl_df.empty:
            st.metric("Total Mode 1 Records", len(fl_df))
            st.dataframe(fl_df, use_container_width=True)
            st.download_button("Download CSV", fl_df.to_csv(index=False).encode(),
                               f"study_logs_{date.today()}.csv", "text/csv")
            st.divider()
            st.subheader("Delete Record")
            st.warning("Permanent — cannot be undone.")
            opts   = fl_df.apply(lambda x: f"#{x['id']} — {x['name']} ({x['email']})", axis=1).tolist()
            to_del = st.selectbox("Select record", options=opts)
            if st.button("Delete Selected", type="primary"):
                sel_id = to_del.split(" — ")[0].replace("#", "")
                try:
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("DELETE FROM study_logs WHERE id=?", (sel_id,))
                    conn.commit(); conn.close()
                    st.success(f"Record #{sel_id} deleted."); st.rerun()
                except Exception as e:
                    st.error(str(e))
        else:
            st.info("No study log data yet.")

    with tab2:
        conn = sqlite3.connect(DB_PATH)
        qdf  = pd.read_sql_query("SELECT * FROM quiz_sessions ORDER BY date_studied DESC", conn)
        conn.close()
        if not qdf.empty:
            m1, m2, m3 = st.columns(3)
            with m1: st.metric("Total Sessions", len(qdf))
            with m2: st.metric("Retention Tests Done", int(qdf["delayed_quiz_done"].sum()))
            with m3:
                avg_r = qdf[qdf["delayed_quiz_done"] == 1]["retention_rate"].mean()
                st.metric("Overall Avg Retention", f"{avg_r:.1f}%" if not pd.isna(avg_r) else "—")
            st.dataframe(qdf, use_container_width=True)
            st.download_button("Download CSV", qdf.to_csv(index=False).encode(),
                               f"quiz_sessions_{date.today()}.csv", "text/csv")
        else:
            st.info("No quiz session data yet.")

    with tab3:
        conn     = sqlite3.connect(DB_PATH)
        all_qs   = pd.read_sql_query("SELECT * FROM quiz_sessions ORDER BY date_studied", conn)
        users_df = pd.read_sql_query("SELECT name,email,course,university,created_at FROM users", conn)
        sl_df    = pd.read_sql_query("SELECT * FROM study_logs", conn)
        conn.close()

        completed = all_qs[all_qs["delayed_quiz_done"] == 1].copy() if not all_qs.empty else pd.DataFrame()

        # ── KPI row ───────────────────────────────────────────────────────────
        st.markdown("#### Research Overview")
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        with m1: st.metric("Registered",      len(users_df))
        with m2: st.metric("Active Students",  all_qs["student_email"].nunique() if not all_qs.empty else 0)
        with m3: st.metric("Total Sessions",   len(all_qs))
        with m4: st.metric("Retention Tests",  len(completed))
        with m5:
            avg_r = completed["retention_rate"].mean() if not completed.empty else None
            st.metric("Avg Retention", f"{avg_r:.1f}%" if avg_r is not None else "—")
        with m6:
            comp_rate = (len(completed)/len(all_qs)*100) if len(all_qs) else 0
            st.metric("Completion Rate", f"{comp_rate:.0f}%")

        # ── Engagement table ──────────────────────────────────────────────────
        if not all_qs.empty:
            st.divider()
            st.markdown("#### Sessions per Student")
            sess_tbl = all_qs.groupby("student_name").agg(
                Total=("id","count"),
                Structured=("mode",   lambda x: (x=="structured").sum()),
                Unstructured=("mode", lambda x: (x=="unstructured").sum()),
                Avg_Immediate=("immediate_score", lambda x: round(x.mean(),2)),
                Retention_Done=("delayed_quiz_done","sum"),
            ).reset_index()
            sess_tbl.columns = ["Student","Total","Structured","Unstructured","Avg Immediate","Retention Done"]
            st.dataframe(sess_tbl, use_container_width=True, hide_index=True)

        # ── Study logs table ──────────────────────────────────────────────────
        if not sl_df.empty:
            def _ps(s):
                try: return float(str(s).split("/")[0].replace("—","0"))
                except: return 0.0
            sl_df["S1"] = sl_df["score_1"].apply(_ps)
            sl_df["S2"] = sl_df["score_2"].apply(_ps)
            sl_df["Δ"]  = (sl_df["S2"] - sl_df["S1"]).round(2)

            st.divider()
            st.markdown("#### Structured Mode — Score Improvement")
            imp_tbl = sl_df.groupby("name").agg(
                Sessions=("question","count"),
                Avg_Pre=("S1",  lambda x: round(x.mean(),2)),
                Avg_Post=("S2", lambda x: round(x.mean(),2)),
                Avg_Delta=("Δ", lambda x: round(x.mean(),2)),
            ).reset_index()
            imp_tbl.columns = ["Student","Sessions","Avg Pre-hints","Avg Post-hints","Avg Δ"]
            st.dataframe(imp_tbl, use_container_width=True, hide_index=True)

            with st.expander("Full study log detail"):
                st.dataframe(
                    sl_df[["name","email","question","score_1","score_2","final_grade","timestamp"]],
                    use_container_width=True, hide_index=True,
                )

        # ── Retention tables ──────────────────────────────────────────────────
        if not completed.empty:
            st.divider()
            st.markdown("#### Retention Analysis — 5-Day Delayed Quiz")

            mode_stats = completed.groupby("mode")["retention_rate"].agg(
                Mean="mean", Median="median", Std="std", Count="count"
            ).round(2).reset_index()
            mode_stats.columns = ["Mode","Mean %","Median %","Std Dev","n"]
            st.dataframe(mode_stats, use_container_width=True, hide_index=True)

            st.divider()
            st.markdown("#### Per-Student Retention Breakdown")
            stu_tbl = completed.groupby("student_name").agg(
                Sessions=("id","count"),
                Avg_Retention=("retention_rate", lambda x: round(x.mean(),1)),
                Avg_Immediate=("immediate_score", lambda x: round(x.mean(),2)),
                Avg_Delayed=("delayed_score",   lambda x: round(x.mean(),2)),
            ).reset_index()
            stu_tbl.columns = ["Student","Sessions","Avg Retention %","Avg Immediate","Avg Delayed"]
            st.dataframe(stu_tbl, use_container_width=True, hide_index=True)

            try:
                pivot = completed.pivot_table(
                    index="student_name", columns="mode",
                    values="retention_rate", aggfunc="mean",
                ).round(1).reset_index()
                pivot.columns.name = None
                pivot = pivot.rename(columns={"student_name":"Student"})
                st.markdown("**Structured vs Unstructured retention per student**")
                st.dataframe(pivot, use_container_width=True, hide_index=True)
            except Exception:
                pass
        else:
            st.info("Retention data appears after students complete 5-day delayed quizzes.")

        # ── downloads ─────────────────────────────────────────────────────────
        st.divider()
        dl1, dl2, dl3 = st.columns(3)
        with dl1:
            if not all_qs.empty:
                st.download_button("Download Quiz Sessions CSV",
                    all_qs.to_csv(index=False).encode(),
                    f"quiz_sessions_{date.today()}.csv", "text/csv")
        with dl2:
            if not sl_df.empty:
                st.download_button("Download Study Logs CSV",
                    sl_df.to_csv(index=False).encode(),
                    f"study_logs_{date.today()}.csv", "text/csv")
        with dl3:
            if not users_df.empty:
                st.download_button("Download Users CSV",
                    users_df.to_csv(index=False).encode(),
                    f"users_{date.today()}.csv", "text/csv")

    st.divider()
    if st.button("Back to Student View"):
        st.session_state.page = "auth"; st.rerun()

# ===========================================================================
# PAGE: FORGOT PASSWORD
# ===========================================================================
elif st.session_state.page == "forgot_password":
    st.markdown("""
    <div style="text-align:center;padding:1.5rem 0 1rem;">
        <div style="font-size:2.5rem;margin-bottom:0.5rem;">🔑</div>
        <h2 style="margin:0 0 0.4rem;">Reset Password</h2>
        <p style="color:#64748b;font-size:.95rem;margin:0;">
            Verify your identity using your registered email and date of birth.
        </p>
    </div>""", unsafe_allow_html=True)
    st.markdown("")

    if st.session_state.reset_verified_email is None:
        # ── Step 1: verify email + DOB ─────────────────────────────────────
        with st.container(border=True):
            st.markdown("#### Step 1 — Verify Your Identity")
            st.markdown("")
            fp_email = st.text_input("Registered Email Address", placeholder="you@university.de", key="fp_email")
            fp_dob   = st.date_input("Date of Birth", min_value=date(1980,1,1), key="fp_dob")
            st.markdown("")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Verify →", type="primary", use_container_width=True, key="fp_verify_btn"):
                    if fp_email:
                        name, err = verify_email_dob(fp_email.strip().lower(), str(fp_dob))
                        if err:
                            st.error(err)
                        else:
                            st.session_state.reset_verified_email = fp_email.strip().lower()
                            st.success(f"Identity verified. Set your new password below.")
                            st.rerun()
                    else:
                        st.warning("Enter your email address.")
            with c2:
                if st.button("Back to Login", use_container_width=True, key="fp_back1"):
                    st.session_state.page = "auth"; st.rerun()
    else:
        # ── Step 2: set new password ───────────────────────────────────────
        st.success(f"Verified: **{st.session_state.reset_verified_email}**")
        with st.container(border=True):
            st.markdown("#### Step 2 — Set New Password")
            st.markdown("")
            np1 = st.text_input("New Password",     type="password", key="np1",
                                 help="Minimum 6 characters.")
            np2 = st.text_input("Confirm Password", type="password", key="np2")
            st.markdown("")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Reset Password →", type="primary", use_container_width=True, key="fp_reset_btn"):
                    if not np1 or not np2:
                        st.warning("Fill in both fields.")
                    elif len(np1) < 6:
                        st.error("Password must be at least 6 characters.")
                    elif np1 != np2:
                        st.error("Passwords do not match.")
                    else:
                        reset_password(st.session_state.reset_verified_email, np1)
                        st.session_state.reset_verified_email = None
                        st.success("Password reset. You can now log in.")
                        st.session_state.page = "auth"
                        st.rerun()
            with c2:
                if st.button("Cancel", use_container_width=True, key="fp_back2"):
                    st.session_state.reset_verified_email = None
                    st.session_state.page = "auth"; st.rerun()

# ===========================================================================
# PAGE: AUTH — Login / Register
# ===========================================================================
elif st.session_state.page == "auth":
    st.markdown("""
    <div style="text-align:center;padding:2rem 0 1.5rem;">
        <div style="font-size:3rem;margin-bottom:0.5rem;">🎓</div>
        <h1 style="margin:0 0 0.4rem;">Teach It Back AI</h1>
        <p style="color:#64748b;font-size:1.05rem;margin:0;">
            A research tool measuring knowledge retention across learning modes
        </p>
    </div>""", unsafe_allow_html=True)
    st.divider()

    tab_login, tab_register = st.tabs(["Returning Student — Login", "New Student — Register"])

    with tab_login:
        st.markdown("")
        with st.container(border=True):
            st.markdown("#### Welcome back")
            st.caption("Log in with the email and password you registered with.")
            st.markdown("")
            l_email = st.text_input("Email Address", key="l_email", placeholder="you@university.de")
            l_pw    = st.text_input("Password", type="password", key="l_pw")
            st.markdown("")
            col_btn, col_fp = st.columns([3, 1])
            with col_btn:
                if st.button("Log In →", type="primary", use_container_width=True, key="login_btn"):
                    if l_email and l_pw:
                        user_info, err = login_user(l_email.strip().lower(), l_pw)
                        if err:
                            st.error(err)
                        else:
                            st.session_state.user_info = user_info
                            st.session_state.page = "mode_select"
                            st.rerun()
                    else:
                        st.warning("Enter email and password.")
            with col_fp:
                if st.button("Forgot Password?", use_container_width=True, key="fp_btn"):
                    st.session_state.reset_verified_email = None
                    st.session_state.page = "forgot_password"
                    st.rerun()

    with tab_register:
        st.markdown("")
        with st.container(border=True):
            st.markdown("#### Create your account")
            st.caption("Fill in once — use email + password to log back in next time.")
            st.markdown("")
            col1, col2 = st.columns(2, gap="large")
            with col1:
                r_name   = st.text_input("Full Name *",       placeholder="Jane Doe",          key="r_name")
                r_email  = st.text_input("Email Address *",   placeholder="you@university.de", key="r_email")
                r_pw     = st.text_input("Password *",        type="password",                 key="r_pw",
                                          help="Min 6 characters. Used to log back in.")
                r_mobile = st.text_input("Mobile Number",     placeholder="+49 …",             key="r_mobile")
            with col2:
                r_uni  = st.text_input("University", placeholder="SRH Fürth", key="r_uni")
                r_sem  = st.selectbox("Current Semester",
                                      ["1st","2nd","3rd","4th","Thesis Phase","Passout"], key="r_sem")
                r_dob  = st.date_input("Date of Birth", min_value=date(1980,1,1), key="r_dob")

            course_list = [
                "Artificial Intelligence","Applied Computer Science","Computer Science",
                "Business Analytics","Business Administration","Biotechnology",
                "Data Science","Digital Health","Medical Process Management",
                "Machine Learning","Mechanical Engineering","Mechatronics",
                "Civil Engineering","Electrical Engineering","Nursing Science",
                "International Business and Management","Physics","Chemistry","Medical","Other",
            ]
            r_course_sel = st.selectbox("Course of Study *", options=course_list, key="r_course")
            r_course     = r_course_sel
            if r_course_sel == "Other":
                r_course = st.text_input("Specify your course *", key="r_course_other")

            col_city, col_country = st.columns(2)
            with col_city:    r_city    = st.text_input("City",    placeholder="Nuremberg",   key="r_city")
            with col_country: r_country = st.selectbox("Country",
                ["Select…","Germany","India","UK","USA","France","Italy","Spain","Other"], key="r_country")
            st.markdown("")
            if st.button("Create Account & Continue →", type="primary",
                         use_container_width=True, key="register_btn"):
                if not (r_name and r_email and r_pw and r_course):
                    st.error("Please fill in all required fields (*).")
                elif len(r_pw) < 6:
                    st.error("Password must be at least 6 characters.")
                else:
                    ok, err = register_user(
                        r_name, r_email.strip().lower(), r_pw, r_uni, r_course,
                        r_sem, r_mobile, str(r_dob), f"{r_city}, {r_country}",
                    )
                    if ok:
                        st.session_state.user_info = {
                            "Name": r_name, "Email": r_email.strip().lower(),
                            "University": r_uni, "Course": r_course, "Semester": r_sem,
                            "Mobile": r_mobile, "DOB": str(r_dob),
                            "Location": f"{r_city}, {r_country}",
                        }
                        st.session_state.page = "mode_select"
                        st.rerun()
                    else:
                        st.error(err)

# ===========================================================================
# PAGE: MODE SELECT
# ===========================================================================
elif st.session_state.page == "mode_select":
    if not st.session_state.user_info:
        st.session_state.page = "auth"; st.rerun()

    email = st.session_state.user_info["Email"]
    name  = st.session_state.user_info["Name"]

    due = get_due_sessions(email)
    if not due.empty:
        with st.container(border=True):
            st.markdown(f"#### Retention quizzes ready — {len(due)} session(s)")
            st.caption("5 days have passed. Test your memory now.")
            for _, row in due.iterrows():
                c1, c2, c3 = st.columns([3, 2, 1])
                with c1: st.markdown(f"**{row['topic']}**")
                with c2: st.caption(f"{row['mode'].capitalize()} · {row['date_studied']}")
                with c3:
                    if st.button("Start Quiz", key=f"due_{row['id']}", type="primary"):
                        st.session_state.delayed_quiz_session = row.to_dict()
                        st.session_state.page = "delayed_quiz"; st.rerun()
        st.markdown("")

    st.markdown(f"## Welcome back, {name.split()[0]}!")
    st.markdown("Choose how you want to study today. Both modes end with a quiz — repeated after **5 days** to measure retention.")
    st.markdown("")

    col_a, col_b = st.columns(2, gap="large")
    with col_a:
        with st.container(border=True):
            st.markdown("""
            <div style="background:linear-gradient(135deg,rgba(56,78,180,0.35),rgba(30,50,120,0.2));
                        border-radius:10px;padding:24px 20px 20px;margin-bottom:4px;">
                <p style="font-size:2rem;margin:0 0 10px;">🏗️</p>
                <h3 style="color:#c7d2fe;margin:0 0 10px;font-size:1.25rem;">Structured Learning</h3>
                <p style="color:#94a3b8;margin:0 0 14px;font-size:0.9rem;">
                    Step-by-step AI-guided process with scaffolding and evaluation.</p>
                <ul style="color:#cbd5e1;margin:0;padding-left:18px;font-size:0.88rem;line-height:1.9;">
                    <li>Write your initial knowledge</li>
                    <li>Receive AI conceptual hints</li>
                    <li>Write a refined answer</li>
                    <li>Explain it simply (ELI5)</li>
                    <li>Get an AI academic grade</li>
                </ul>
            </div>""", unsafe_allow_html=True)
            st.markdown("")
            if st.button("Start Structured Learning →", key="btn_structured",
                         use_container_width=True, type="primary"):
                st.session_state.mode = "structured"; st.session_state.step = 1
                st.session_state.study_session = {}
                if "final_report" in st.session_state: del st.session_state["final_report"]
                st.session_state.page = "ai_tool"; st.rerun()

    with col_b:
        with st.container(border=True):
            st.markdown("""
            <div style="background:linear-gradient(135deg,rgba(20,80,40,0.4),rgba(15,60,30,0.2));
                        border-radius:10px;padding:24px 20px 20px;margin-bottom:4px;">
                <p style="font-size:2rem;margin:0 0 10px;">💬</p>
                <h3 style="color:#bbf7d0;margin:0 0 10px;font-size:1.25rem;">Unstructured Learning</h3>
                <p style="color:#94a3b8;margin:0 0 14px;font-size:0.9rem;">
                    Free-form AI chat — learn entirely your own way.</p>
                <ul style="color:#cbd5e1;margin:0;padding-left:18px;font-size:0.88rem;line-height:1.9;">
                    <li>Chat freely with an AI tutor</li>
                    <li>Ask anything, get full answers</li>
                    <li>No enforced steps or limits</li>
                    <li>Stop whenever you feel ready</li>
                </ul>
            </div>""", unsafe_allow_html=True)
            st.markdown("")
            if st.button("Start Unstructured Learning →", key="btn_unstructured",
                         use_container_width=True):
                st.session_state.mode = "unstructured"
                st.session_state.chat_history = []; st.session_state.chat_topic = ""
                st.session_state.page = "unstructured_chat"; st.rerun()

    st.markdown("")
    st.markdown("""<p style="text-align:center;color:#475569;font-size:0.82rem;">
        Both modes are part of a master's thesis research study on knowledge retention.<br>
        All data is used only for academic purposes.</p>""", unsafe_allow_html=True)

# ===========================================================================
# PAGE: AI TOOL — Structured Learning
# ===========================================================================
elif st.session_state.page == "ai_tool":
    if not st.session_state.user_info:
        st.session_state.page = "auth"; st.rerun()

    if st.session_state.step > 1 and "question" not in st.session_state.study_session:
        st.warning("Session data lost. Please restart.")
        if st.button("Restart"): st.session_state.step = 1; st.rerun()
        st.stop()

    st.markdown("## Structured Learning")
    step_labels = ["Topic","First Attempt","AI Hints","Refined Answer","ELI5 + Evaluation"]
    st.caption(f"Step {st.session_state.step} of 5 — {step_labels[st.session_state.step - 1]}")
    st.progress(st.session_state.step / 5)
    st.markdown("")

    def _topic_chip():
        st.markdown(
            f"""<div style="background:rgba(99,102,241,0.08);border:1px solid rgba(99,102,241,0.2);
                border-radius:10px;padding:12px 18px;margin-bottom:1rem;">
                <span style="color:#a5b4fc;font-size:.8rem;font-weight:600;text-transform:uppercase;
                             letter-spacing:.08em;">Topic</span><br>
                <span style="color:#e2e8f0;">{st.session_state.study_session['question']}</span>
            </div>""", unsafe_allow_html=True)

    if st.session_state.step == 1:
        with st.container(border=True):
            st.markdown("#### What topic are you studying today?")
            q = st.text_area("", placeholder="e.g. Explain how a Transformer model works.",
                             label_visibility="collapsed", height=100)
            st.markdown("")
            if st.button("Continue →", type="primary", use_container_width=True) and q:
                st.session_state.study_session["question"] = q
                st.session_state.step = 2; st.rerun()

    elif st.session_state.step == 2:
        _topic_chip()
        with st.container(border=True):
            st.markdown("#### What do you already know about this?")
            st.caption("Don't worry about being perfect — write whatever you currently understand.")
            ans1 = st.text_area("", placeholder="Explain it in your own words…",
                                label_visibility="collapsed", height=180)
            st.markdown("")
            if st.button("Unlock AI Guidance →", type="primary", use_container_width=True):
                if ans1: st.session_state.study_session["attempt1"] = ans1; st.session_state.step = 3; st.rerun()
                else: st.warning("Please write something first.")

    elif st.session_state.step == 3:
        _topic_chip()
        st.markdown("""<div style="background:rgba(168,85,247,0.08);border-left:3px solid #a855f7;
                        border-radius:0 10px 10px 0;padding:12px 18px;margin-bottom:1rem;">
            <span style="color:#d8b4fe;font-size:.8rem;font-weight:600;text-transform:uppercase;
                         letter-spacing:.08em;">AI Conceptual Guidance</span>
        </div>""", unsafe_allow_html=True)
        if "hints" not in st.session_state.study_session:
            full_hints = st.write_stream(stream_hints(
                st.session_state.study_session["question"],
                st.session_state.study_session["attempt1"],
            ))
            st.session_state.study_session["hints"] = full_hints
        else:
            st.markdown(st.session_state.study_session["hints"])
        st.markdown("")
        if st.button("I've studied the hints — write Attempt 2 →", type="primary", use_container_width=True):
            st.session_state.step = 4; st.rerun()

    elif st.session_state.step == 4:
        _topic_chip()
        with st.container(border=True):
            st.markdown("#### Now write a refined answer")
            st.caption("Use what you learned from the AI hints.")
            ans2 = st.text_area("", placeholder="A more detailed and accurate explanation…",
                                label_visibility="collapsed", height=180)
            st.markdown("")
            if st.button("Proceed to Final Step →", type="primary", use_container_width=True):
                if ans2: st.session_state.study_session["attempt2"] = ans2; st.session_state.step = 5; st.rerun()
                else: st.warning("Please write your improved answer.")

    elif st.session_state.step == 5:
        if "final_report" not in st.session_state:
            with st.container(border=True):
                st.markdown("#### Teach it like I'm 5 (ELI5)")
                st.caption("Explain this concept to a complete beginner. Simple language, no jargon.")
                teach = st.text_area("", placeholder="The simplest possible explanation…",
                                     label_visibility="collapsed", height=180)
                st.markdown("")
                if st.button("Submit & Generate Report →", type="primary", use_container_width=True):
                    if teach:
                        st.session_state.study_session["teach_back"] = teach
                        st.markdown("---")
                        st.markdown("##### Professor AI — Evaluating your journey…")
                        try:
                            full_res = st.write_stream(stream_evaluation(
                                st.session_state.study_session["question"],
                                st.session_state.study_session["attempt1"],
                                st.session_state.study_session["attempt2"], teach,
                            ))
                            st.session_state.final_report  = full_res
                            st.session_state.ai_score1     = extract_score("SCORE1", full_res)
                            st.session_state.ai_score2     = extract_score("SCORE2", full_res)
                            st.session_state.display_score = extract_score("FINAL",  full_res)
                            conn = sqlite3.connect(DB_PATH)
                            conn.execute(
                                '''INSERT INTO study_logs
                                   (timestamp,name,email,university,course,semester,
                                    question,attempt_1,attempt_2,teach_back,ai_feedback,
                                    score_1,score_2,final_grade) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                                (pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                                 st.session_state.user_info["Name"],
                                 st.session_state.user_info["Email"],
                                 st.session_state.user_info["University"],
                                 st.session_state.user_info["Course"],
                                 st.session_state.user_info["Semester"],
                                 st.session_state.study_session["question"],
                                 st.session_state.study_session["attempt1"],
                                 st.session_state.study_session["attempt2"],
                                 teach, full_res,
                                 st.session_state.ai_score1,
                                 st.session_state.ai_score2,
                                 st.session_state.display_score),
                            )
                            conn.commit(); conn.close(); st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")
                    else:
                        st.warning("Please provide your explanation.")
        else:
            st.balloons()
            st.markdown("""<div style="text-align:center;padding:1.2rem 0 1.8rem;">
                <h2 style="margin:0;color:#4ade80;">Learning Session Complete</h2>
                <p style="color:#64748b;margin:6px 0 0;">Here's your academic analysis</p>
            </div>""", unsafe_allow_html=True)
            try:
                s1 = float(st.session_state.ai_score1.replace("—","0").split("/")[0])
                s2 = float(st.session_state.ai_score2.replace("—","0").split("/")[0])
                diff = round(s2 - s1, 1)
                delta_val = f"{'+' if diff >= 0 else ''}{diff} pts"
            except Exception:
                delta_val = None
            col_a, col_b, col_c = st.columns(3)
            with col_a: st.metric("Initial Score",  st.session_state.ai_score1)
            with col_b: st.metric("Refined Score",  st.session_state.ai_score2, delta=delta_val)
            with col_c: st.metric("Final Grade",    st.session_state.display_score)
            st.markdown("")
            with st.expander("Content Evolution — Attempt 1 vs 2"):
                c1, c2 = st.columns(2)
                with c1:
                    st.caption("Attempt 1 (Pre-hints)")
                    st.markdown(f"""<div style="background:rgba(255,255,255,0.04);border-radius:10px;
                                    padding:14px;color:#cbd5e1;font-size:.88rem;">
                                    {st.session_state.study_session['attempt1']}</div>""",
                                unsafe_allow_html=True)
                with c2:
                    st.caption("Attempt 2 (Post-hints)")
                    st.markdown(f"""<div style="background:rgba(255,255,255,0.04);border-radius:10px;
                                    padding:14px;color:#cbd5e1;font-size:.88rem;">
                                    {st.session_state.study_session['attempt2']}</div>""",
                                unsafe_allow_html=True)
            with st.expander("Professor's Detailed Rationale", expanded=True):
                report_text = st.session_state.final_report
                main_fb = report_text.split("RESOURCES:")[0] if "RESOURCES:" in report_text else report_text
                st.markdown(main_fb)
                if "RESOURCES:" in report_text:
                    st.divider(); st.caption("Suggested Study Materials")
                    st.markdown(report_text.split("RESOURCES:")[1])
            st.divider()
            st.markdown("#### Ready for the Knowledge Quiz?")
            st.caption("5 AI-generated questions on this topic. Same quiz again in 5 days measures retention.")
            st.markdown("")
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("Take Knowledge Quiz →", use_container_width=True, type="primary"):
                    st.session_state.quiz_topic = st.session_state.study_session["question"]
                    st.session_state.quiz_mode  = "structured"
                    st.session_state.quiz_questions = []; st.session_state.quiz_answers = {}
                    st.session_state.page = "immediate_quiz"; st.rerun()
            with c2:
                if st.button("Study Another Topic", use_container_width=True):
                    st.session_state.step = 1; st.session_state.study_session = {}
                    del st.session_state["final_report"]
                    st.session_state.page = "mode_select"; st.rerun()
            with c3:
                if st.button("Logout", use_container_width=True):
                    for _k in list(st.session_state.keys()): del st.session_state[_k]
                    st.rerun()

# ===========================================================================
# PAGE: UNSTRUCTURED CHAT
# ===========================================================================
elif st.session_state.page == "unstructured_chat":
    if not st.session_state.user_info:
        st.session_state.page = "auth"; st.rerun()

    if not st.session_state.chat_topic:
        st.markdown("## Free Learning Chat")
        st.markdown("Chat directly with an AI tutor — no steps, no restrictions, full answers.")
        st.markdown("")
        with st.container(border=True):
            st.markdown("#### What do you want to study?")
            topic_input = st.text_input("", placeholder="e.g. How neural networks learn",
                                        label_visibility="collapsed")
            st.markdown("")
            if st.button("Start Chatting →", type="primary", use_container_width=True) and topic_input:
                st.session_state.chat_topic = topic_input; st.rerun()
    else:
        col_title, col_done = st.columns([5, 1])
        with col_title:
            st.markdown(
                f"""<div style="background:rgba(34,197,94,0.1);border:1px solid rgba(34,197,94,0.25);
                    border-radius:10px;padding:10px 16px;width:100%;">
                    <span style="color:#86efac;font-size:.78rem;font-weight:600;text-transform:uppercase;
                                 letter-spacing:.06em;">Studying</span><br>
                    <span style="color:#e2e8f0;font-size:1rem;font-weight:500;">{st.session_state.chat_topic}</span>
                </div>""", unsafe_allow_html=True)
        with col_done:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Done →", type="primary", use_container_width=True):
                if not st.session_state.chat_history:
                    st.warning("Have at least one exchange before finishing.")
                else:
                    st.session_state.quiz_topic     = st.session_state.chat_topic
                    st.session_state.quiz_mode      = "unstructured"
                    st.session_state.quiz_questions = []; st.session_state.quiz_answers = {}
                    st.session_state.page = "immediate_quiz"; st.rerun()
        st.markdown("")
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        user_msg = st.chat_input("Ask anything about this topic…")
        if user_msg:
            st.session_state.chat_history.append({"role": "user", "content": user_msg})
            with st.chat_message("user"):
                st.markdown(user_msg)
            with st.chat_message("assistant"):
                try:
                    reply = st.write_stream(stream_chat(st.session_state.chat_topic, st.session_state.chat_history))
                except Exception as e:
                    reply = f"Error: {e}"
                    st.error(reply)
            st.session_state.chat_history.append({"role": "assistant", "content": reply})
            st.rerun()

# ===========================================================================
# PAGE: IMMEDIATE QUIZ
# ===========================================================================
elif st.session_state.page == "immediate_quiz":
    if not st.session_state.user_info:
        st.session_state.page = "auth"; st.rerun()

    st.markdown("## Knowledge Quiz")
    st.markdown(
        f"""<div style="background:rgba(99,102,241,0.08);border:1px solid rgba(99,102,241,0.2);
            border-radius:10px;padding:12px 18px;margin-bottom:1.2rem;">
            <span style="color:#a5b4fc;font-size:.8rem;font-weight:600;text-transform:uppercase;
                         letter-spacing:.08em;">Topic</span>
            <span style="color:#e2e8f0;font-size:.95rem;margin-left:12px;">{st.session_state.quiz_topic}</span>
            <span style="background:rgba(99,102,241,0.2);color:#a5b4fc;padding:3px 10px;
                         border-radius:20px;font-size:.8rem;font-weight:600;float:right;">
                {st.session_state.quiz_mode.capitalize()} Mode</span>
        </div>""", unsafe_allow_html=True)

    if not st.session_state.quiz_questions:
        with st.spinner("Generating quiz questions…"):
            qs = generate_quiz(st.session_state.quiz_topic)
        if qs is None:
            st.error("Failed to generate questions. Please retry.")
            if st.button("Retry"): st.rerun()
            st.stop()
        st.session_state.quiz_questions = qs; st.rerun()

    questions = st.session_state.quiz_questions
    with st.form("immediate_quiz_form"):
        for i, q in enumerate(questions):
            opts = q.get("options", [])
            with st.container(border=True):
                st.markdown(f"**Q{i+1}.** {q['question']}")
                st.markdown("")
                st.radio(label=f"q{i}", options=list(range(len(opts))),
                         format_func=lambda x, o=opts: o[x],
                         key=f"iq_ans_{i}", label_visibility="collapsed")
            st.markdown("")
        submitted = st.form_submit_button("Submit Answers →", type="primary", use_container_width=True)

    if submitted:
        answers = {i: st.session_state.get(f"iq_ans_{i}", 0) for i in range(len(questions))}
        score   = sum(1 for i, q in enumerate(questions) if answers.get(i) == q.get("correctIndex", -1))
        st.session_state.immediate_score = score
        st.session_state.quiz_answers   = answers
        due_date = date.today() + timedelta(days=5)
        save_quiz_session(
            email=st.session_state.user_info["Email"],
            name=st.session_state.user_info["Name"],
            topic=st.session_state.quiz_topic,
            mode=st.session_state.quiz_mode,
            questions_json=json.dumps(questions),
            immediate_score=score,
        )
        # best-effort email reminder
        send_reminder_email(
            st.session_state.user_info["Email"],
            st.session_state.user_info["Name"],
            st.session_state.quiz_topic, due_date,
        )
        st.session_state.page = "quiz_results"; st.rerun()

# ===========================================================================
# PAGE: QUIZ RESULTS
# ===========================================================================
elif st.session_state.page == "quiz_results":
    st.balloons()
    score = st.session_state.immediate_score
    total = len(st.session_state.quiz_questions)
    pct   = round((score / total) * 100) if total else 0
    grade = "Excellent" if pct >= 80 else "Good" if pct >= 60 else "Needs Work"
    gc    = "#4ade80" if pct >= 80 else "#facc15" if pct >= 60 else "#f87171"

    st.markdown(f"""<div style="text-align:center;padding:2rem 0 1.5rem;">
        <div style="font-size:3.5rem;font-weight:800;color:{gc};line-height:1;">{pct}%</div>
        <div style="color:#94a3b8;font-size:1rem;margin-top:6px;">{score} of {total} correct · {grade}</div>
    </div>""", unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    with col1: st.metric("Score",      f"{score}/{total}")
    with col2: st.metric("Percentage", f"{pct}%")
    with col3: st.metric("Grade",      grade)

    st.markdown("")
    st.markdown("#### Answer Review")
    for i, q in enumerate(st.session_state.quiz_questions):
        user_ans = st.session_state.quiz_answers.get(i, -1)
        correct  = q.get("correctIndex", 0)
        opts     = q.get("options", [])
        is_ok    = user_ans == correct
        with st.expander(f"{'✅' if is_ok else '❌'} Q{i+1}: {q['question']}"):
            if is_ok:
                st.success(f"Correct: {opts[correct] if 0 <= correct < len(opts) else '—'}")
            else:
                st.error(f"Your answer: {opts[user_ans] if 0 <= user_ans < len(opts) else '—'}")
                st.success(f"Correct answer: {opts[correct] if 0 <= correct < len(opts) else '—'}")

    due_date = date.today() + timedelta(days=5)
    st.markdown("")
    st.markdown(f"""<div style="background:rgba(99,102,241,0.08);border:1px solid rgba(99,102,241,0.2);
                    border-radius:12px;padding:18px 22px;">
        <div style="color:#a5b4fc;font-weight:600;margin-bottom:6px;">
            Retention Quiz unlocks on {due_date.strftime('%B %d, %Y')}</div>
        <div style="color:#64748b;font-size:.88rem;">
            Log back in on or after that date — you'll see a banner on the home page.</div>
    </div>""", unsafe_allow_html=True)
    st.markdown("")

    ics = generate_ics(st.session_state.user_info["Name"], st.session_state.quiz_topic, due_date)
    col_ics, _ = st.columns([2, 3])
    with col_ics:
        st.download_button("Add to Calendar (.ics)", data=ics.encode(),
                           file_name=f"retention_quiz_{due_date}.ics", mime="text/calendar")

    st.markdown("")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("View My Analytics", use_container_width=True, type="primary"):
            st.session_state.page = "results_dashboard"; st.rerun()
    with c2:
        if st.button("Study Another Topic", use_container_width=True):
            st.session_state.step = 1; st.session_state.study_session = {}
            st.session_state.chat_history = []; st.session_state.chat_topic = ""
            st.session_state.quiz_questions = []; st.session_state.quiz_answers = {}
            if "final_report" in st.session_state: del st.session_state["final_report"]
            st.session_state.page = "mode_select"; st.rerun()
    with c3:
        if st.button("Logout", use_container_width=True):
            for _k in list(st.session_state.keys()): del st.session_state[_k]
            st.rerun()

# ===========================================================================
# PAGE: DELAYED QUIZ
# ===========================================================================
elif st.session_state.page == "delayed_quiz":
    if not st.session_state.user_info:
        st.session_state.page = "auth"; st.rerun()

    session = st.session_state.delayed_quiz_session
    if not session:
        st.error("No delayed quiz session loaded.")
        if st.button("Back"): st.session_state.page = "mode_select"; st.rerun()
        st.stop()

    st.markdown("## Retention Quiz")
    st.markdown(
        f"""<div style="background:rgba(245,158,11,0.1);border:1px solid rgba(245,158,11,0.25);
            border-radius:10px;padding:14px 18px;margin-bottom:1.2rem;">
            <span style="color:#fcd34d;font-weight:600;">{session['topic']}</span>
            <span style="color:#64748b;font-size:.85rem;"> · {session['mode'].capitalize()}
            · Studied {session['date_studied']}</span><br>
            <span style="color:#94a3b8;font-size:.88rem;">
                Answer entirely from memory — no reviewing material beforehand.</span>
        </div>""", unsafe_allow_html=True)

    try:    questions = json.loads(session["questions_json"])
    except Exception:
        st.error("Could not load quiz questions.")
        if st.button("Back"): st.session_state.page = "mode_select"; st.rerun()
        st.stop()

    with st.form("delayed_quiz_form"):
        for i, q in enumerate(questions):
            opts = q.get("options", [])
            with st.container(border=True):
                st.markdown(f"**Q{i+1}.** {q['question']}")
                st.markdown("")
                st.radio(label=f"dq{i}", options=list(range(len(opts))),
                         format_func=lambda x, o=opts: o[x],
                         key=f"dq_ans_{i}", label_visibility="collapsed")
            st.markdown("")
        submitted = st.form_submit_button("Submit Retention Quiz →", type="primary", use_container_width=True)

    if submitted:
        d_ans   = {i: st.session_state.get(f"dq_ans_{i}", 0) for i in range(len(questions))}
        d_score = sum(1 for i, q in enumerate(questions) if d_ans.get(i) == q.get("correctIndex", -1))
        ret     = calculate_retention(session["immediate_score"], d_score)
        update_delayed_quiz(session["id"], d_score, ret)
        st.session_state.delayed_result = {
            "topic": session["topic"], "mode": session["mode"],
            "immediate_score": session["immediate_score"],
            "delayed_score": d_score, "total": len(questions),
            "retention": ret, "questions": questions, "answers": d_ans,
        }
        st.session_state.delayed_quiz_session = None
        st.session_state.page = "delayed_results"; st.rerun()

# ===========================================================================
# PAGE: DELAYED RESULTS
# ===========================================================================
elif st.session_state.page == "delayed_results":
    result = st.session_state.get("delayed_result")
    if not result:
        st.session_state.page = "mode_select"; st.rerun()

    st.balloons()
    rc = "#4ade80" if result["retention"] >= 70 else "#facc15" if result["retention"] >= 40 else "#f87171"
    st.markdown(f"""<div style="text-align:center;padding:1.8rem 0 1.5rem;">
        <div style="font-size:3.5rem;font-weight:800;color:{rc};line-height:1;">{result['retention']}%</div>
        <div style="color:#94a3b8;margin-top:8px;">Retention Rate</div>
        <div style="color:#64748b;font-size:.88rem;">
            {result['topic']} · {result['mode'].capitalize()} mode</div>
    </div>""", unsafe_allow_html=True)

    diff = result["delayed_score"] - result["immediate_score"]
    col1, col2, col3, col4 = st.columns(4)
    with col1: st.metric("Immediate", f"{result['immediate_score']}/{result['total']}")
    with col2: st.metric("Delayed",   f"{result['delayed_score']}/{result['total']}")
    with col3: st.metric("Change",    f"{'+' if diff >= 0 else ''}{diff} pts")
    with col4: st.metric("Retention", f"{result['retention']}%")

    st.markdown("")
    st.markdown("#### Answer Review")
    for i, q in enumerate(result["questions"]):
        user_ans = result["answers"].get(i, -1)
        correct  = q.get("correctIndex", 0)
        opts     = q.get("options", [])
        is_ok    = user_ans == correct
        with st.expander(f"{'✅' if is_ok else '❌'} Q{i+1}: {q['question']}"):
            if is_ok:
                st.success(f"Correct: {opts[correct] if 0 <= correct < len(opts) else '—'}")
            else:
                st.error(f"Your answer: {opts[user_ans] if 0 <= user_ans < len(opts) else '—'}")
                st.success(f"Correct: {opts[correct] if 0 <= correct < len(opts) else '—'}")

    st.markdown("")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("View Full Dashboard →", use_container_width=True, type="primary"):
            if "delayed_result" in st.session_state: del st.session_state["delayed_result"]
            st.session_state.page = "results_dashboard"; st.rerun()
    with c2:
        if st.button("Study New Topic", use_container_width=True):
            if "delayed_result" in st.session_state: del st.session_state["delayed_result"]
            st.session_state.page = "mode_select"; st.rerun()

# ===========================================================================
# PAGE: RESULTS DASHBOARD
# ===========================================================================
elif st.session_state.page == "results_dashboard":
    if not st.session_state.user_info:
        st.session_state.page = "auth"; st.rerun()

    email = st.session_state.user_info["Email"]
    name  = st.session_state.user_info["Name"]

    st.markdown(f"## {name}'s Learning Analytics")
    if st.button("Refresh", key="dash_refresh"): st.rerun()
    st.markdown("")

    df      = get_all_quiz_sessions(email)
    due_now = get_due_sessions(email)

    if df.empty:
        st.info("No quiz sessions yet. Complete a study session and quiz first.")
        if st.button("Start Learning →", type="primary"):
            st.session_state.page = "mode_select"; st.rerun()
    else:
        completed = df[df["delayed_quiz_done"] == 1].copy()
        pending   = df[df["delayed_quiz_done"] == 0]

        # ── top metrics ──────────────────────────────────────────────────────
        m1, m2, m3, m4, m5 = st.columns(5)
        with m1: st.metric("Total Sessions",       len(df))
        with m2: st.metric("Retention Tests Done", len(completed))
        with m3: st.metric("Pending Delayed Quiz", len(pending))
        with m4: st.metric("Due Now",              len(due_now))
        with m5:
            avg_ret = completed["retention_rate"].mean() if not completed.empty else None
            st.metric("Avg Retention", f"{avg_ret:.1f}%" if avg_ret is not None else "—")

        # ── due-now banner ────────────────────────────────────────────────────
        if not due_now.empty:
            st.markdown("")
            with st.container(border=True):
                st.markdown(f"#### {len(due_now)} Retention Quiz(zes) Ready Now")
                for _, row in due_now.iterrows():
                    c1, c2, c3 = st.columns([4, 2, 1])
                    with c1: st.markdown(f"**{row['topic']}**")
                    with c2: st.caption(f"{row['mode'].capitalize()} · {row['date_studied']}")
                    with c3:
                        if st.button("Take Quiz", key=f"dash_dq_{row['id']}", type="primary"):
                            st.session_state.delayed_quiz_session = row.to_dict()
                            st.session_state.page = "delayed_quiz"; st.rerun()

        if not completed.empty:
            st.divider()

            # ── chart row 1 ──────────────────────────────────────────────────
            col_a, col_b = st.columns(2, gap="large")

            with col_a:
                st.markdown("#### Retention by Mode")
                st.caption("Average retention % per learning mode")
                mode_stats = (
                    completed.groupby("mode")["retention_rate"]
                    .mean().round(1).reset_index()
                    .rename(columns={"mode": "Mode", "retention_rate": "Avg Retention %"})
                    .set_index("Mode")
                )
                st.bar_chart(mode_stats, color="#6366f1", height=260)

                for mode, color in [("structured","#a5b4fc"),("unstructured","#86efac")]:
                    subset = completed[completed["mode"] == mode]
                    if not subset.empty:
                        avg = subset["retention_rate"].mean()
                        st.markdown(
                            f"""<div style="display:inline-block;background:rgba(255,255,255,0.04);
                                border:1px solid rgba(255,255,255,0.08);border-radius:10px;
                                padding:10px 16px;margin:4px 6px 4px 0;">
                                <span style="color:{color};font-weight:600;font-size:.85rem;">{mode.capitalize()}</span>
                                <span style="color:#e2e8f0;font-size:1.3rem;font-weight:700;margin-left:8px;">{avg:.1f}%</span>
                                <span style="color:#64748b;font-size:.78rem;margin-left:6px;">{len(subset)} session(s)</span>
                            </div>""", unsafe_allow_html=True)

            with col_b:
                st.markdown("#### Immediate vs Delayed Score")
                st.caption("Score out of 5 — each topic")
                score_df = (
                    completed[["topic","immediate_score","delayed_score"]]
                    .rename(columns={"topic":"Topic","immediate_score":"Immediate","delayed_score":"Delayed"})
                    .set_index("Topic")
                )
                st.bar_chart(score_df, height=260, color=["#6366f1","#22c55e"])

            st.divider()

            # ── chart row 2 ──────────────────────────────────────────────────
            col_c, col_d = st.columns(2, gap="large")

            with col_c:
                st.markdown("#### Retention Over Time")
                st.caption("How retention trended across sessions (chronological)")
                timeline = (
                    completed.sort_values("date_studied")[["date_studied","retention_rate","mode"]]
                    .rename(columns={"date_studied":"Date","retention_rate":"Retention %"})
                    .set_index("Date")
                )
                st.line_chart(timeline[["Retention %"]], height=240, color="#a855f7")

            with col_d:
                st.markdown("#### Score Drop (Immediate → Delayed)")
                st.caption("Negative = forgetting; positive = recall improved")
                completed["Score Drop"] = completed["delayed_score"] - completed["immediate_score"]
                drop_df = (
                    completed[["topic","Score Drop"]]
                    .rename(columns={"topic":"Topic"})
                    .set_index("Topic")
                )
                st.bar_chart(drop_df, height=240, color="#f59e0b")

            # ── structured score improvement ─────────────────────────────────
            conn   = sqlite3.connect(DB_PATH)
            sl_df  = pd.read_sql_query(
                "SELECT question,score_1,score_2,final_grade FROM study_logs WHERE email=?",
                conn, params=(email,),
            )
            conn.close()

            if not sl_df.empty:
                st.divider()
                st.markdown("#### Structured Mode — Score Improvement per Topic")
                st.caption("Score 1 = pre-hints, Score 2 = post-hints")

                def _parse_score(s):
                    try: return float(str(s).split("/")[0])
                    except Exception: return 0.0

                sl_df["S1"] = sl_df["score_1"].apply(_parse_score)
                sl_df["S2"] = sl_df["score_2"].apply(_parse_score)
                sl_df["Improvement"] = sl_df["S2"] - sl_df["S1"]
                sl_display = sl_df.rename(columns={
                    "question":"Topic","score_1":"Score 1","score_2":"Score 2",
                    "final_grade":"Final","Improvement":"Δ Improvement"
                })[["Topic","Score 1","Score 2","Final","Δ Improvement"]]
                st.dataframe(sl_display, use_container_width=True, hide_index=True)

                imp_chart = sl_df.set_index("question")[["S1","S2"]].rename(
                    columns={"S1":"Pre-hints","S2":"Post-hints"}
                )
                st.bar_chart(imp_chart, height=220, color=["#64748b","#6366f1"])

        # ── all sessions table ────────────────────────────────────────────────
        st.divider()
        st.markdown("#### All Sessions")
        display = df[["topic","mode","date_studied","immediate_score",
                       "delayed_score","delayed_quiz_done","retention_rate"]].copy()
        display.columns = ["Topic","Mode","Date","Immediate","Delayed","Done","Retention %"]
        display["Done"]        = display["Done"].map({1: "✅ Done", 0: "⏳ Pending"})
        display["Delayed"]     = display["Delayed"].apply(lambda x: str(int(x)) if pd.notna(x) else "—")
        display["Retention %"] = display["Retention %"].apply(lambda x: f"{x:.1f}%" if pd.notna(x) else "—")
        st.dataframe(display, use_container_width=True, hide_index=True)

        st.markdown("")
        st.download_button(
            "Download My Session Data (CSV)",
            df.to_csv(index=False).encode(),
            f"sessions_{email}_{date.today()}.csv", "text/csv",
        )

    st.markdown("")
    nav1, nav2 = st.columns(2)
    with nav1:
        if st.button("Study New Topic →", use_container_width=True, type="primary"):
            st.session_state.page = "mode_select"; st.rerun()
    with nav2:
        if st.button("Logout", use_container_width=True):
            for _k in list(st.session_state.keys()): del st.session_state[_k]
            st.rerun()
