"""Wellspring — AI Intelligent Cognitive Alarm Platform (Streamlit App)."""

from contextlib import contextmanager
from datetime import datetime, time as dt_time, timezone
import os
import sys
import time

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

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
    initial_sidebar_state="collapsed",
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
NAV_PAGES = [
    ("Dashboard", "Dashboard"),
    ("Alarms", "Alarms"),
    ("Cognitive Challenge", "Challenges"),
    ("Morning Habits", "Habits"),
    ("Analytics & Achievements", "Analytics"),
]
PAGE_BACKGROUNDS = {
    "Auth": "https://images.unsplash.com/photo-1791960466942-a056e967961a?auto=format&fit=crop&w=1600&q=80",
    "Dashboard": "https://images.unsplash.com/photo-1769762831308-bd5e5248de3b?auto=format&fit=crop&w=1600&q=80",
    "Alarms": "https://images.unsplash.com/photo-1505995608023-90f49b0e461a?auto=format&fit=crop&w=1600&q=80",
    "Cognitive Challenge": "https://images.unsplash.com/photo-1767727239153-8bf7f6be90e6?auto=format&fit=crop&w=1600&q=80",
    "Morning Habits": "https://images.unsplash.com/photo-1563089145-599997674d42?auto=format&fit=crop&w=1600&q=80",
    "Analytics & Achievements": "https://images.unsplash.com/photo-1509198397868-475647b2a1e5?auto=format&fit=crop&w=1600&q=80",
}
ACHIEVEMENT_DEFS = [
    ("first_solve", "First Awakening", "Complete your first cognitive challenge.", "", 1),
    ("five_solves", "Sharp Mind", "Complete 5 cognitive challenges.", "", 5),
    ("fast_solver", "Lightning Reflex", "Solve a challenge in under 10 seconds.", "", 1),
    ("high_scorer", "Century Club", "Score 90+ on a cognitive challenge.", "", 1),
]


