import logging
import os
import random
import re
import html

import streamlit as st
from dotenv import load_dotenv

from agent import ask_cricket_agent, format_conversation_history
from team_data import get_group_players, get_groups, get_player_team_stats
from team_generator import generate_balanced_teams, validate_team_counts

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="VPO CricAI",
    page_icon="🏏",
    layout="wide",
)

if "dark_theme" not in st.session_state:
    st.session_state.dark_theme = True

st.sidebar.title("CricAI")
page = st.sidebar.radio(
    "Navigate",
    ["Chat", "Team Builder", "Data & status"],
    index=["Chat", "Team Builder", "Data & status"].index(
        st.session_state.get("current_page", "Chat")
    ),
)
st.session_state.current_page = page

st.sidebar.toggle("Dark theme", key="dark_theme")

st.sidebar.subheader("Quick cricket views")
if st.sidebar.button("Leaderboards", use_container_width=True):
    st.session_state.current_page = "Chat"
    st.session_state.suggested_question = "Who are the top five scorers?"
    st.rerun()
if st.sidebar.button("Player profiles", use_container_width=True):
    st.session_state.current_page = "Chat"
    st.session_state.setdefault("messages", [])
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": "Which player profile do you want? Please enter a player name.",
        }
    )
    st.rerun()
if st.sidebar.button("Match scorecards", use_container_width=True):
    st.session_state.current_page = "Chat"
    st.session_state.suggested_question = "Show the batting scorecard for the latest match"
    st.rerun()

st.sidebar.subheader("Chat actions")
if st.sidebar.button("New chat", use_container_width=True):
    st.session_state.messages = []
    st.session_state.suggested_question = None
    st.rerun()

if st.sidebar.button("Clear chat", use_container_width=True):
    st.session_state.messages = []
    st.session_state.suggested_question = None
    st.rerun()

if st.sidebar.button("Edit last question", use_container_width=True):
    previous_questions = [
        message["content"]
        for message in st.session_state.get("messages", [])
        if message["role"] == "user"
    ]
    if previous_questions:
        st.session_state.edit_last_question = previous_questions[-1]
    else:
        st.sidebar.info("There is no previous question.")

if st.session_state.get("edit_last_question"):
    edited_question = st.sidebar.text_input(
        "Edit question",
        value=st.session_state.edit_last_question,
        key="edited_question",
    )
    if st.sidebar.button("Send edited question", use_container_width=True):
        st.session_state.suggested_question = edited_question
        st.session_state.edit_last_question = None
        st.rerun()

if st.sidebar.button("Retry last question", use_container_width=True):
    previous_questions = [
        message["content"]
        for message in st.session_state.get("messages", [])
        if message["role"] == "user"
    ]
    if previous_questions:
        st.session_state.suggested_question = previous_questions[-1]
        st.rerun()
    else:
        st.sidebar.info("There is no previous question.")

with st.sidebar.expander("Current conversation"):
    if st.session_state.get("messages"):
        for message in st.session_state.messages[-12:]:
            role = "You" if message["role"] == "user" else "CricAI"
            st.caption(f"{role}: {message['content'][:90]}")
    else:
        st.caption("No messages yet.")

chat_text = "\n\n".join(
    f"{message['role'].title()}: {message['content']}"
    for message in st.session_state.get("messages", [])
)
if chat_text:
    st.sidebar.download_button(
        "Download chat",
        chat_text,
        file_name="cricai-chat.txt",
        mime="text/plain",
        use_container_width=True,
    )
    last_assistant = [
        message["content"]
        for message in st.session_state.get("messages", [])
        if message["role"] == "assistant"
    ]
    if last_assistant:
        with st.sidebar.expander("Copy last response"):
            st.code(last_assistant[-1])

if page == "Data & status":
    st.title("Data & status")
    database_path = os.getenv("DATABASE_PATH")
    st.write("Database configured:", "Yes" if database_path else "No")
    st.write("OpenAI API key configured:", "Yes" if os.getenv("OPENAI_API_KEY") else "No")
    st.info("CricAI uses the configured SQLite database and does not modify it.")
    st.stop()

