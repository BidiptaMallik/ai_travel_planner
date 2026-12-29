"""Your frontend.py behind Google sign-in. Run: python -m prod.start"""
import runpy
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prod.settings import ROOT, env


def _inject_login_styles():
    st.markdown(
        """
        <style>
        @keyframes auroraDrift {
            0% { background-position: 0% 50%, 100% 0%, 50% 100%, 0% 0%; }
            50% { background-position: 100% 50%, 0% 100%, 50% 0%, 100% 100%; }
            100% { background-position: 0% 50%, 100% 0%, 50% 100%, 0% 0%; }
        }

        @keyframes starTwinkle {
            0%, 100% { opacity: 0.35; transform: translateY(0px) scale(1); }
            50% { opacity: 0.8; transform: translateY(-10px) scale(1.03); }
        }

        @keyframes bgOrbFloat {
            0% { transform: translate(0vw, 0vh) scale(1) rotate(0deg); opacity: 0.45; }
            33% { transform: translate(6vw, -5vh) scale(1.12) rotate(120deg); opacity: 0.7; }
            66% { transform: translate(-5vw, 4vh) scale(0.95) rotate(240deg); opacity: 0.55; }
            100% { transform: translate(0vw, 0vh) scale(1) rotate(360deg); opacity: 0.45; }
        }

        @keyframes gradientFlow {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }

        @keyframes fadeSlideUp {
            0% { opacity: 0; transform: translateY(22px); }
            100% { opacity: 1; transform: translateY(0); }
        }

        @keyframes floatSlow {
            0%, 100% { transform: translateY(0px) rotate(0deg); }
            50% { transform: translateY(-7px) rotate(3deg); }
        }

        @keyframes heroShimmer {
            0% { transform: translateX(-120%) skewX(-20deg); }
            100% { transform: translateX(240%) skewX(-20deg); }
        }

        @keyframes planeFly {
            0% { transform: translate(-30px, 10px) rotate(-8deg); opacity: 0; }
            15% { opacity: 0.9; }
            85% { opacity: 0.9; }
            100% { transform: translate(620px, -16px) rotate(5deg); opacity: 0; }
        }

        @keyframes pulseGlow {
            0%, 100% {
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.45), 0 0 25px rgba(56, 189, 248, 0.18);
                border-color: rgba(103, 232, 249, 0.35);
            }
            50% {
                box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55), 0 0 40px rgba(168, 85, 247, 0.28);
                border-color: rgba(192, 132, 252, 0.55);
            }
        }

        .stApp {
            background:
                radial-gradient(circle at 12% 14%, rgba(14, 165, 233, 0.28) 0%, transparent 40%),
                radial-gradient(circle at 88% 18%, rgba(168, 85, 247, 0.26) 0%, transparent 38%),
                radial-gradient(circle at 50% 88%, rgba(20, 184, 166, 0.20) 0%, transparent 44%),
                linear-gradient(135deg, #040814 0%, #091228 48%, #0e1733 100%);
            background-size: 180% 180%, 180% 180%, 180% 180%, 100% 100%;
            animation: auroraDrift 14s ease-in-out infinite;
            color: #f8fafc;
            overflow-x: hidden;
        }

        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background: transparent !important;
        }

        [data-testid="stHeader"],
        [data-testid="stSidebar"] {
            display: none !important;
        }

        .stApp::before {
            content: "";
            position: fixed;
            inset: 0;
            background-image:
                radial-gradient(rgba(148, 163, 184, 0.22) 1.2px, transparent 1.2px),
                radial-gradient(rgba(56, 189, 248, 0.16) 1.5px, transparent 1.5px);
            background-size: 48px 48px, 96px 96px;
            background-position: 0 0, 24px 24px;
            pointer-events: none;
            z-index: 0;
            animation: starTwinkle 6s ease-in-out infinite;
        }

        .stApp::after {
            content: "";
            position: fixed;
            top: -12vh;
            left: -8vw;
            width: 116vw;
            height: 124vh;
            background:
                radial-gradient(circle at 22% 30%, rgba(56, 189, 248, 0.18) 0%, transparent 26%),
                radial-gradient(circle at 78% 28%, rgba(192, 132, 252, 0.16) 0%, transparent 25%),
                radial-gradient(circle at 60% 78%, rgba(45, 212, 191, 0.14) 0%, transparent 28%);
            pointer-events: none;
            z-index: 0;
            animation: bgOrbFloat 20s ease-in-out infinite;
        }

        .block-container {
            position: relative;
            z-index: 1;
            padding: 3.5rem 1.5rem 2.5rem 1.5rem !important;
            max-width: 920px;
            animation: fadeSlideUp 0.7s ease-out;
        }

        .login-card {
            position: relative;
            overflow: hidden;
            padding: 46px 38px 38px 38px;
            border-radius: 26px;
            background: linear-gradient(
                135deg,
                rgba(13, 24, 52, 0.88),
                rgba(24, 24, 66, 0.84),
                rgba(12, 34, 62, 0.88)
            );
            backdrop-filter: blur(20px);
            border: 1.5px solid rgba(103, 232, 249, 0.35);
            text-align: center;
            animation: pulseGlow 4.5s ease-in-out infinite, fadeSlideUp 0.75s ease-out;
            margin-bottom: 24px;
        }

        .login-card::before {
            content: "✈️";
            position: absolute;
            top: 18px;
            left: 0;
            font-size: 22px;
            filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.85));
            pointer-events: none;
            animation: planeFly 10s linear infinite;
        }

        .login-card::after {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            width: 45%;
            height: 100%;
            background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.07), transparent);
            pointer-events: none;
            animation: heroShimmer 6s ease-in-out infinite;
        }

        .login-globe {
            display: inline-block;
            font-size: 52px;
            margin-bottom: 10px;
            filter: drop-shadow(0 0 18px rgba(56, 189, 248, 0.5));
            animation: floatSlow 3.6s ease-in-out infinite;
        }

        .login-badge {
            display: inline-block;
            padding: 6px 16px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 700;
            letter-spacing: 1.5px;
            text-transform: uppercase;
            color: #67e8f9;
            background: rgba(6, 182, 212, 0.14);
            border: 1px solid rgba(34, 211, 238, 0.4);
            margin-bottom: 16px;
        }

        .login-title {
            font-size: 46px;
            font-weight: 900;
            letter-spacing: 1.4px;
            margin: 0 0 10px 0;
            background: linear-gradient(90deg, #38bdf8, #818cf8, #f472b6, #fbbf24, #22d3ee);
            background-size: 220% auto;
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            animation: gradientFlow 6s linear infinite;
        }

        .login-subtitle {
            color: #cbd5e1;
            font-size: 15.5px;
            line-height: 1.65;
            max-width: 580px;
            margin: 0 auto 26px auto;
        }

        .boarding-features {
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 10px;
            margin-top: 8px;
        }

        .boarding-pill {
            padding: 9px 15px;
            border-radius: 999px;
            font-size: 12.5px;
            font-weight: 650;
            color: #e0f2fe;
            background: rgba(15, 31, 66, 0.78);
            border: 1px solid rgba(56, 189, 248, 0.28);
            transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
        }

        .boarding-pill:hover {
            transform: translateY(-3px);
            border-color: #22d3ee;
            box-shadow: 0 6px 18px rgba(6, 182, 212, 0.25);
        }

        .stButton > button {
            position: relative;
            overflow: hidden;
            width: 100%;
            min-height: 52px;
            padding: 14px 24px !important;
            border-radius: 14px;
            border: 1px solid rgba(103, 232, 249, 0.55);
            background: linear-gradient(105deg, #0284c7, #4f46e5, #9333ea);
            background-size: 200% 200%;
            color: #ffffff;
            font-size: 16px;
            font-weight: 750;
            letter-spacing: 0.4px;
            box-shadow: 0 10px 28px rgba(79, 70, 229, 0.38);
            transition: all 0.32s cubic-bezier(0.22, 1, 0.36, 1);
        }

        .stButton > button::before {
            content: "";
            position: absolute;
            top: 0;
            left: -100%;
            width: 60%;
            height: 100%;
            background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.24), transparent);
            transform: skewX(-22deg);
            transition: left 0.55s ease;
            pointer-events: none;
        }

        .stButton > button:hover {
            background-position: 100% 50%;
            border-color: #67e8f9;
            transform: translateY(-3px);
            box-shadow: 0 14px 34px rgba(6, 182, 212, 0.45), 0 0 22px rgba(168, 85, 247, 0.38);
            color: #ffffff;
        }

        .stButton > button:hover::before {
            left: 140%;
        }

        .login-footer {
            text-align: center;
            color: #94a3b8;
            font-size: 12px;
            letter-spacing: 0.6px;
            margin-top: 24px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if not st.user.is_logged_in:
    st.set_page_config(
        page_title="NEXUS AI | Sign In",
        page_icon="✈️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _inject_login_styles()
    st.html(
        """
        <div class="login-card">
            <div class="login-globe">🌍</div>
            <br>
            <span class="login-badge">Boarding Pass · Intelligent Travel Portal</span>
            <h1 class="login-title">✈️ NEXUS AI</h1>
            <p class="login-subtitle">
                Your multi-agent travel companion for smart flights, curated stays,
                live weather forecasts, budget optimization, and personalized itineraries.
            </p>
            <div class="boarding-features">
                <span class="boarding-pill">✈️ Flight Research</span>
                <span class="boarding-pill">🏨 Hotel Discovery</span>
                <span class="boarding-pill">🌤️ Live Weather</span>
                <span class="boarding-pill">💰 Budget AI</span>
                <span class="boarding-pill">🗺️ Day-wise Plans</span>
            </div>
        </div>
        """
    )
    _, center_col, _ = st.columns([1, 1.3, 1])
    with center_col:
        st.button("🔐 Sign in with Google", on_click=st.login, use_container_width=True)
    st.html(
        """
        <div class="login-footer">
            NEXUS AI · MULTI-AGENT TRAVEL PLANNING SYSTEM
        </div>
        """
    )
    st.stop()

email = str(st.user.email).lower()
allowed = [e.strip().lower() for e in env("ALLOWED_EMAILS").split(",") if e.strip()]
if not st.user.get("email_verified") or not ("*" in allowed or email in allowed):
    st.set_page_config(
        page_title="NEXUS AI | Access Restricted",
        page_icon="✈️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _inject_login_styles()
    st.html(
        """
        <div class="login-card">
            <div class="login-globe">🛂</div>
            <br>
            <span class="login-badge">Access Verification</span>
            <h1 class="login-title">✈️ NEXUS AI</h1>
            <p class="login-subtitle">
                This travel workspace is restricted to approved travellers.
            </p>
        </div>
        """
    )
    _, center_col, _ = st.columns([1, 1.4, 1])
    with center_col:
        st.error(f"{email} is not allowed to use this app.")
        st.button("Log out", on_click=st.logout, use_container_width=True)
    st.stop()

st.session_state.user = email  # chats and preferences are saved under this email

from prod.features import install

install()
runpy.run_path(str(ROOT / "frontend.py"), run_name="__main__")
with st.sidebar:
    st.button("Log out", on_click=st.logout)
