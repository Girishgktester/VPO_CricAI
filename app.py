import logging
import os
import random

import streamlit as st
from dotenv import load_dotenv

from agent import ask_cricket_agent, format_conversation_history
from team_data import get_group_players, get_groups, get_player_team_stats
from team_generator import generate_balanced_teams, validate_team_counts

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="VPO CricAI", page_icon="🏏", layout="centered")

if "dark_theme" not in st.session_state:
    st.session_state.dark_theme = False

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
        color-scheme: light;
        --green: #174b36;
        --green-dark: #103a2a;
        --green-soft: #e8f1e9;
        --ink: #202923;
        --muted: #69756e;
        --paper: #f5f5ef;
        --line: #dfe5dc;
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
        max-width: 880px;
        padding: 1.25rem 1.5rem 7.5rem;
    }

    .brand-bar {
        display: flex;
        align-items: center;
        gap: 14px;
        padding: 0 0 12px;
        border-bottom: 1px solid var(--line);
        margin-bottom: 18px;
    }

    .brand-mark {
        display: grid;
        width: 40px;
        height: 40px;
        flex: 0 0 40px;
        place-items: center;
        border-radius: 12px;
        background: var(--green);
        color: white;
        font-size: 21px;
    }

    .brand-title {
        margin: 0;
        color: var(--green-dark);
        font-size: 1.25rem;
        font-weight: 750;
        letter-spacing: -0.04em;
        line-height: 1.2;
    }

    .brand-subtitle {
        margin: 2px 0 0;
        color: var(--muted);
        font-size: 0.82rem;
    }

    .welcome-title {
        margin: 0 0 8px;
        color: var(--ink);
        font-size: clamp(1.7rem, 4vw, 2.25rem);
        font-weight: 720;
        letter-spacing: -0.045em;
        line-height: 1.15;
    }

    .welcome-copy {
        margin: 0 0 26px;
        color: var(--muted);
        font-size: 1rem;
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
        background: #fff;
        box-shadow: 0 2px 8px rgba(26, 52, 37, 0.035);
    }

    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {
        line-height: 1.6;
    }

    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        border-color: #dce8de;
        background: var(--green-soft);
        color: var(--ink) !important;
        box-shadow: none;
    }

    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"],
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] p {
        color: var(--ink) !important;
    }

    [data-testid="stChatInput"] {
        border: 1px solid #cbd8cc;
        border-radius: 17px;
        background: #fff;
        box-shadow: 0 8px 28px rgba(24, 54, 37, 0.09);
    }

    [data-testid="stChatInput"]:focus-within {
        border-color: var(--green);
        box-shadow: 0 0 0 3px rgba(23, 75, 54, 0.13), 0 8px 28px rgba(24, 54, 37, 0.08);
    }

    [data-testid="stChatInput"] textarea,
    [data-testid="stChatInput"] textarea:focus {
        background-color: #fff !important;
        color: #202923 !important;
        -webkit-text-fill-color: #202923 !important;
        caret-color: #174b36;
        font-size: 1rem;
        opacity: 1 !important;
    }

    [data-testid="stChatInput"] textarea::placeholder,
    [data-testid="stChatInput"] textarea::-webkit-input-placeholder {
        color: #526158 !important;
        -webkit-text-fill-color: #526158 !important;
        opacity: 1 !important;
    }

    [data-testid="stChatInput"] button {
        color: white;
        border-radius: 11px;
        background: var(--green);
    }

    [data-testid="stChatInput"] button:hover {
        background: var(--green-dark);
    }

    [data-testid="stButton"] button {
        min-height: 44px;
        border: 1px solid var(--line);
        border-radius: 12px;
        background: rgba(255, 255, 255, 0.75);
        color: #34463a;
        font-size: 0.9rem;
        transition: border-color 120ms ease, background 120ms ease, transform 120ms ease;
    }

    [data-testid="stButton"] button:hover {
        border-color: #8da995;
        background: #fff;
        color: var(--green-dark);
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
        }

        .brand-title {
            font-size: 1.35rem;
        }

        [data-testid="stChatMessage"] {
            padding: 0.85rem 0.9rem;
        }

        [data-testid="stSidebar"] {
            min-width: 230px;
        }
    }

    button, input, textarea, [role="button"] {
        outline-offset: 3px;
    }

    [data-testid="stSidebar"] [role="radiogroup"] label {
        min-height: 44px;
        align-items: center;
    }

    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            scroll-behavior: auto !important;
            transition-duration: 0.01ms !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if st.session_state.dark_theme:
    st.markdown(
        """
        <style>
        html, body, [data-testid="stAppViewContainer"], .stApp {
            background: #111914 !important;
            color: #edf4ef !important;
        }
        .stApp p, .stApp label,
        .stApp [data-testid="stMarkdownContainer"] { color: #edf4ef !important; }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stChatMessage"], [data-testid="stChatInput"] {
            background: #1b251f !important;
            border-color: #405246 !important;
        }
        [data-testid="stChatInput"] textarea,
        [data-testid="stChatInput"] textarea:focus {
            background: #1b251f !important;
            color: #edf4ef !important;
            -webkit-text-fill-color: #edf4ef !important;
        }
        .brand-title, .welcome-title { color: #d7eadc !important; }
        .brand-subtitle, .welcome-copy { color: #b7c5ba !important; }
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
    <header class="brand-bar">
        <div class="brand-mark" aria-hidden="true">🏏</div>
        <div>
            <p class="brand-title">VPO CricAI</p>
            <p class="brand-subtitle">Your apartment cricket, answered from the scorebook</p>
        </div>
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


if not st.session_state.messages:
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
        with st.expander(category, expanded=(category == "Matches")):
            for question_text in questions:
                st.button(
                    question_text,
                    key=f"suggestion_{question_text}",
                    use_container_width=True,
                    on_click=choose_question,
                    args=(question_text,),
                )
    with st.expander("Players"):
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

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask about a match or player")
if question is None:
    question = st.session_state.suggested_question

if question:
    st.session_state.suggested_question = None
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        conversation_history = format_conversation_history(
            st.session_state.messages[-6:]
        )
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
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

            st.write_stream(stream_answer(answer))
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