st.markdown(
    """
    <style>
    :root {
        color-scheme: dark;
        --green: #b9dc45;
        --green-bright: #d6f26a;
        --green-dark: #91b52d;
        --green-soft: #1d2a20;
        --ink: #edf2eb;
        --muted: #9ba79f;
        --paper: #0b1110;
        --paper-raised: #111917;
        --paper-soft: #17201d;
        --line: #29352f;
        --sidebar: #080d0c;
        --shadow: rgba(0, 0, 0, 0.34);
    }

    html, body, [data-testid="stAppViewContainer"], .stApp {
        background: var(--paper) !important;
        color: var(--ink) !important;
    }

    .stApp p,
    .stApp label,
    .stApp [data-testid="stMarkdownContainer"] {
        color: var(--ink);
    }

    [data-testid="stHeader"] {
        background: transparent;
    }

    .block-container {
        max-width: 1180px;
        padding: 1.1rem 2.25rem 7.5rem;
    }

    [data-testid="stSidebar"] {
        background: var(--sidebar) !important;
        border-right: 1px solid var(--line);
    }

    [data-testid="stSidebar"] * {
        color: var(--ink);
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: var(--ink);
    }

    [data-testid="stSidebar"] hr {
        border-color: var(--line);
    }

    .brand-bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 18px;
        min-height: 74px;
        padding: 12px 16px;
        border-bottom: 1px solid var(--line);
        margin-bottom: 18px;
        border: 1px solid var(--line);
        border-radius: 18px;
        background:
            radial-gradient(circle at 82% 10%, rgba(185, 220, 69, 0.11), transparent 34%),
            var(--paper-raised);
    }

    .brand-lockup {
        display: flex;
        align-items: center;
        gap: 14px;
    }

    .brand-mark {
        display: grid;
        width: 46px;
        height: 46px;
        flex: 0 0 46px;
        place-items: center;
        border: 1px solid rgba(214, 242, 106, 0.35);
        border-radius: 14px;
        background: var(--green);
        color: #10150e;
        box-shadow: 0 8px 24px rgba(185, 220, 69, 0.16);
        font-size: 23px;
    }

    .brand-title {
        margin: 0;
        color: var(--ink);
        font-size: 1.32rem;
        font-weight: 800;
        letter-spacing: -0.045em;
        line-height: 1.2;
    }

    .brand-subtitle {
        margin: 3px 0 0;
        color: var(--muted);
        font-size: 0.82rem;
    }

    .system-status {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 7px 10px;
        border: 1px solid var(--line);
        border-radius: 999px;
        color: var(--muted);
        background: var(--paper-soft);
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        white-space: nowrap;
    }

    .system-status::before {
        content: "";
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--green);
        box-shadow: 0 0 10px rgba(185, 220, 69, 0.72);
    }

    .welcome-title {
        margin: 0 0 8px;
        color: var(--ink);
        font-size: clamp(2rem, 5vw, 3.15rem);
        font-weight: 780;
        letter-spacing: -0.045em;
        line-height: 1.04;
    }

    .welcome-copy {
        margin: 0 0 26px;
        color: var(--muted);
        max-width: 640px;
        font-size: 1.05rem;
        line-height: 1.55;
    }

    .starter-label {
        margin: 0 0 10px;
        color: #526158;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.09em;
        text-transform: uppercase;
    }

    .team-intro {
        margin: 0 0 1rem;
        padding: 1rem 1.15rem;
        border: 1px solid #d5e3d7;
        border-radius: 14px;
        background: linear-gradient(120deg, #edf5ee, #fff 76%);
    }

    .team-intro-title {
        margin: 0 0 0.25rem;
        color: #103a2a;
        font-size: 1.1rem;
        font-weight: 700;
        letter-spacing: -0.02em;
    }

    .team-intro-copy {
        margin: 0;
        color: #526158;
        font-size: 0.92rem;
        line-height: 1.5;
    }

    .team-step-label {
        margin: 0.7rem 0 0.35rem;
        color: #174b36;
        font-size: 0.8rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }

    .team-roster-count {
        margin: 0 0 0.5rem;
        color: #69756e;
        font-size: 0.82rem;
    }

    .team-strength-label {
        margin: 0.65rem 0 0.25rem;
        color: #34463a;
        font-size: 0.82rem;
        font-weight: 700;
    }

    [data-testid="stChatMessage"] {
        gap: 12px;
        padding: 1rem 1.1rem;
        border: 1px solid var(--line);
        border-radius: 16px;
        background: var(--paper-raised);
        box-shadow: 0 12px 32px var(--shadow);
    }

    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {
        line-height: 1.6;
    }

    .conversation-label {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
        color: var(--green-bright);
        font-size: 0.68rem;
        font-weight: 800;
        letter-spacing: 0.12em;
        text-transform: uppercase;
    }

    .conversation-label::before {
        content: "";
        width: 18px;
        height: 2px;
        border-radius: 2px;
        background: var(--green);
    }

    .user-turn-label {
        color: #87958c;
    }

    .source-badge {
        display: inline-block;
        margin-top: 10px;
        padding: 5px 8px;
        border: 1px solid var(--line);
        border-radius: 999px;
        color: var(--muted);
        background: var(--paper-soft);
        font-size: 0.72rem;
    }

    .validation-badge {
        display: inline-block;
        margin-left: 6px;
        margin-top: 10px;
        padding: 5px 8px;
        border: 1px solid #4f623f;
        border-radius: 999px;
        color: var(--green-bright);
        font-size: 0.72rem;
    }

    .analysis-cockpit {
        margin-bottom: 12px;
        padding: 14px;
        border: 1px solid var(--line);
        border-radius: 16px;
        background:
            radial-gradient(circle at 100% 0%, rgba(185, 220, 69, 0.10), transparent 42%),
            var(--paper-raised);
    }

    .cockpit-heading {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 8px;
    }

    .cockpit-heading h2 {
        margin: 2px 0 0;
        color: var(--ink);
        font-size: 1.05rem;
        letter-spacing: -0.03em;
    }

    .cockpit-eyebrow,
    .cockpit-card-label {
        margin: 0;
        color: var(--muted);
        font-size: 0.64rem;
        font-weight: 800;
        letter-spacing: 0.11em;
        text-transform: uppercase;
    }

    .cockpit-status {
        padding: 5px 7px;
        border: 1px solid #53633e;
        border-radius: 999px;
        color: var(--green-bright);
        background: var(--paper-soft);
        font-size: 0.62rem;
        font-weight: 800;
        text-transform: uppercase;
    }

    .cockpit-card {
        margin-bottom: 10px;
        padding: 12px;
        border: 1px solid var(--line);
        border-radius: 14px;
        background: var(--paper-raised);
    }

    .cockpit-card-title {
        margin: 6px 0 3px;
        color: var(--ink);
        font-size: 0.92rem;
        font-weight: 750;
    }

    .cockpit-query,
    .cockpit-footnote {
        margin: 5px 0 0;
        color: var(--muted);
        font-size: 0.78rem;
        line-height: 1.45;
        overflow-wrap: anywhere;
    }

    .cockpit-footnote {
        margin-top: 8px;
    }

    .data-status-row {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 8px;
        color: var(--ink);
        font-size: 0.78rem;
        font-weight: 700;
    }

    .data-dot {
        width: 8px;
        height: 8px;
        flex: 0 0 8px;
        border-radius: 50%;
        background: #e0a43a;
    }

    .data-dot.connected {
        background: var(--green);
        box-shadow: 0 0 8px rgba(185, 220, 69, 0.55);
    }

    .data-dot.offline {
        background: #dd6b61;
    }

    [data-testid="stMetric"] {
        padding: 10px;
        border: 1px solid var(--line);
        border-radius: 12px;
        background: var(--paper-raised);
    }

    [data-testid="stMetricLabel"] p {
        color: var(--muted) !important;
        font-size: 0.68rem !important;
    }

    [data-testid="stMetricValue"] {
        color: var(--ink) !important;
    }

    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        border-color: #3c4b40;
        background: var(--green-soft);
        color: var(--ink) !important;
        box-shadow: none;
    }

    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"],
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] p {
        color: var(--ink) !important;
    }

    [data-testid="stChatInput"] {
        border: 1px solid #3b4a41;
        border-radius: 18px;
        background: var(--paper-raised);
        box-shadow: 0 12px 38px rgba(0, 0, 0, 0.28);
    }

    [data-testid="stChatInput"]:focus-within {
        border-color: var(--green);
        box-shadow: 0 0 0 3px rgba(185, 220, 69, 0.13), 0 12px 38px rgba(0, 0, 0, 0.28);
    }

    [data-testid="stChatInput"] textarea,
    [data-testid="stChatInput"] textarea:focus {
        background-color: var(--paper-raised) !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
        caret-color: var(--green);
        font-size: 1rem;
        opacity: 1 !important;
    }

    [data-testid="stChatInput"] textarea::placeholder,
    [data-testid="stChatInput"] textarea::-webkit-input-placeholder {
        color: var(--muted) !important;
        -webkit-text-fill-color: var(--muted) !important;
        opacity: 1 !important;
    }

    [data-testid="stChatInput"] button {
        color: #10150e;
        border-radius: 11px;
        background: var(--green);
    }

    [data-testid="stChatInput"] button:hover {
        background: var(--green-bright);
    }

    [data-testid="stButton"] button {
        min-height: 44px;
        border: 1px solid var(--line);
        border-radius: 12px;
        background: var(--paper-raised);
        color: var(--ink);
        font-size: 0.9rem;
        transition: border-color 120ms ease, background 120ms ease, transform 120ms ease;
    }

    [data-testid="stButton"] button:hover {
        border-color: var(--green-dark);
        background: var(--green-soft);
        color: var(--green-bright);
        transform: translateY(-1px);
    }

    :focus-visible {
        outline: 2px solid var(--green);
        outline-offset: 3px;
    }

    @media (max-width: 600px) {
        .block-container {
            padding: 1.35rem 1rem 6rem;
        }

        .brand-bar {
            margin-bottom: 24px;
            padding-bottom: 18px;
            align-items: flex-start;
        }

        .brand-title {
            font-size: 1.35rem;
        }

        .brand-subtitle {
            max-width: 210px;
            line-height: 1.35;
        }

        .system-status {
            display: none;
        }

        [data-testid="stChatMessage"] {
            padding: 0.85rem 0.9rem;
        }

        [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
        }

        [data-testid="stColumn"] {
            width: 100% !important;
            flex: 1 1 100% !important;
        }

        [data-testid="stButton"] button {
            min-height: 46px;
        }

        [data-testid="stChatInput"] {
            border-radius: 15px;
        }

        .analysis-cockpit {
            margin-top: 18px;
        }

        .welcome-title {
            font-size: 2.15rem;
        }

        [data-testid="stSidebar"] {
            min-width: 230px;
        }
    }

    @media (min-width: 601px) and (max-width: 900px) {
        .block-container {
            padding-left: 1.25rem;
            padding-right: 1.25rem;
        }

        [data-testid="stColumn"] {
            min-width: 180px;
        }
    }

    button, input, textarea, [role="button"] {
        outline-offset: 3px;
    }

    [data-testid="stChatInput"] textarea {
        min-height: 48px;
    }

    [data-testid="stChatInput"] button,
    [data-testid="stPopover"] button {
        min-width: 44px;
        min-height: 44px;
    }

    [data-testid="stSidebar"] [data-testid="stButton"] button {
        min-height: 44px;
        text-align: left;
    }

    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        border-left: 3px solid var(--green);
    }

    [data-testid="stSidebar"] [role="radiogroup"] label {
        min-height: 44px;
        align-items: center;
    }

    .quick-action-label {
        margin: 18px 0 7px;
        color: var(--muted);
        font-size: 0.68rem;
        font-weight: 800;
        letter-spacing: 0.11em;
        text-transform: uppercase;
    }

    [data-testid="stChatMessage"] {
        animation: card-enter 220ms ease-out both;
    }

    .cockpit-card,
    .analysis-cockpit {
        animation: panel-enter 240ms ease-out both;
    }

    [data-testid="stChatInput"] {
        transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
        border: 2px solid var(--green) !important;
        box-shadow: 0 12px 44px rgba(185, 220, 69, 0.16), 0 12px 38px rgba(0, 0, 0, 0.28) !important;
    }

    [data-testid="stChatInput"]:focus-within {
        transform: translateY(-1px);
    }

    [data-testid="stColumn"]:has(.chat-workspace-marker) {
        padding: 14px;
        border: 1px solid #53633e;
        border-radius: 18px;
        background:
            radial-gradient(circle at 8% 0%, rgba(185, 220, 69, 0.09), transparent 30%),
            var(--paper-raised);
        box-shadow: 0 18px 52px rgba(0, 0, 0, 0.22);
    }

    .chat-workspace-marker {
        display: flex;
        align-items: center;
        gap: 9px;
        margin: -2px 0 12px;
        padding-bottom: 10px;
        border-bottom: 1px solid var(--line);
        color: var(--ink);
        font-size: 0.78rem;
        font-weight: 850;
        letter-spacing: 0.12em;
        text-transform: uppercase;
    }

    .chat-workspace-marker::before {
        content: "";
        width: 9px;
        height: 9px;
        border-radius: 50%;
        background: var(--green);
        box-shadow: 0 0 12px rgba(185, 220, 69, 0.72);
    }

    .welcome-title {
        margin-top: 4px;
        margin-bottom: 4px;
        font-size: clamp(1.65rem, 3vw, 2.35rem) !important;
    }

    .welcome-copy {
        margin-bottom: 12px !important;
    }

    .starter-label {
        margin-bottom: 6px;
    }

    [data-testid="stSpinner"] {
        color: var(--green-bright) !important;
    }

    @keyframes card-enter {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }

    @keyframes panel-enter {
        from { opacity: 0; transform: translateX(6px); }
        to { opacity: 1; transform: translateX(0); }
    }

    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            scroll-behavior: auto !important;
            animation: none !important;
            transition-duration: 0.01ms !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if not st.session_state.dark_theme:
    st.markdown(
        """
        <style>
        :root {
            color-scheme: light;
            --green: #174b36;
            --green-bright: #256d4d;
            --green-dark: #103a2a;
            --green-soft: #e8f1e9;
            --ink: #202923;
            --muted: #69756e;
            --paper: #f3f5ef;
            --paper-raised: #ffffff;
            --paper-soft: #f7f8f3;
            --line: #d9e1d7;
            --sidebar: #edf1e9;
            --shadow: rgba(26, 52, 37, 0.08);
        }
        html, body, [data-testid="stAppViewContainer"], .stApp {
            background: var(--paper) !important;
            color: var(--ink) !important;
        }
        .stApp p, .stApp label,
        .stApp [data-testid="stMarkdownContainer"] { color: var(--ink) !important; }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stChatMessage"], [data-testid="stChatInput"] {
            background: var(--paper-raised) !important;
            border-color: var(--line) !important;
        }
        [data-testid="stChatInput"] textarea,
        [data-testid="stChatInput"] textarea:focus {
            background: var(--paper-raised) !important;
            color: var(--ink) !important;
            -webkit-text-fill-color: var(--ink) !important;
        }
        [data-testid="stSidebar"] * { color: var(--ink) !important; }
        .brand-title, .welcome-title { color: var(--ink) !important; }
        .brand-subtitle, .welcome-copy { color: var(--muted) !important; }
        .brand-mark { color: white !important; }
        [data-testid="stChatInput"] button { color: white !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )

