"""Wellspring — AI Intelligent Cognitive Alarm Platform (Streamlit App)."""

from contextlib import contextmanager
from datetime import datetime, time as dt_time, timezone
import os
import sys
import time

import pandas as pd
import streamlit as st

# Ensure repo root and backend/ are importable
_ROOT = os.path.dirname(os.path.abspath(__file__))
_BACKEND = os.path.join(_ROOT, "backend")
for _p in (_ROOT, _BACKEND):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Bridge Streamlit secrets into environment variables before loading backend modules
try:
    for _key in ("DATABASE_URL", "GEMINI_API_KEY", "SECRET_KEY"):
        if _key in st.secrets and not os.getenv(_key):
            os.environ[_key] = str(st.secrets[_key])
except Exception:
    pass

from backend.auth import hash_password, verify_password  # noqa: E402
from backend.challenge_generator import generate_cognitive_challenge  # noqa: E402
from backend.database import SessionLocal, init_db  # noqa: E402
from backend.models import (  # noqa: E402
    Achievement,
    Alarm,
    AlarmLog,
    ChallengeLog,
    HabitLog,
    User,
)

st.set_page_config(
    page_title="Wellspring — Cognitive Alarm Platform",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def _startup_db() -> bool:
    init_db()
    return True


_startup_db()


@contextmanager
def get_db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


CHALLENGE_TYPES = ["random", "math", "logic", "memory", "word", "pattern", "riddle", "quiz"]
DIFFICULTIES = ["beginner", "easy", "medium", "hard", "expert"]
REPEAT_PRESETS = ["Daily", "Mon-Fri", "Weekends", "Once"]
PAGE_BACKGROUNDS = {
    "Auth": "https://images.unsplash.com/photo-1768995872741-1c6f32676c83?auto=format&fit=crop&w=1600&q=80",
    "Dashboard": "https://images.unsplash.com/photo-1759513333352-d1ab38f47d15?auto=format&fit=crop&w=1600&q=80",
    "Alarms": "https://images.unsplash.com/photo-1541480601022-2308c0f02487?auto=format&fit=crop&w=1600&q=80",
    "Cognitive Challenge": "https://images.unsplash.com/photo-1507238691740-187a5b1d37b8?auto=format&fit=crop&w=1600&q=80",
    "Morning Habits": "https://images.unsplash.com/photo-1498050108023-c5249f4df085?auto=format&fit=crop&w=1600&q=80",
    "Analytics & Achievements": "https://images.unsplash.com/photo-1749527834495-ff6be501afed?auto=format&fit=crop&w=1600&q=80",
}


def apply_page_background(page_name: str) -> None:
    """Apply a context-matched full-page photo background with a dark readability overlay."""
    bg_url = PAGE_BACKGROUNDS.get(page_name, PAGE_BACKGROUNDS["Dashboard"])
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: linear-gradient(rgba(11, 17, 32, 0.72), rgba(11, 17, 32, 0.84)), url("{bg_url}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}
        [data-testid="stHeader"] {{
            background: transparent;
        }}
        [data-testid="stSidebar"] {{
            background: rgba(11, 17, 32, 0.88);
            backdrop-filter: blur(10px);
        }}
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stForm"],
        [data-testid="stMetric"] {{
            background: rgba(15, 23, 42, 0.76);
            backdrop-filter: blur(8px);
            border-radius: 12px;
        }}
        [data-testid="stMetric"] {{
            padding: 0.75rem 1rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
ACHIEVEMENT_DEFS = [
    ("first_solve", "First Awakening", "Complete your first cognitive challenge.", "", 1),
    ("five_solves", "Sharp Mind", "Complete 5 cognitive challenges.", "", 5),
    ("fast_solver", "Lightning Reflex", "Solve a challenge in under 10 seconds.", "", 1),
    ("high_scorer", "Century Club", "Score 90+ on a cognitive challenge.", "", 1),
]


def _set_logged_in_user(user: User) -> None:
    st.session_state["user_id"] = user.id
    st.session_state["user_name"] = user.full_name
    st.session_state["user_email"] = user.email
    st.session_state["user_role"] = user.role


def _logout() -> None:
    for key in ("user_id", "user_name", "user_email", "user_role", "active_challenge", "challenge_start_ts", "challenge_alarm_id", "last_result"):
        st.session_state.pop(key, None)


def _unlock_achievements(db, user_id: int, solved_count: int, elapsed: float, score: int, success: bool) -> list[str]:
    if not success:
        return []
    existing = {a.badge_key for a in db.query(Achievement).filter(Achievement.user_id == user_id, Achievement.unlocked.is_(True)).all()}
    newly_unlocked = []
    checks = {
        "first_solve": solved_count >= 1,
        "five_solves": solved_count >= 5,
        "fast_solver": elapsed < 10.0,
        "high_scorer": score >= 90,
    }
    for key, title, desc, icon, _ in ACHIEVEMENT_DEFS:
        if checks.get(key) and key not in existing:
            db.add(
                Achievement(
                    user_id=user_id,
                    badge_key=key,
                    title=title,
                    description=desc,
                    icon=icon,
                    unlocked=True,
                    unlocked_at=datetime.now(timezone.utc),
                )
            )
            newly_unlocked.append(title)
    if newly_unlocked:
        db.commit()
    return newly_unlocked


def render_auth_page() -> None:
    st.title("Wellspring — Cognitive Alarm Platform")
    st.caption("Wake up sharper with AI-powered cognitive challenges, smart alarms, and habit tracking.")

    col_left, col_right = st.columns([1.2, 1], gap="large")
    with col_left:
        tab_login, tab_register = st.tabs(["Sign In", "Create Account"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="you@example.com")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
            if submitted:
                if not email or not password:
                    st.error("Please enter both email and password.")
                else:
                    with get_db_session() as db:
                        user = db.query(User).filter(User.email == email.strip().lower()).first()
                        if not user or not user.password_hash or not verify_password(password, user.password_hash):
                            st.error("Invalid email or password.")
                        else:
                            _set_logged_in_user(user)
                            st.rerun()

        with tab_register:
            with st.form("register_form"):
                full_name = st.text_input("Full Name", placeholder="Raghunath")
                reg_email = st.text_input("Email", placeholder="you@example.com")
                reg_password = st.text_input("Password", type="password")
                reg_submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)
            if reg_submitted:
                if not full_name or not reg_email or not reg_password:
                    st.error("All fields are required.")
                elif len(reg_password) < 6:
                    st.error("Password must be at least 6 characters.")
                else:
                    normalized_email = reg_email.strip().lower()
                    with get_db_session() as db:
                        if db.query(User).filter(User.email == normalized_email).first():
                            st.error("An account with this email already exists.")
                        else:
                            user = User(
                                full_name=full_name.strip(),
                                email=normalized_email,
                                password_hash=hash_password(reg_password),
                                role="user",
                                provider="local",
                            )
                            db.add(user)
                            db.commit()
                            db.refresh(user)
                            _set_logged_in_user(user)
                            st.rerun()

    with col_right:
        st.subheader("Quick Demo Access")
        st.write("Want to explore immediately without registering? Launch a demo session with sample data.")
        if st.button("Enter Demo Mode", use_container_width=True):
            with get_db_session() as db:
                demo_email = "demo@wellspring.app"
                user = db.query(User).filter(User.email == demo_email).first()
                if not user:
                    user = User(
                        full_name="Demo User",
                        email=demo_email,
                        password_hash=hash_password("demo1234"),
                        role="user",
                        provider="local",
                    )
                    db.add(user)
                    db.commit()
                    db.refresh(user)
                    db.add(
                        Alarm(
                            user_id=user.id,
                            title="Morning Focus",
                            alarm_time=dt_time(6, 30),
                            repeat_days="Mon-Fri",
                            difficulty_level="medium",
                            challenge="math",
                        )
                    )
                    db.commit()
                _set_logged_in_user(user)
                st.rerun()


def render_dashboard(user_id: int) -> None:
    st.header("Dashboard")
    with get_db_session() as db:
        alarms = db.query(Alarm).filter(Alarm.user_id == user_id).order_by(Alarm.alarm_time).all()
        logs = db.query(ChallengeLog).filter(ChallengeLog.user_id == user_id).order_by(ChallengeLog.created_at.desc()).all()
        today = datetime.now(timezone.utc).date()
        habits = db.query(HabitLog).filter(HabitLog.user_id == user_id).all()
        habits_done_today = sum(1 for h in habits if h.completed and h.log_date and h.log_date.date() == today)

    active_alarms = sum(1 for a in alarms if a.is_active)
    total_challenges = len(logs)
    solved_challenges = sum(1 for l in logs if l.success)
    accuracy = round((solved_challenges / total_challenges) * 100, 1) if total_challenges else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Active Alarms", active_alarms, f"{len(alarms)} total")
    m2.metric("Challenges Solved", solved_challenges, f"{total_challenges} attempts")
    m3.metric("Accuracy", f"{accuracy}%")
    m4.metric("Habits Done Today", habits_done_today)

    st.divider()
    c_left, c_right = st.columns([1.1, 1], gap="large")

    with c_left:
        st.subheader("Your Alarms")
        if not alarms:
            st.info("No alarms yet. Create one in the **Alarms** tab.")
        else:
            for alarm in alarms:
                status_label = "[Active]" if alarm.is_active else "[Inactive]"
                with st.container(border=True):
                    top_a, top_b = st.columns([3, 1])
                    top_a.markdown(f"**{status_label} {alarm.title}** — `{alarm.alarm_time.strftime('%H:%M')}` ({alarm.repeat_days})")
                    top_a.caption(f"Challenge: `{alarm.challenge}` · Difficulty: `{alarm.difficulty_level}`")
                    if top_b.button("Wake Test", key=f"dash_wake_{alarm.id}", use_container_width=True):
                        st.session_state["active_challenge"] = generate_cognitive_challenge(alarm.challenge, alarm.difficulty_level)
                        st.session_state["challenge_start_ts"] = time.time()
                        st.session_state["challenge_alarm_id"] = alarm.id
                        st.session_state["nav_page"] = "Cognitive Challenge"
                        st.rerun()

    with c_right:
        st.subheader("Recent Challenge Activity")
        if not logs:
            st.info("No challenges completed yet. Try **Cognitive Challenge** to test yourself!")
        else:
            rows = [
                {
                    "Type": l.challenge_type,
                    "Difficulty": l.difficulty,
                    "Result": "Pass" if l.success else "Fail",
                    "Score": l.score,
                    "Time (s)": round(l.time_taken_seconds, 1),
                }
                for l in logs[:8]
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_alarms(user_id: int) -> None:
    st.header("Smart Alarms")

    with st.expander("Create New Alarm", expanded=False):
        with st.form("create_alarm_form"):
            c1, c2 = st.columns(2)
            title = c1.text_input("Alarm Title", value="Morning Wake-Up")
            alarm_time = c2.time_input("Time", value=dt_time(7, 0))
            c3, c4, c5 = st.columns(3)
            repeat_days = c3.selectbox("Repeat", REPEAT_PRESETS)
            challenge = c4.selectbox("Challenge Type", CHALLENGE_TYPES, index=1)
            difficulty = c5.selectbox("Difficulty", DIFFICULTIES, index=2)
            c6, c7 = st.columns(2)
            snooze_enabled = c6.checkbox("Allow Snooze", value=True)
            snooze_duration = c7.number_input("Snooze Duration (min)", min_value=1, max_value=30, value=5)
            create_btn = st.form_submit_button("Save Alarm", type="primary")

        if create_btn:
            with get_db_session() as db:
                db.add(
                    Alarm(
                        user_id=user_id,
                        title=title.strip() or "My Alarm",
                        alarm_time=alarm_time,
                        repeat_days=repeat_days,
                        challenge=challenge,
                        difficulty_level=difficulty,
                        snooze_enabled=snooze_enabled,
                        snooze_duration=int(snooze_duration),
                    )
                )
                db.commit()
            st.success("Alarm created!")
            st.rerun()

    with get_db_session() as db:
        alarms = db.query(Alarm).filter(Alarm.user_id == user_id).order_by(Alarm.alarm_time).all()

    if not alarms:
        st.info("You don't have any alarms yet. Open **Create New Alarm** above to add one.")
        return

    for alarm in alarms:
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([3, 1.2, 1.2, 1])
            col1.markdown(f"### {alarm.alarm_time.strftime('%H:%M')} — {alarm.title}")
            col1.caption(
                f"Repeat: `{alarm.repeat_days}` · Challenge: `{alarm.challenge}` "
                f"(`{alarm.difficulty_level}`) · Snooze: {'On' if alarm.snooze_enabled else 'Off'}"
            )

            toggle_label = "Disable" if alarm.is_active else "Enable"
            if col2.button(toggle_label, key=f"toggle_{alarm.id}", use_container_width=True):
                with get_db_session() as db:
                    db_alarm = db.query(Alarm).filter(Alarm.id == alarm.id, Alarm.user_id == user_id).first()
                    if db_alarm:
                        db_alarm.is_active = not db_alarm.is_active
                        db.commit()
                st.rerun()

            if col3.button("Solve Challenge", key=f"solve_{alarm.id}", type="primary", use_container_width=True):
                st.session_state["active_challenge"] = generate_cognitive_challenge(alarm.challenge, alarm.difficulty_level)
                st.session_state["challenge_start_ts"] = time.time()
                st.session_state["challenge_alarm_id"] = alarm.id
                st.session_state["nav_page"] = "Cognitive Challenge"
                st.rerun()

            if col4.button("Delete", key=f"del_{alarm.id}", use_container_width=True):
                with get_db_session() as db:
                    db_alarm = db.query(Alarm).filter(Alarm.id == alarm.id, Alarm.user_id == user_id).first()
                    if db_alarm:
                        db.delete(db_alarm)
                        db.commit()
                st.rerun()


def render_challenge(user_id: int) -> None:
    st.header("Cognitive Challenge")

    c1, c2, c3 = st.columns([1.5, 1.5, 1])
    selected_type = c1.selectbox("Challenge Type", CHALLENGE_TYPES, index=0)
    selected_diff = c2.selectbox("Difficulty", DIFFICULTIES, index=2)
    c3.write("")
    if c3.button("Generate New Challenge", type="primary", use_container_width=True):
        st.session_state["active_challenge"] = generate_cognitive_challenge(selected_type, selected_diff)
        st.session_state["challenge_start_ts"] = time.time()
        st.session_state["challenge_alarm_id"] = None
        st.session_state.pop("last_result", None)
        st.rerun()

    if "last_result" in st.session_state:
        res = st.session_state["last_result"]
        if res["success"]:
            st.success(f"Correct! Score: **{res['score']}** · Time: **{res['elapsed']:.1f}s**")
            if res["unlocked"]:
                st.balloons()
                st.info("Unlocked achievements: " + ", ".join(res["unlocked"]))
        else:
            st.error(f"Incorrect. The correct answer was: **{res['correct_answer']}**")

    challenge = st.session_state.get("active_challenge")
    if not challenge:
        st.info("Click **Generate New Challenge** (or trigger **Solve Challenge** from an alarm) to begin.")
        return

    with st.container(border=True):
        st.subheader(f"{challenge.title} ({challenge.difficulty.title()})")
        st.caption(challenge.instructions)
        st.markdown(f"#### {challenge.question}")
        if challenge.hint:
            with st.expander("Need a hint?"):
                st.write(challenge.hint)

        with st.form("challenge_answer_form"):
            if challenge.options:
                user_answer = st.radio("Choose your answer:", challenge.options)
            else:
                user_answer = st.text_input("Your Answer:")
            wakefulness = st.slider("How awake do you feel? (1 = sleepy, 5 = fully alert)", 1, 5, 4)
            submit_ans = st.form_submit_button("Submit Answer", type="primary")

        if submit_ans:
            elapsed = max(0.1, time.time() - st.session_state.get("challenge_start_ts", time.time()))
            expected = str(challenge.answer_key).strip().lower()
            actual = str(user_answer or "").strip().lower()
            is_correct = actual == expected

            diff_base = {"beginner": 60, "easy": 75, "medium": 85, "hard": 95, "expert": 100}.get(challenge.difficulty, 80)
            speed_bonus = max(0, int(15 - elapsed / 3))
            score = min(100, diff_base + speed_bonus) if is_correct else 0

            with get_db_session() as db:
                db.add(
                    ChallengeLog(
                        user_id=user_id,
                        alarm_id=st.session_state.get("challenge_alarm_id"),
                        challenge_type=challenge.type,
                        difficulty=challenge.difficulty,
                        success=is_correct,
                        score=score,
                        time_taken_seconds=elapsed,
                        wakefulness_score=wakefulness,
                    )
                )
                if st.session_state.get("challenge_alarm_id"):
                    db.add(
                        AlarmLog(
                            alarm_id=st.session_state["challenge_alarm_id"],
                            user_id=user_id,
                            status="on_time" if is_correct else "delayed",
                            delay_seconds=int(elapsed),
                            puzzle_solved=is_correct,
                        )
                    )
                db.commit()
                solved_count = db.query(ChallengeLog).filter(ChallengeLog.user_id == user_id, ChallengeLog.success.is_(True)).count()
                unlocked = _unlock_achievements(db, user_id, solved_count, elapsed, score, is_correct)

            st.session_state["last_result"] = {
                "success": is_correct,
                "score": score,
                "elapsed": elapsed,
                "correct_answer": challenge.answer_key,
                "unlocked": unlocked,
            }
            st.session_state.pop("active_challenge", None)
            st.rerun()


def render_habits(user_id: int) -> None:
    st.header("Morning Habits")
    with st.form("add_habit_form"):
        c1, c2 = st.columns([3, 1])
        habit_name = c1.text_input("New Habit", placeholder="Drink 500ml water after waking up")
        add_btn = c2.form_submit_button("Add Habit", type="primary", use_container_width=True)

    if add_btn and habit_name.strip():
        with get_db_session() as db:
            db.add(HabitLog(user_id=user_id, habit_name=habit_name.strip(), completed=False))
            db.commit()
        st.rerun()

    with get_db_session() as db:
        habits = db.query(HabitLog).filter(HabitLog.user_id == user_id).order_by(HabitLog.id.desc()).all()

    if not habits:
        st.info("No habits added yet. Add a morning habit above to start tracking.")
        return

    for habit in habits:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.2, 1])
            status_tag = "[Done]" if habit.completed else "[Todo]"
            c1.markdown(f"**{status_tag} {habit.habit_name}**")
            btn_text = "Undo" if habit.completed else "Complete"
            if c2.button(btn_text, key=f"hab_toggle_{habit.id}", use_container_width=True):
                with get_db_session() as db:
                    h = db.query(HabitLog).filter(HabitLog.id == habit.id, HabitLog.user_id == user_id).first()
                    if h:
                        h.completed = not h.completed
                        db.commit()
                st.rerun()
            if c3.button("Remove", key=f"hab_del_{habit.id}", use_container_width=True):
                with get_db_session() as db:
                    h = db.query(HabitLog).filter(HabitLog.id == habit.id, HabitLog.user_id == user_id).first()
                    if h:
                        db.delete(h)
                        db.commit()
                st.rerun()


def render_analytics(user_id: int) -> None:
    st.header("Analytics & Achievements")
    with get_db_session() as db:
        logs = db.query(ChallengeLog).filter(ChallengeLog.user_id == user_id).order_by(ChallengeLog.created_at).all()
        unlocked = {a.badge_key: a for a in db.query(Achievement).filter(Achievement.user_id == user_id, Achievement.unlocked.is_(True)).all()}

    if logs:
        df = pd.DataFrame(
            [
                {
                    "Attempt": idx + 1,
                    "Type": l.challenge_type,
                    "Difficulty": l.difficulty,
                    "Score": l.score,
                    "Time (s)": round(l.time_taken_seconds, 2),
                    "Success": 1 if l.success else 0,
                }
                for idx, l in enumerate(logs)
            ]
        )
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Score Trend")
            st.line_chart(df.set_index("Attempt")["Score"])
        with c2:
            st.subheader("Attempts by Category")
            st.bar_chart(df["Type"].value_counts())
    else:
        st.info("Complete at least one cognitive challenge to view analytics charts.")

    st.subheader("Achievements")
    cols = st.columns(len(ACHIEVEMENT_DEFS))
    for col, (key, title, desc, icon, _) in zip(cols, ACHIEVEMENT_DEFS):
        is_unlocked = key in unlocked
        with col.container(border=True):
            st.markdown(f"### {title}")
            st.caption(desc)
            st.markdown("**Unlocked**" if is_unlocked else "*Locked*")


def main() -> None:
    if "user_id" not in st.session_state:
        apply_page_background("Auth")
        render_auth_page()
        return

    user_id = st.session_state["user_id"]
    with st.sidebar:
        st.title("Wellspring")
        st.caption(f"Signed in as **{st.session_state['user_name']}**")
        pages = ["Dashboard", "Alarms", "Cognitive Challenge", "Morning Habits", "Analytics & Achievements"]
        default_idx = pages.index(st.session_state.get("nav_page", "Dashboard")) if st.session_state.get("nav_page") in pages else 0
        page = st.radio("Navigation", pages, index=default_idx)
        st.session_state["nav_page"] = page
        st.divider()
        if st.button("Sign Out", use_container_width=True):
            _logout()
            st.rerun()

    apply_page_background(page)

    if page == "Dashboard":
        render_dashboard(user_id)
    elif page == "Alarms":
        render_alarms(user_id)
    elif page == "Cognitive Challenge":
        render_challenge(user_id)
    elif page == "Morning Habits":
        render_habits(user_id)
    elif page == "Analytics & Achievements":
        render_analytics(user_id)


if __name__ == "__main__":
    main()
