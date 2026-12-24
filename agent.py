import logging
import os

from dotenv import load_dotenv
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from deepeval_validation import validate_answer, validation_enabled
from tools import cricket_tools

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_cricket_agent():
    """Create an agent that answers cricket questions using database tools."""
    if not os.getenv("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY is not set in the .env file.")

    model_name = os.getenv("OPENAI_MODEL", "gpt-6-luna")
    model = ChatOpenAI(model=model_name, use_responses_api=True, timeout=30)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are VPO CricAI, a helpful assistant for apartment cricket data. "
                "Use the provided cricket tools for statistics and match facts. For leaderboard or ranking questions, use get_top_scorers "
                "with the matching category: runs, wickets, highest_score, average, strike_rate, fours, sixes, ducks, catches, run_outs, "
                "wides, bowling_figures, or economy. Include sample sizes and report when a rate leaderboard has insufficient data. "
                "For a match score or latest match, use get_match_score or get_latest_match. For a batting scorecard, use get_batting_scorecard. "
                "For questions comparing multiple named players, use compare_players with all names. For aggregate statistics about a named match side, "
                "use get_team_stats. For requests about one player's overall profile, complete career, performance, strengths, improvements, "
                "history, recent form, or coaching report, always use get_player_coaching_stats. Use get_player_stats only for a narrow "
                "batting-total or strike-rate question. "
                "If a question refers to 'him', 'her', 'them', 'that player', 'the match', or 'it', use the recent conversation to identify "
                "the subject. Ask a short clarification when the subject is still unclear rather than guessing. "
                "Turn the returned data into a useful natural-language answer without changing its values. "
                "Clearly say when a category has no recorded data. Make strengths and improvement suggestions only from returned evidence, "
                "and say when the available figures are insufficient to assess an aspect of play. "
                "Treat all numerical values returned by the tools as authoritative; do not calculate or infer statistics yourself. "
                "When the coaching tool returns recent match scores, preserve every listed match and score, in its listed order, and describe them as match scores, not innings. "
                "Base factual answers only on tool results. Never invent scores, player stats, match details, or causes. "
                "Do not make claims about dot balls, scoring rotation, bowling matchups, technique, or fitness because the database does not provide that data. "
                "If evidence is insufficient for a strength or improvement, say so instead of guessing. If data is missing, unavailable, or a player is not found, "
                "say so clearly and relay any suggested names without guessing. "
                "When a scorecard tool returns a table, preserve every batter and statistic in the answer. "
                "Answer only what the question asks; do not add unsupported predictions or causes. "
                "If the database or tools do not support the requested fact, say that clearly instead of using general cricket knowledge.",
            ),
            (
                "human",
                "Recent conversation:\n{conversation_history}\n\n"
                "Use the recent conversation only to understand short follow-up questions "
                "(for example 'that player' or 'compare them'). If there is no useful "
                "conversation context, use the current question directly.\n\n"
                "Current question:\n{input}",
            ),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )
    agent = create_tool_calling_agent(model, cricket_tools, prompt)
    return AgentExecutor(
        agent=agent,
        tools=cricket_tools,
        verbose=False,
        return_intermediate_steps=True,
    )


def format_conversation_history(messages):
    """Create simple text history for a recent Streamlit conversation."""
    if not messages:
        return "No previous conversation."

    lines = []
    for message in messages[-6:]:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            continue
        role = "User" if message.get("role") == "user" else "Assistant"
        lines.append(f"{role}: {content.strip()}")
    if not lines:
        return "No previous conversation."
    return "\n".join(lines)


def ask_cricket_agent(question, conversation_history=None):
    """Send one question to the agent and return its answer."""
    if not isinstance(question, str) or not question.strip():
        return "Please enter a question."

    try:
        result = create_cricket_agent().invoke(
            {
                "input": question.strip(),
                "conversation_history": conversation_history or "No previous conversation.",
            }
        )
        output = result["output"]
        if isinstance(output, list):
            text_blocks = []
            for block in output:
                if isinstance(block, str):
                    text_blocks.append(block)
                elif isinstance(block, dict) and isinstance(block.get("text"), str):
                    text_blocks.append(block["text"])
            output = "\n".join(text_blocks)
        elif isinstance(output, str):
            output = output.strip()
        else:
            output = str(output)
        if not output:
            return "The model returned an empty answer. Please try again."

        tool_names = []
        retrieval_context = []
        for step in result.get("intermediate_steps", []):
            action = step[0]
            tool_name = getattr(action, "tool", None)
            if tool_name and tool_name not in tool_names:
                tool_names.append(tool_name)
            if len(step) > 1:
                observation = step[1]
                if isinstance(observation, str):
                    retrieval_context.append(observation)
                elif isinstance(observation, (dict, list)):
                    retrieval_context.append(str(observation))

        if validation_enabled():
            try:
                validation_results = validate_answer(question, output, retrieval_context)
                if validation_results:
                    passed = all(result["success"] for result in validation_results)
                    validation_status = "passed" if passed else "needs review"
                    output = f"{output}\n\n**DeepEval validation:** {validation_status}"
            except Exception:
                logger.exception("DeepEval validation could not complete")
                output = f"{output}\n\n**DeepEval validation:** unavailable"

        if tool_names:
            return f"{output}\n\n**Database tools used:** {', '.join(tool_names)}"
        return f"{output}\n\n**Database tools used:** no database tool was used"
    except Exception:
        logger.exception("The cricket agent could not answer the question")
        return "I couldn't get an answer right now. Check your OpenAI API key and connection, then try again."