if page != "Team Builder":
    st.markdown(
        """
        <style>
        [data-testid="stExpander"]:has(.team-intro) {
            display: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <header class="brand-bar" role="banner" aria-label="VPO CricAI">
        <div class="brand-lockup">
            <div class="brand-mark" aria-hidden="true">🏏</div>
            <div>
                <p class="brand-title">VPO CricAI</p>
                <p class="brand-subtitle">Apartment cricket, answered from the scorebook</p>
            </div>
        </div>
        <div class="system-status" role="status" aria-live="polite">Scorebook online</div>
    </header>
    """,
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []

if "suggested_question" not in st.session_state:
    st.session_state.suggested_question = None


def choose_question(question):
    st.session_state.suggested_question = question


def ask_for_profile():
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": "Which player profile do you want? Please enter a player name.",
        }
    )


def ask_for_comparison():
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": "Which players should I compare? Please enter two or more names separated by commas.",
        }
    )


if page == "__never_show_welcome_on_chat__" and not st.session_state.messages:
    st.markdown('<h1 class="welcome-title">Cricket, ask naturally.</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="welcome-copy">Ask about matches, player profiles, rankings, or balanced teams.</p>',
        unsafe_allow_html=True,
    )
    st.markdown('<p class="starter-label">Try a conversation starter</p>', unsafe_allow_html=True)
    starter_categories = {
        "Matches": ("What was the latest match score?", "Show the batting scorecard for the latest match"),
        "Leaderboards": ("Who are the top five scorers?", "Show the top five wicket takers"),
    }
    for category, questions in starter_categories.items():
        with st.expander(category, expanded=False):
            for question_text in questions:
                st.button(
                    question_text,
                    key=f"suggestion_{question_text}",
                    use_container_width=True,
                    on_click=choose_question,
                    args=(question_text,),
                )
    with st.expander("Players", expanded=False):
        st.button(
            "Ask for a player profile",
            key="ask_for_player_profile",
            use_container_width=True,
            on_click=ask_for_profile,
        )
        st.button(
            "Compare players",
            key="ask_for_player_comparison",
            use_container_width=True,
            on_click=ask_for_comparison,
        )