def apply_page_theme(page_name: str) -> None:
    """Apply context-matched background photo, hide sidebar, and style glassmorphic UI."""
    bg_url = PAGE_BACKGROUNDS.get(page_name, PAGE_BACKGROUNDS["Dashboard"])
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        .stApp {{
            background-image: linear-gradient(180deg, rgba(9, 14, 28, 0.36) 0%, rgba(9, 14, 28, 0.62) 100%), url("{bg_url}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
            color: #f8fafc;
        }}

        /* Remove sidebar and top chrome completely */
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {{
            display: none !important;
        }}
        [data-testid="stHeader"] {{
            background: transparent !important;
            height: 0.5rem;
        }}

        .block-container {{
            position: relative;
            z-index: 2;
            max-width: 1200px;
            padding-top: 1.5rem;
            padding-bottom: 3rem;
        }}

        /* Pond ripple layer behind all text and cards */
        .ws-pond-layer {{
            position: fixed;
            inset: 0;
            z-index: 0;
            overflow: hidden;
            pointer-events: none;
        }}
        .ws-ripple {{
            position: absolute;
            border-radius: 50%;
            border: 1.5px solid rgba(147, 197, 253, 0.36);
            box-shadow:
                0 0 22px rgba(59, 130, 246, 0.25),
                inset 0 0 18px rgba(34, 197, 94, 0.14);
            transform: translate(-50%, -50%) scale(0.08);
            opacity: 0;
            pointer-events: none;
            animation: wsPondRipple 6.5s cubic-bezier(0.16, 0.72, 0.3, 1) infinite;
        }}
        .ws-ripple.r1 {{ left: 22%; top: 28%; width: 420px; height: 420px; animation-delay: 0s; }}
        .ws-ripple.r2 {{ left: 22%; top: 28%; width: 420px; height: 420px; animation-delay: 2.1s; }}
        .ws-ripple.r3 {{ left: 76%; top: 36%; width: 520px; height: 520px; animation-delay: 1.1s; }}
        .ws-ripple.r4 {{ left: 76%; top: 36%; width: 520px; height: 520px; animation-delay: 3.4s; }}
        .ws-ripple.r5 {{ left: 48%; top: 74%; width: 460px; height: 460px; animation-delay: 2.6s; }}
        .ws-ripple-live {{
            position: fixed;
            border-radius: 50%;
            border: 1.5px solid rgba(165, 180, 252, 0.52);
            box-shadow:
                0 0 20px rgba(59, 130, 246, 0.35),
                inset 0 0 14px rgba(255, 59, 107, 0.18);
            transform: translate(-50%, -50%) scale(0.05);
            pointer-events: none;
            z-index: 0;
            animation: wsPondRipple 2.2s cubic-bezier(0.16, 0.72, 0.3, 1) forwards;
        }}
        @keyframes wsPondRipple {{
            0% {{
                transform: translate(-50%, -50%) scale(0.08);
                opacity: 0.75;
            }}
            60% {{
                opacity: 0.32;
            }}
            100% {{
                transform: translate(-50%, -50%) scale(1.65);
                opacity: 0;
            }}
        }}

        /* Floating sticky menu bar */
        .ws-float-bar {{
            position: sticky;
            top: 0.75rem;
            z-index: 999;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.75rem 1.2rem;
            margin-bottom: 0.6rem;
            background: rgba(15, 23, 42, 0.82);
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
            border: 1px solid rgba(148, 163, 184, 0.24);
            border-radius: 18px;
            box-shadow: 0 14px 36px rgba(2, 6, 23, 0.55);
        }}
        .ws-brand {{
            display: flex;
            align-items: center;
            gap: 0.65rem;
        }}
        .ws-brand-mark {{
            width: 11px;
            height: 11px;
            border-radius: 999px;
            background: linear-gradient(135deg, #ff3b6b, #22c55e, #3b82f6);
            box-shadow: 0 0 14px rgba(59, 130, 246, 0.85);
        }}
        .ws-brand-name {{
            font-size: 1.15rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #f8fafc;
        }}
        .ws-brand-sub {{
            font-size: 0.78rem;
            color: #94a3b8;
            margin-left: 0.35rem;
        }}
        .ws-right-meta {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
        }}
        .ws-user-pill {{
            font-size: 0.82rem;
            font-weight: 600;
            color: #e2e8f0;
            background: rgba(30, 41, 59, 0.85);
            border: 1px solid rgba(148, 163, 184, 0.22);
            padding: 0.32rem 0.78rem;
            border-radius: 999px;
        }}
        @keyframes wsInflate {{
            0% {{
                opacity: 0;
                transform: scale(0.12) translateY(-20px);
                filter: blur(8px);
            }}
            70% {{
                opacity: 1;
                transform: scale(1.015) translateY(2px);
                filter: blur(0px);
            }}
            100% {{
                opacity: 1;
                transform: scale(1) translateY(0);
                filter: blur(0px);
            }}
        }}
        @keyframes wsItemReveal {{
            from {{
                opacity: 0;
                transform: translate(14px, -10px) scale(0.92);
            }}
            to {{
                opacity: 1;
                transform: translate(0, 0) scale(1);
            }}
        }}
        .ws-menu-grid-hint {{
            animation: wsInflate 0.2s ease-out;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94a3b8;
            margin-bottom: 0.65rem;
            text-align: center;
        }}

        /* .raw-inspired origin-aware inflatable grid menu */
        .st-key-raw_menu {{
            position: relative;
            overflow: hidden;
            transform-origin: calc(100% - 26px) -16px;
            animation: wsInflate 0.34s cubic-bezier(0.22, 1, 0.36, 1) forwards;
            padding: 2rem 1.5rem !important;
            margin-bottom: 1rem;
            background:
                radial-gradient(circle at 96% 4%, rgba(59, 130, 246, 0.24), transparent 45%),
                radial-gradient(circle at 82% 8%, rgba(255, 59, 107, 0.14), transparent 40%),
                rgba(9, 14, 28, 0.88) !important;
            border: 1px solid rgba(148, 163, 184, 0.26) !important;
            border-radius: 20px !important;
            box-shadow: 0 24px 60px rgba(2, 6, 23, 0.72);
        }}
        .st-key-raw_menu [data-testid="stHorizontalBlock"] {{
            animation: wsItemReveal 0.32s cubic-bezier(0.22, 1, 0.36, 1) both;
        }}
        .st-key-raw_menu::before {{
            content: "WELLSPRING";
            position: absolute;
            inset: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: clamp(3.5rem, 11vw, 7.5rem);
            font-weight: 800;
            letter-spacing: 0.14em;
            color: rgba(255, 255, 255, 0.06);
            filter: blur(5px);
            pointer-events: none;
            transition: opacity 0.25s ease, transform 0.25s ease;
            z-index: 0;
        }}
        .st-key-raw_menu:has(.st-key-grid_nav_Dashboard button:hover)::before {{ content: "DASHBOARD"; color: rgba(59, 130, 246, 0.16); }}
        .st-key-raw_menu:has(.st-key-grid_nav_Alarms button:hover)::before {{ content: "ALARMS"; color: rgba(236, 72, 153, 0.16); }}
        .st-key-raw_menu:has(.st-key-grid_nav_Cognitive_Challenge button:hover)::before {{ content: "CHALLENGES"; color: rgba(34, 197, 94, 0.16); }}
        .st-key-raw_menu:has(.st-key-grid_nav_Morning_Habits button:hover)::before {{ content: "HABITS"; color: rgba(168, 85, 247, 0.16); }}
        .st-key-raw_menu:has(.st-key-grid_nav_Analytics___Achievements button:hover)::before {{ content: "ANALYTICS"; color: rgba(14, 165, 233, 0.16); }}
        .st-key-raw_menu:has(.st-key-grid_nav___signout__ button:hover)::before {{ content: "SIGN OUT"; color: rgba(239, 68, 68, 0.18); }}

        .st-key-raw_menu .stButton > button {{
            position: relative;
            z-index: 1;
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: rgba(248, 250, 252, 0.88) !important;
            font-size: 1.55rem !important;
            font-weight: 800 !important;
            letter-spacing: 0.1em !important;
            text-transform: uppercase !important;
            padding: 0.85rem 1.4rem !important;
            border-radius: 4px !important;
            transition: all 0.22s ease !important;
        }}
        .st-key-raw_menu .stButton > button[kind="primary"] {{
            color: #ffffff !important;
            text-shadow: 0 0 18px rgba(129, 140, 248, 0.7);
            background-image:
                linear-gradient(#ffffff, #ffffff), linear-gradient(#ffffff, #ffffff),
                linear-gradient(#ffffff, #ffffff), linear-gradient(#ffffff, #ffffff),
                linear-gradient(#ffffff, #ffffff), linear-gradient(#ffffff, #ffffff),
                linear-gradient(#ffffff, #ffffff), linear-gradient(#ffffff, #ffffff) !important;
            background-repeat: no-repeat !important;
            background-size: 12px 2px, 2px 12px, 12px 2px, 2px 12px, 12px 2px, 2px 12px, 12px 2px, 2px 12px !important;
            background-position:
                left top, left top,
                right top, right top,
                left bottom, left bottom,
                right bottom, right bottom !important;
        }}
        .st-key-raw_menu:has(.stButton > button:hover) .stButton > button:not(:hover) {{
            opacity: 0.28 !important;
            filter: blur(1.5px);
            transform: scale(0.96);
        }}
        .st-key-raw_menu .stButton > button:hover {{
            opacity: 1 !important;
            filter: none !important;
            transform: scale(1.05) !important;
            color: #ffffff !important;
            text-shadow: 0 0 20px rgba(255, 255, 255, 0.55);
            background-image:
                linear-gradient(#ff3b6b, #ff3b6b), linear-gradient(#ff3b6b, #ff3b6b),
                linear-gradient(#22c55e, #22c55e), linear-gradient(#22c55e, #22c55e),
                linear-gradient(#3b82f6, #3b82f6), linear-gradient(#3b82f6, #3b82f6),
                linear-gradient(#c084fc, #c084fc), linear-gradient(#c084fc, #c084fc) !important;
            background-repeat: no-repeat !important;
            background-size: 14px 2px, 2px 14px, 14px 2px, 2px 14px, 14px 2px, 2px 14px, 14px 2px, 2px 14px !important;
            background-position:
                left top, left top,
                right top, right top,
                left bottom, left bottom,
                right bottom, right bottom !important;
        }}

        /* Page hero header */
        .ws-page-head {{
            margin: 1rem 0 1.25rem 0;
        }}
        .ws-page-head h1 {{
            font-size: 2rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            margin: 0 0 0.25rem 0;
            color: #f8fafc;
        }}
        .ws-page-head p {{
            font-size: 0.96rem;
            color: #cbd5e1;
            margin: 0;
        }}

        /* Glassmorphic cards, forms, metrics */
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stForm"],
        [data-testid="stMetric"],
        [data-testid="stExpander"] {{
            background: rgba(15, 23, 42, 0.72) !important;
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid rgba(148, 163, 184, 0.18) !important;
            border-radius: 14px !important;
            transition: border-color 0.2s ease, transform 0.2s ease;
        }}
        [data-testid="stVerticalBlockBorderWrapper"]:hover,
        [data-testid="stMetric"]:hover {{
            border-color: rgba(129, 140, 248, 0.45) !important;
        }}
        [data-testid="stMetric"] {{
            padding: 1rem 1.15rem;
        }}
        [data-testid="stMetricLabel"] {{
            color: #94a3b8 !important;
            font-weight: 600;
            font-size: 0.85rem;
        }}
        [data-testid="stMetricValue"] {{
            color: #f8fafc !important;
            font-weight: 800;
        }}

        /* Buttons + Hold-to-Confirm press fill effect */
        .stButton > button,
        [data-testid="stFormSubmitButton"] > button {{
            border-radius: 10px !important;
            font-weight: 600 !important;
            background-repeat: no-repeat !important;
            background-position: left center !important;
            transition: background-size 0.18s ease, transform 0.14s ease, border-color 0.18s ease, box-shadow 0.18s ease !important;
        }}
        .stButton > button[kind="primary"],
        [data-testid="stFormSubmitButton"] > button[kind="primary"] {{
            background-color: #4f46e5 !important;
            background-image:
                linear-gradient(90deg, rgba(255, 59, 107, 0.9), rgba(34, 197, 94, 0.9), rgba(59, 130, 246, 0.95)),
                linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%) !important;
            background-size: 0% 100%, 100% 100% !important;
            border: none !important;
            color: #ffffff !important;
            box-shadow: 0 4px 16px rgba(99, 102, 241, 0.35);
        }}
        .stButton > button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {{
            filter: brightness(1.08);
            transform: translateY(-1px);
        }}
        .stButton > button[kind="secondary"],
        [data-testid="stFormSubmitButton"] > button[kind="secondary"] {{
            background-color: rgba(30, 41, 59, 0.72) !important;
            background-image: linear-gradient(90deg, rgba(99, 102, 241, 0.85), rgba(59, 130, 246, 0.85)) !important;
            background-size: 0% 100% !important;
            border: 1px solid rgba(148, 163, 184, 0.25) !important;
            color: #e2e8f0 !important;
        }}
        .stButton > button[kind="secondary"]:hover,
        [data-testid="stFormSubmitButton"] > button[kind="secondary"]:hover {{
            border-color: rgba(129, 140, 248, 0.55) !important;
            background-color: rgba(30, 41, 59, 0.92) !important;
        }}
        .stButton > button[kind="primary"]:active,
        [data-testid="stFormSubmitButton"] > button[kind="primary"]:active {{
            background-size: 100% 100%, 100% 100% !important;
            transition: background-size 0.65s cubic-bezier(0.22, 1, 0.36, 1), transform 0.12s ease, box-shadow 0.2s ease !important;
            transform: scale(0.97) !important;
            box-shadow: 0 0 24px rgba(59, 130, 246, 0.75) !important;
        }}
        .stButton > button[kind="secondary"]:active,
        [data-testid="stFormSubmitButton"] > button[kind="secondary"]:active {{
            background-size: 100% 100% !important;
            transition: background-size 0.65s cubic-bezier(0.22, 1, 0.36, 1), transform 0.12s ease, box-shadow 0.2s ease !important;
            transform: scale(0.97) !important;
            color: #ffffff !important;
            border-color: rgba(129, 140, 248, 0.85) !important;
            box-shadow: 0 0 20px rgba(99, 102, 241, 0.65) !important;
        }}

        /* Circular 2-bar menu toggle at top-right with RGB aura & morph-to-X */
        .stApp .st-key-toggle_float_menu {{
            display: flex !important;
            justify-content: flex-end !important;
            align-items: center !important;
        }}
        .stApp .st-key-toggle_float_menu .stButton {{
            width: 52px !important;
            flex: 0 0 52px !important;
        }}
        .stApp .st-key-toggle_float_menu button[kind="secondary"],
        .stApp .st-key-toggle_float_menu button[kind="primary"] {{
            position: relative !important;
            width: 52px !important;
            min-width: 52px !important;
            max-width: 52px !important;
            height: 52px !important;
            min-height: 52px !important;
            max-height: 52px !important;
            padding: 0 !important;
            border-radius: 50% !important;
            color: transparent !important;
            font-size: 0 !important;
            background: radial-gradient(circle at 30% 30%, rgba(30, 41, 59, 0.95), rgba(9, 14, 28, 0.98)) !important;
            border: 2px solid rgba(255, 255, 255, 0.25) !important;
            box-shadow: 0 8px 26px rgba(2, 6, 23, 0.65), 0 0 0 0 rgba(59, 130, 246, 0) !important;
            transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.25s ease, border-color 0.25s ease !important;
        }}
        .stApp .st-key-toggle_float_menu button::before,
        .stApp .st-key-toggle_float_menu button::after {{
            content: "" !important;
            position: absolute !important;
            left: 50% !important;
            width: 22px !important;
            height: 2.5px !important;
            background: #ffffff !important;
            border-radius: 999px !important;
            transform: translateX(-50%) !important;
            transition: all 0.28s cubic-bezier(0.22, 1, 0.36, 1) !important;
            box-shadow: 0 0 8px rgba(255, 255, 255, 0.45) !important;
        }}
        .stApp .st-key-toggle_float_menu button::before {{
            top: 16px !important;
            box-shadow: 0 8px 0 #ffffff, 0 0 8px rgba(255, 255, 255, 0.45) !important;
        }}
        .stApp .st-key-toggle_float_menu button::after {{
            top: 32px !important;
            width: 22px !important;
        }}
        .stApp .st-key-toggle_float_menu button:hover {{
            transform: scale(1.1) !important;
            border-color: #3b82f6 !important;
            box-shadow:
                0 0 18px rgba(255, 59, 107, 0.55),
                0 0 32px rgba(34, 197, 94, 0.45),
                0 0 46px rgba(59, 130, 246, 0.55) !important;
        }}
        .stApp .st-key-toggle_float_menu button[kind="secondary"]:hover::before {{
            transform: translateX(-44%) !important;
            background: linear-gradient(90deg, #ff3b6b, #ffffff) !important;
            box-shadow: 0 8px 0 #22c55e, 0 0 10px rgba(34, 197, 94, 0.75) !important;
        }}
        .stApp .st-key-toggle_float_menu button[kind="secondary"]:hover::after {{
            width: 22px !important;
            transform: translateX(-56%) !important;
            background: linear-gradient(90deg, #3b82f6, #c084fc) !important;
        }}
        .stApp .st-key-toggle_float_menu button[kind="primary"] {{
            border-color: #ff3b6b !important;
            box-shadow:
                0 0 20px rgba(255, 59, 107, 0.65),
                0 0 36px rgba(59, 130, 246, 0.6) !important;
        }}
        .stApp .st-key-toggle_float_menu button[kind="primary"]::before {{
            top: 24px !important;
            width: 22px !important;
            transform: translateX(-50%) rotate(45deg) !important;
            background: #ff3b6b !important;
            box-shadow: 0 0 10px rgba(255, 59, 107, 0.8) !important;
        }}
        .stApp .st-key-toggle_float_menu button[kind="primary"]::after {{
            top: 24px !important;
            width: 22px !important;
            transform: translateX(-50%) rotate(-45deg) !important;
            background: #3b82f6 !important;
            box-shadow: 0 0 10px rgba(59, 130, 246, 0.8) !important;
        }}

        /* Status pills */
        .ws-badge {{
            display: inline-block;
            padding: 0.18rem 0.6rem;
            font-size: 0.74rem;
            font-weight: 700;
            border-radius: 999px;
            letter-spacing: 0.02em;
            text-transform: uppercase;
            margin-right: 0.45rem;
        }}
        .ws-badge-active {{
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.35);
        }}
        .ws-badge-muted {{
            background: rgba(148, 163, 184, 0.15);
            color: #94a3b8;
            border: 1px solid rgba(148, 163, 184, 0.25);
        }}
        .ws-badge-accent {{
            background: rgba(99, 102, 241, 0.2);
            color: #a5b4fc;
            border: 1px solid rgba(129, 140, 248, 0.38);
        }}
        </style>
        <div class="ws-pond-layer" aria-hidden="true">
            <span class="ws-ripple r1"></span>
            <span class="ws-ripple r2"></span>
            <span class="ws-ripple r3"></span>
            <span class="ws-ripple r4"></span>
            <span class="ws-ripple r5"></span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    components.html(
        """
        <script>
        (function() {
            try {
                const doc = window.parent.document;
                if (doc.__wsPondBound) return;
                doc.__wsPondBound = true;
                let last = 0;
                function spawnRipple(x, y, size) {
                    const el = doc.createElement("span");
                    el.className = "ws-ripple-live";
                    el.style.left = x + "px";
                    el.style.top = y + "px";
                    el.style.width = size + "px";
                    el.style.height = size + "px";
                    doc.body.appendChild(el);
                    setTimeout(() => el.remove(), 2250);
                }
                doc.addEventListener("pointermove", (e) => {
                    const now = Date.now();
                    if (now - last < 180) return;
                    last = now;
                    spawnRipple(e.clientX, e.clientY, 220);
                }, { passive: true });
                doc.addEventListener("pointerdown", (e) => {
                    spawnRipple(e.clientX, e.clientY, 320);
                    setTimeout(() => spawnRipple(e.clientX, e.clientY, 220), 180);
                }, { passive: true });
            } catch (err) {}
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def _page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="ws-page-head">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _set_logged_in_user(user: User) -> None:
    st.session_state["user_id"] = user.id
    st.session_state["user_name"] = user.full_name
    st.session_state["user_email"] = user.email
    st.session_state["user_role"] = user.role


def _logout() -> None:
    for key in (
        "user_id",
        "user_name",
        "user_email",
        "user_role",
        "nav_page",
        "active_challenge",
        "challenge_start_ts",
        "challenge_alarm_id",
        "last_result",
    ):
        st.session_state.pop(key, None)


def _unlock_achievements(db, user_id: int, solved_count: int, elapsed: float, score: int, success: bool) -> list[str]:
    if not success:
        return []
    existing = {
        a.badge_key
        for a in db.query(Achievement)
        .filter(Achievement.user_id == user_id, Achievement.unlocked.is_(True))
        .all()
    }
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


def render_top_navbar(current_page: str) -> str:
    """Render a floating expandable ('inflatable') menu bar with a grid launcher."""
    is_open = st.session_state.get("menu_open", False)
    current_label = dict(NAV_PAGES).get(current_page, current_page)

    bar_left, bar_right = st.columns([6.5, 0.8], vertical_alignment="center")
    with bar_left:
        st.markdown(
            f"""
            <div class="ws-float-bar">
                <div class="ws-brand">
                    <span class="ws-brand-mark"></span>
                    <span class="ws-brand-name">Wellspring</span>
                    <span class="ws-brand-sub">/ {current_label}</span>
                </div>
                <div class="ws-right-meta">
                    <span class="ws-user-pill">{st.session_state['user_name']}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with bar_right:
        menu_btn_type = "primary" if is_open else "secondary"
        if st.button(" ", key="toggle_float_menu", type=menu_btn_type, help="Open navigation menu"):
            st.session_state["menu_open"] = not is_open
            st.rerun()

    if is_open:
        with st.container(key="raw_menu", border=True):
            st.markdown('<div class="ws-menu-grid-hint">Select Destination</div>', unsafe_allow_html=True)
            grid_items = [
                ("Dashboard", "Dashboard", "Dashboard"),
                ("Alarms", "Alarms", "Alarms"),
                ("Cognitive Challenge", "Challenges", "Cognitive_Challenge"),
                ("Morning Habits", "Habits", "Morning_Habits"),
                ("Analytics & Achievements", "Analytics", "Analytics___Achievements"),
                ("__signout__", "Sign Out", "__signout__"),
            ]
            for row_start in (0, 3):
                cols = st.columns(3, gap="large")
                for col, (page_key, label, css_key) in zip(cols, grid_items[row_start : row_start + 3]):
                    with col:
                        is_active = current_page == page_key
                        btn_type = "primary" if is_active else "secondary"
                        if st.button(label, key=f"grid_nav_{css_key}", type=btn_type, use_container_width=True):
                            st.session_state["menu_open"] = False
                            if page_key == "__signout__":
                                _logout()
                            else:
                                st.session_state["nav_page"] = page_key
                            st.rerun()

    return current_page


def render_auth_page() -> None:
    _page_header(
        "Wellspring",
        "Wake up sharper with AI-powered cognitive challenges, smart alarms, and morning habit tracking.",
    )

    col_left, col_right = st.columns([1.25, 1], gap="large")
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
        with st.container(border=True):
            st.subheader("Quick Demo Access")
            st.write(
                "Explore the full platform right away with a pre-configured demo account, "
                "sample morning alarm, cognitive puzzles, and analytics."
            )
            st.markdown(
                """
                - **Smart Alarms** paired with wake-up puzzles
                - **7 Challenge Categories** across 5 difficulty tiers
                - **Habit & Score Tracking** with achievement badges
                """
            )
            if st.button("Enter Demo Mode", type="primary", use_container_width=True):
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
    _page_header("Dashboard", "Your morning readiness, active alarms, and recent cognitive performance.")

    with get_db_session() as db:
        alarms = db.query(Alarm).filter(Alarm.user_id == user_id).order_by(Alarm.alarm_time).all()
        logs = (
            db.query(ChallengeLog)
            .filter(ChallengeLog.user_id == user_id)
            .order_by(ChallengeLog.created_at.desc())
            .all()
        )
        today = datetime.now(timezone.utc).date()
        habits = db.query(HabitLog).filter(HabitLog.user_id == user_id).all()
        habits_done_today = sum(1 for h in habits if h.completed and h.log_date and h.log_date.date() == today)

    active_alarms = sum(1 for a in alarms if a.is_active)
    total_challenges = len(logs)
    solved_challenges = sum(1 for l in logs if l.success)
    accuracy = round((solved_challenges / total_challenges) * 100, 1) if total_challenges else 0.0

    m1, m2, m3, m4 = st.columns(4, gap="medium")
    m1.metric("Active Alarms", active_alarms, f"{len(alarms)} total")
    m2.metric("Challenges Solved", solved_challenges, f"{total_challenges} attempts")
    m3.metric("Accuracy", f"{accuracy}%")
    m4.metric("Habits Done Today", habits_done_today)

    st.write("")
    c_left, c_right = st.columns([1.1, 1], gap="large")

    with c_left:
        st.subheader("Upcoming Alarms")
        if not alarms:
            st.info("No alarms yet. Create one in the **Alarms** tab.")
        else:
            for alarm in alarms:
                badge_cls = "ws-badge-active" if alarm.is_active else "ws-badge-muted"
                badge_txt = "Active" if alarm.is_active else "Paused"
                with st.container(border=True):
                    top_a, top_b = st.columns([3, 1.1], vertical_alignment="center")
                    top_a.markdown(
                        f'<span class="ws-badge {badge_cls}">{badge_txt}</span>'
                        f'<strong>{alarm.title}</strong> — <code>{alarm.alarm_time.strftime("%H:%M")}</code> ({alarm.repeat_days})',
                        unsafe_allow_html=True,
                    )
                    top_a.caption(f"Challenge: {alarm.challenge.title()} | Difficulty: {alarm.difficulty_level.title()}")
                    if top_b.button("Wake Test", key=f"dash_wake_{alarm.id}", type="primary", use_container_width=True):
                        st.session_state["active_challenge"] = generate_cognitive_challenge(
                            alarm.challenge, alarm.difficulty_level
                        )
                        st.session_state["challenge_start_ts"] = time.time()
                        st.session_state["challenge_alarm_id"] = alarm.id
                        st.session_state["nav_page"] = "Cognitive Challenge"
                        st.rerun()

    with c_right:
        st.subheader("Recent Challenge Activity")
        if not logs:
            st.info("No challenges completed yet. Open **Challenges** to test yourself.")
        else:
            rows = [
                {
                    "Type": l.challenge_type.title(),
                    "Difficulty": l.difficulty.title(),
                    "Result": "Pass" if l.success else "Fail",
                    "Score": l.score,
                    "Time (s)": round(l.time_taken_seconds, 1),
                }
                for l in logs[:8]
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_alarms(user_id: int) -> None:
    _page_header("Smart Alarms", "Configure wake-up schedules and pair each alarm with a cognitive puzzle.")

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
            st.success("Alarm created.")
            st.rerun()

    with get_db_session() as db:
        alarms = db.query(Alarm).filter(Alarm.user_id == user_id).order_by(Alarm.alarm_time).all()

    if not alarms:
        st.info("You don't have any alarms yet. Open **Create New Alarm** above to add one.")
        return

    for alarm in alarms:
        badge_cls = "ws-badge-active" if alarm.is_active else "ws-badge-muted"
        badge_txt = "Active" if alarm.is_active else "Paused"
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([3.2, 1, 1.2, 0.9], vertical_alignment="center")
            col1.markdown(
                f'<span class="ws-badge {badge_cls}">{badge_txt}</span>'
                f'<span style="font-size:1.25rem;font-weight:700;">{alarm.alarm_time.strftime("%H:%M")} — {alarm.title}</span>',
                unsafe_allow_html=True,
            )
            col1.caption(
                f"Repeat: {alarm.repeat_days} | Challenge: {alarm.challenge.title()} "
                f"({alarm.difficulty_level.title()}) | Snooze: {'On' if alarm.snooze_enabled else 'Off'}"
            )

            toggle_label = "Pause" if alarm.is_active else "Enable"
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
    _page_header("Cognitive Challenge", "Sharpen your focus and dismiss alarms by solving timed puzzles.")

    with st.container(border=True):
        c1, c2, c3 = st.columns([1.5, 1.5, 1], vertical_alignment="bottom")
        selected_type = c1.selectbox("Challenge Type", CHALLENGE_TYPES, index=0)
        selected_diff = c2.selectbox("Difficulty", DIFFICULTIES, index=2)
        if c3.button("Generate Challenge", type="primary", use_container_width=True):
            st.session_state["active_challenge"] = generate_cognitive_challenge(selected_type, selected_diff)
            st.session_state["challenge_start_ts"] = time.time()
            st.session_state["challenge_alarm_id"] = None
            st.session_state.pop("last_result", None)
            st.rerun()

    if "last_result" in st.session_state:
        res = st.session_state["last_result"]
        if res["success"]:
            st.success(f"Correct! Score: **{res['score']}** | Time: **{res['elapsed']:.1f}s**")
            if res["unlocked"]:
                st.info("Unlocked achievements: " + ", ".join(res["unlocked"]))
        else:
            st.error(f"Incorrect. The correct answer was: **{res['correct_answer']}**")

    challenge = st.session_state.get("active_challenge")
    if not challenge:
        st.info("Click **Generate Challenge** above (or trigger **Solve Challenge** from an alarm) to begin.")
        return

    with st.container(border=True):
        st.markdown(
            f'<span class="ws-badge ws-badge-accent">{challenge.difficulty.title()}</span>'
            f'<span style="font-size:1.25rem;font-weight:700;">{challenge.title}</span>',
            unsafe_allow_html=True,
        )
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

            diff_base = {"beginner": 60, "easy": 75, "medium": 85, "hard": 95, "expert": 100}.get(
                challenge.difficulty, 80
            )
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
                solved_count = (
                    db.query(ChallengeLog)
                    .filter(ChallengeLog.user_id == user_id, ChallengeLog.success.is_(True))
                    .count()
                )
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
    _page_header("Morning Habits", "Build consistency with daily post-wake routines.")

    with st.form("add_habit_form"):
        c1, c2 = st.columns([3.5, 1], vertical_alignment="bottom")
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
        badge_cls = "ws-badge-active" if habit.completed else "ws-badge-muted"
        badge_txt = "Done" if habit.completed else "Pending"
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.1, 0.9], vertical_alignment="center")
            c1.markdown(
                f'<span class="ws-badge {badge_cls}">{badge_txt}</span><strong>{habit.habit_name}</strong>',
                unsafe_allow_html=True,
            )
            btn_text = "Undo" if habit.completed else "Complete"
            btn_type = "secondary" if habit.completed else "primary"
            if c2.button(btn_text, key=f"hab_toggle_{habit.id}", type=btn_type, use_container_width=True):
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
    _page_header("Analytics & Achievements", "Track your cognitive speed, score trends, and unlocked milestones.")

    with get_db_session() as db:
        logs = db.query(ChallengeLog).filter(ChallengeLog.user_id == user_id).order_by(ChallengeLog.created_at).all()
        unlocked = {
            a.badge_key: a
            for a in db.query(Achievement)
            .filter(Achievement.user_id == user_id, Achievement.unlocked.is_(True))
            .all()
        }

    if logs:
        df = pd.DataFrame(
            [
                {
                    "Attempt": idx + 1,
                    "Type": l.challenge_type.title(),
                    "Difficulty": l.difficulty.title(),
                    "Score": l.score,
                    "Time (s)": round(l.time_taken_seconds, 2),
                }
                for idx, l in enumerate(logs)
            ]
        )
        c1, c2 = st.columns(2, gap="large")
        with c1:
            with st.container(border=True):
                st.subheader("Score Trend")
                st.line_chart(df.set_index("Attempt")["Score"])
        with c2:
            with st.container(border=True):
                st.subheader("Attempts by Category")
                st.bar_chart(df["Type"].value_counts())
    else:
        st.info("Complete at least one cognitive challenge to view analytics charts.")

    st.subheader("Achievements")
    cols = st.columns(len(ACHIEVEMENT_DEFS), gap="medium")
    for col, (key, title, desc, _, _) in zip(cols, ACHIEVEMENT_DEFS):
        is_unlocked = key in unlocked
        badge_cls = "ws-badge-active" if is_unlocked else "ws-badge-muted"
        badge_txt = "Unlocked" if is_unlocked else "Locked"
        with col.container(border=True):
            st.markdown(f'<span class="ws-badge {badge_cls}">{badge_txt}</span>', unsafe_allow_html=True)
            st.markdown(f"#### {title}")
            st.caption(desc)


def main() -> None:
    if "user_id" not in st.session_state:
        apply_page_theme("Auth")
        render_auth_page()
        return

    user_id = st.session_state["user_id"]
    current_page = st.session_state.get("nav_page", "Dashboard")
    apply_page_theme(current_page)
    page = render_top_navbar(current_page)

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