with st.expander("🏏 Build balanced teams", expanded=(page == "Team Builder")):
    st.markdown(
        '<div class="team-intro">'
        '<p class="team-intro-title">A fair split starts with your available players</p>'
        '<p class="team-intro-copy">Choose your group, select who is playing, and set the team size. We’ll balance the teams using recorded batting, bowling, fielding, and experience. No roles are assumed.</p>'
        '</div>',
        unsafe_allow_html=True,
    )
    try:
        groups = get_groups()
        if not groups:
            st.info("No cricket groups are available.")
        else:
            group_by_label = {
                f"{group['name']} (group {group['id']})": group
                for group in groups
            }
            st.markdown('<p class="team-step-label">1 · Choose your group</p>', unsafe_allow_html=True)
            selected_group_label = st.selectbox(
                "Cricket group",
                list(group_by_label),
                key="team_group",
            )
            selected_group = group_by_label[selected_group_label]
            available_players = get_group_players(selected_group["id"])
            if not available_players:
                st.info("This group has no active players available.")
            else:
                st.markdown('<p class="team-step-label">2 · Select who’s available</p>', unsafe_allow_html=True)
                player_by_label = {
                    f"{player['name']}" + (" · guest" if player["is_guest"] else ""): player
                    for player in available_players
                }
                selected_player_labels = st.multiselect(
                    "Available players",
                    list(player_by_label),
                    key=f"team_players_{selected_group['id']}",
                    help="Active regular and guest players from the selected group.",
                )
                selected_players = [
                    player_by_label[label] for label in selected_player_labels
                ]
                selected_count = len(selected_players)
                st.caption(f"{selected_count} players selected")
                if selected_count < 2:
                    st.info("Pick at least two players to get started. You can include active guests too.")
                else:
                    st.markdown('<p class="team-step-label">3 · Set your team size</p>', unsafe_allow_html=True)
                    team_columns = st.columns(2)
                    team_count = team_columns[0].number_input(
                        "Number of teams",
                        min_value=2,
                        max_value=min(6, selected_count),
                        value=2,
                        step=1,
                        key=f"team_count_{selected_group['id']}_{selected_count}",
                    )
                    players_per_team = team_columns[1].number_input(
                        "Players per team",
                        min_value=1,
                        max_value=selected_count,
                        value=max(1, selected_count // team_count),
                        step=1,
                        key=f"players_per_team_{selected_group['id']}_{selected_count}_{team_count}",
                    )
                    validation_error = validate_team_counts(
                        selected_count,
                        int(team_count),
                        int(players_per_team),
                    )
                    if validation_error:
                        required_count = int(team_count) * int(players_per_team)
                        st.warning(
                            f"Your setup needs {required_count} players ({int(team_count)} teams × "
                            f"{int(players_per_team)} players). You have {selected_count} selected. "
                            "Adjust the selection or team size to continue."
                        )
                    elif st.button(
                        "Build my teams",
                        key=f"generate_balanced_teams_{selected_group['id']}_{selected_count}",
                        type="primary",
                    ):
                        try:
                            player_stats = get_player_team_stats(
                                selected_group["id"],
                                [
                                    [int(player_id) for player_id in player["player_ids"].split(",")]
                                    if player["is_guest"] else player["id"]
                                    for player in selected_players
                                ],
                            )
                            teams = generate_balanced_teams(
                                player_stats,
                                int(team_count),
                                int(players_per_team),
                            )
                            columns = st.columns(min(3, int(team_count)))
                            for index, team in enumerate(teams):
                                with columns[index % len(columns)]:
                                    with st.container(border=True):
                                        st.markdown(f"### Team {index + 1}")
                                        st.markdown(
                                            f'<p class="team-roster-count">{len(team["players"])} players</p>',
                                            unsafe_allow_html=True,
                                        )
                                        for player in team["players"]:
                                            guest_label = " · guest" if player["is_guest"] else ""
                                            st.markdown(f"- {player['name']}{guest_label}")
                                        batting = team["batting_strength"]
                                        bowling = team["bowling_strength"]
                                        fielding = team["fielding_strength"]
                                        experience = team["experience_strength"]
                                        st.markdown('<p class="team-strength-label">Strength snapshot</p>', unsafe_allow_html=True)
                                        strength_lines = [
                                            ("Batting", batting),
                                            ("Bowling", bowling),
                                            ("Fielding", fielding),
                                            ("Experience", experience),
                                        ]
                                        for label, score in strength_lines:
                                            value = f"{score:.0f}/100" if score is not None else "Not enough data"
                                            st.markdown(f"**{label}** · {value}")
                                        st.caption(f"Overall balance score · {team['overall_strength']:.1f}/100")
                            team_export_lines = ["VPO CricAI balanced teams", ""]
                            for index, team in enumerate(teams):
                                team_export_lines.append(f"Team {index + 1}")
                                for player in team["players"]:
                                    guest_label = " (guest)" if player["is_guest"] else ""
                                    team_export_lines.append(
                                        f"- {player['name']}{guest_label}"
                                    )
                                team_export_lines.append(
                                    f"Overall balance score: {team['overall_strength']:.1f}/100"
                                )
                                team_export_lines.append("")
                            st.download_button(
                                "Download teams",
                                "\n".join(team_export_lines),
                                file_name="cricai-teams.txt",
                                mime="text/plain",
                                use_container_width=True,
                            )
                            overall_scores = [team["overall_strength"] for team in teams]
                            spread = max(overall_scores) - min(overall_scores)
                            st.markdown("### How close is the split?")
                            if spread <= 5:
                                st.success("These teams are closely matched using the history available for this group.")
                            else:
                                st.info(
                                    f"The teams’ overall scores are {spread:.1f} points apart. "
                                    "That’s a relative guide for this selection, not a prediction of the match."
                                )
                            st.caption(
                                "Scores compare available batting, bowling, fielding, and match experience within your selection. "
                                "More matches increase confidence; missing stats stay unscored, and player roles aren’t inferred."
                            )
                        except Exception as error:
                            logger.exception("Could not generate balanced teams")
                            st.error(f"I couldn't generate the teams: {error}")
    except Exception as error:
        logger.exception("Could not load team generator data")
        st.error(f"I couldn't load available players: {error}")

if page == "Team Builder":
    st.stop()


def parse_assistant_metadata(content):
    tools_match = re.search(
        r"\*\*Database tools used:\*\*\s*(.+?)(?:\r?\n|$)",
        content,
    )
    validation_match = re.search(
        r"\*\*DeepEval validation:\*\*\s*(.+?)(?:\r?\n|$)",
        content,
    )
    main = re.sub(
        r"\n*\n*\*\*Database tools used:\*\*[^\n]*(?:\r?\n|$)",
        "",
        content,
    ).strip()
    main = re.sub(
        r"\n*\n*\*\*DeepEval validation:\*\*[^\n]*(?:\r?\n|$)",
        "",
        main,
    ).strip()
    tools = tools_match.group(1).strip() if tools_match else None
    validation = validation_match.group(1).strip() if validation_match else None
    return main, tools, validation


chat_col, context_col = st.columns([3.15, 1], gap="large")

with chat_col:
    st.markdown(
        '<div class="chat-workspace-marker">Conversation workspace</div>',
        unsafe_allow_html=True,
    )
    for message_index, message in enumerate(st.session_state.messages):
        if message["role"] == "user":
            with st.chat_message("user"):
                st.markdown('<div class="conversation-label user-turn-label">You</div>', unsafe_allow_html=True)
                st.markdown(message["content"])
        else:
            main_answer, tools, validation = parse_assistant_metadata(message["content"])
            with st.chat_message("assistant"):
                st.markdown('<div class="conversation-label">CricAI analysis</div>', unsafe_allow_html=True)
                st.markdown(main_answer)
                if tools:
                    st.markdown(
                        f'<span class="source-badge">Evidence · {tools}</span>',
                        unsafe_allow_html=True,
                    )
                if validation:
                    st.markdown(
                        f'<span class="validation-badge">Validation · {validation}</span>',
                        unsafe_allow_html=True,
                    )
                action_columns = st.columns([1, 1, 3])
                with action_columns[0]:
                    with st.popover("Copy"):
                        st.code(main_answer, language=None)
                with action_columns[1]:
                    st.download_button(
                        "Download",
                        main_answer,
                        file_name="cricai-response.txt",
                        mime="text/plain",
                        key=f"history_download_{message_index}",
                    )

    st.markdown('<p class="quick-action-label">Quick actions</p>', unsafe_allow_html=True)
    quick_actions = (
        ("Latest score", "What was the latest match score?"),
        ("Top scorers", "Who are the top five scorers?"),
        ("Player profile", "Which player profile do you want?"),
        ("Teams", "Open the balanced team builder"),
    )
    quick_columns = st.columns(4)
    for index, (label, prompt) in enumerate(quick_actions):
        if quick_columns[index].button(label, key=f"quick_action_{index}", use_container_width=True):
            if prompt == "Open the balanced team builder":
                    st.session_state.current_page = "Team Builder"
                    st.rerun()
            st.session_state.suggested_question = prompt
            st.rerun()

    question = st.chat_input(
        "Ask about a match or player · try /match, /player, or /leaderboard",
        key="cricai_chat_input",
    )
    if question is None:
        question = st.session_state.suggested_question

    if question:
        st.session_state.suggested_question = None
        if not question.strip():
            st.warning("Please enter a question.")
        else:
            slash_commands = {
                    "/match": "Show the latest match score and a short summary",
                    "/player": "Which player profile do you want?",
                    "/leaderboard": "Who are the top five scorers?",
            }
            command = question.strip().lower()
            if command in slash_commands:
                    question = slash_commands[command]
            conversation_history = format_conversation_history(
                st.session_state.messages[-6:]
            )
            st.session_state.messages.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown('<div class="conversation-label user-turn-label">You</div>', unsafe_allow_html=True)
                st.markdown(question)

            with st.chat_message("assistant"):
                st.markdown('<div class="conversation-label">CricAI analysis</div>', unsafe_allow_html=True)
                loading_messages = [
                    "Checking the field… the stats are taking guard.",
                    "Consulting the scorebook. No appealing the numbers.",
                    "The data is running in from the boundary…",
                    "Asking the numbers for a quick single…",
                    "Crunching the stats. Drinks break not included.",
                ]
                with st.spinner(random.choice(loading_messages)):
                    answer = ask_cricket_agent(question, conversation_history)
                st.caption("Requests can take up to about 30 seconds.")

                def stream_answer(text):
                    for start in range(0, len(text), 50):
                        yield text[start:start + 50]

                main_answer, tools, validation = parse_assistant_metadata(answer)
                st.write_stream(stream_answer(main_answer))
                if tools:
                    st.markdown(
                        f'<span class="source-badge">Evidence · {tools}</span>',
                        unsafe_allow_html=True,
                    )
                if validation:
                    st.markdown(
                        f'<span class="validation-badge">Validation · {validation}</span>',
                        unsafe_allow_html=True,
                    )
                action_columns = st.columns([1.2, 1, 2.8])
                with action_columns[0]:
                    with st.popover("Copy / export"):
                        st.code(main_answer, language=None)
                        st.download_button(
                            "Download response",
                            main_answer,
                            file_name="cricai-response.txt",
                            mime="text/plain",
                            key=f"answer_download_{len(st.session_state.messages)}",
                            use_container_width=True,
                        )
                with action_columns[1]:
                    if st.button("Retry", key=f"answer_retry_{len(st.session_state.messages)}", use_container_width=True):
                        st.session_state.suggested_question = question
                        st.rerun()
            st.session_state.messages.append({"role": "assistant", "content": answer})
            st.markdown("**Keep exploring**")
            follow_up_columns = st.columns(3)
            follow_ups = (
                ("Compare another player", "Compare this player with another player"),
                ("Show recent matches", "Show this player's recent matches"),
                ("Explain the figures", "Explain the figures in your answer"),
            )
            for index, (label, question_text) in enumerate(follow_ups):
                if follow_up_columns[index].button(label, key=f"follow_up_{len(st.session_state.messages)}_{index}", use_container_width=True):
                    st.session_state.suggested_question = question_text
                    st.rerun()

with context_col:
    st.markdown('<div class="cockpit-marker"></div>', unsafe_allow_html=True)
    st.markdown(
        """
        <section class="analysis-cockpit">
            <div class="cockpit-heading">
                <div>
                    <p class="cockpit-eyebrow">Live workspace</p>
                    <h2>Analysis cockpit</h2>
                </div>
                <span class="cockpit-status">Ready</span>
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )

    recent_user_messages = [
        message["content"]
        for message in st.session_state.get("messages", [])
        if message["role"] == "user"
    ]
    active_query = recent_user_messages[-1] if recent_user_messages else "No active selection"
    query_lower = active_query.lower()
    if "team" in query_lower:
        query_type = "Team analysis"
    elif any(word in query_lower for word in ("player", "who is", "profile", "compare")):
        query_type = "Player analysis"
    elif any(word in query_lower for word in ("match", "score", "scorecard")):
        query_type = "Match analysis"
    else:
        query_type = "Cricket query"

    st.markdown(
        f"""
        <div class="cockpit-card">
            <p class="cockpit-card-label">Current context</p>
            <p class="cockpit-card-title">{query_type}</p>
            <p class="cockpit-query">{html.escape(active_query[:120])}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    recent_assistant_messages = [
        message["content"]
        for message in st.session_state.get("messages", [])
        if message["role"] == "assistant"
    ]
    latest_tools = None
    if recent_assistant_messages:
        _, latest_tools, _ = parse_assistant_metadata(recent_assistant_messages[-1])

    metric_columns = st.columns(2)
    metric_columns[0].metric("Messages", len(st.session_state.get("messages", [])))
    metric_columns[1].metric("Evidence", "Linked" if latest_tools else "Pending")

    evidence_text = (
        " · ".join(html.escape(tool.strip()) for tool in latest_tools.split(","))
        if latest_tools and latest_tools != "no database tool was used"
        else "No database tool linked yet"
    )
    st.markdown(
        f"""
        <div class="cockpit-card">
            <p class="cockpit-card-label">Evidence sources</p>
            <p class="cockpit-query">{evidence_text}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    database_configured = bool(os.getenv("DATABASE_PATH"))
    st.markdown(
        f"""
        <div class="cockpit-card">
            <p class="cockpit-card-label">Data status</p>
            <div class="data-status-row">
                <span class="data-dot {'connected' if database_configured else 'offline'}"></span>
                <span>{"SQLite configured" if database_configured else "SQLite not configured"}</span>
            </div>
            <p class="cockpit-footnote">Answers are grounded in the configured cricket database.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
