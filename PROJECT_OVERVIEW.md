# CricAI Project Overview

## Purpose

CricAI (VPO CricAI) is a Streamlit-based cricket assistant for apartment/cricket-group data stored in SQLite. It provides:

- A conversational interface for match scores, player profiles, comparisons, leaderboards, team statistics, and batting scorecards.
- A LangChain/OpenAI tool-calling agent that retrieves facts from the SQLite database and summarizes them.
- A balanced-team generator that selects and divides available players from a cricket group.

The application is intended to ground answers in database records. It is not a general cricket knowledge or live-score service.

## Architecture

```text
Streamlit UI (app.py)
├── Cricket chat
│   ├── agent.py: creates LangChain tool-calling agent
│   ├── tools.py: cricket database tools
│   └── database.py: read-only SQLite access
└── Balanced team builder
    ├── team_data.py: groups and player/stat queries
    └── team_generator.py: scoring and deterministic team assignment

SQLite database (configured by DATABASE_PATH)
OpenAI API (configured by OPENAI_API_KEY)
```

## Runtime Flow

### Chat flow

1. Streamlit loads environment variables and renders the CricAI interface.
2. A user enters text or selects a starter question.
3. `ask_cricket_agent()` in [agent.py](agent.py) creates a fresh `AgentExecutor`.
4. The LangChain model receives the question and is allowed to call tools from [tools.py](tools.py).
5. Tools execute parameterized SQL through [database.py](database.py).
6. Database values are converted into text and returned to the model.
7. The model creates a natural-language answer based on the tool output.
8. Streamlit renders and stores the user/assistant messages in `st.session_state`.

The system prompt directs the model not to invent statistics or causes and to preserve tool-returned values. The tool-calling model configured in [agent.py](agent.py) is `gpt-6-luna` with the Responses API enabled.

### Recent conversation and source attribution

The chat keeps a simple, short conversation history in Streamlit session state. Before sending a question, [app.py](app.py) passes the six most recent messages to [agent.py](agent.py). The agent includes that history in the prompt so short follow-up questions such as "compare him" can use earlier context. If the subject is unclear, the prompt directs the model to ask for clarification instead of guessing.

Agent results include the database tools called during the answer. This is a simple source-attribution line for chat answers; it is not a detailed citation or query log.

The Streamlit chat displays completed answers in small text chunks using `st.write_stream`, giving a basic progressive-reading effect without adding a complex real-time agent-streaming implementation.

### Streamlit interface improvements

The interface includes sidebar navigation for chat, the team builder, and basic configuration/status information. Sidebar chat actions support clearing chat, retrying the last question, and downloading the conversation. The app also provides a dark-theme toggle, categorized starter prompts, team downloads, responsive mobile CSS, keyboard/focus styling, reduced-motion support, and a request timeout caption.

### Database access

[database.py](database.py) performs read-only SQLite access:

- Reads `DATABASE_PATH` from the environment.
- Expands and resolves the path.
- Verifies that the file exists.
- Builds a read-only SQLite URI using `mode=ro`.
- Uses `sqlite3.Row` and returns each result as a dictionary.
- Always closes the connection in `finally`.

SQL parameters are passed separately rather than interpolated for normal result queries. Some tools dynamically add `?` placeholders for ID lists and pass values as parameters.

### Balanced-team flow

1. [app.py](app.py) loads active cricket groups and active regular/guest players.
2. The user selects a group and available players.
3. The UI requires the selected count to exactly equal `number of teams × players per team`.
4. [team_data.py](team_data.py) queries historical batting, bowling, fielding, appearances, and recent form for the selected source IDs.
5. [team_generator.py](team_generator.py) converts available metrics into 0-100 percentile ratings.
6. Missing categories are not fabricated.
7. Reliability is applied as `matches / (matches + 5)` to temper small samples.
8. Players are sorted by overall strength and assigned deterministically to the currently lowest-total eligible team.
9. Streamlit shows rosters, category strengths, and the spread of overall team scores.

Guest records with the same lower-cased name can be grouped together in the team UI and historical-stat query. The UI represents such records as one guest option.

## Cricket Chat Tools

[tools.py](tools.py) registers these LangChain tools:

| Tool | Purpose |
| --- | --- |
| `get_latest_match` | Finds the latest non-deleted match and its innings totals. |
| `get_match_score` | Exact-match lookup first, then partial-name lookup, for match scores and results. |
| `get_player_stats` | Narrow batting totals and strike rate for an exactly matched player; suggests close names if exact lookup fails. |
| `get_player_coaching_stats` | Comprehensive batting, bowling, fielding, milestones, appearances, and recent-match profile for one exact player. |
| `get_top_scorers` | Leaderboards for runs, wickets, highest score, average, strike rate, fours, sixes, ducks, catches, run-outs, best bowling figures, economy, and wides. |
| `compare_players` | Compares two or more comma-separated exact player names across batting, bowling, and fielding figures. |
| `get_team_stats` | Returns named-side appearances and recent recorded match/innings information. |
| `get_batting_scorecard` | Returns a Markdown batting scorecard for the latest or named match and optional innings. |

Tools generally:

- Exclude matches marked `deleted`.
- Return clear missing/not-found messages rather than invented values.
- Format database-derived values for the agent.
- Catch and log query/tool errors and return an explanatory string.

Database expected by the tools

The SQL is written against a pre-existing schema that includes concepts/tables such as `cricket_matches`, `innings`, `batting_cards`, `bowling_cards`, `balls`, `users`, `match_players`, `milestones`, `groups`, and likely related lookup/data tables. The repository does not include a schema creation/migration script or database fixture, so the external SQLite database is required and its exact schema must match the queries.

## Team-Generator Data and Scoring

[team_data.py](team_data.py):

- `get_groups()` loads non-deleted groups.
- `get_group_players(group_id)` loads active players and combines guest records by lower-cased name.
- `get_player_team_stats(group_id, player_ids)` aggregates data for selected IDs and guest aliases.

[team_generator.py](team_generator.py):

- Validates exact roster/team-size compatibility.
- Computes:
  - Runs per match
  - Batting average, with unknown dismissal statuses guarded
  - Strike rate
  - Wickets per match
  - Bowling economy
  - Recent batting runs
  - Recent bowling wickets
  - Fielding dismissals per match
- Converts metrics among the selected players to percentile ratings.
- Uses lower-is-better handling for bowling economy.
- Uses category averages for batting, bowling, and fielding.
- Applies experience and overall reliability adjustments.
- Generates equal-size teams in deterministic strongest-first order.

Team balance is a guide based on available history, not a prediction of match outcome.

## Streamlit UI

[app.py](app.py):

- Uses a polished light-green apartment-cricket theme and custom CSS.
- Provides a branded header and welcome area.
- Offers starter questions.
- Maintains chat history in Streamlit session state.
- Includes an expandable balanced-team builder.
- Shows loading/spinner copy while the agent runs.
- Handles group, roster, team-generation, and agent errors with Streamlit messages.

The UI is designed for desktop and mobile widths, with high-contrast input text and reduced-motion support.

## Project Files

| File | Role |
| --- | --- |
| [app.py](app.py) | Streamlit user interface, chat state, team-builder UI. |
| [agent.py](agent.py) | Environment/model/agent setup and question invocation. |
| [tools.py](tools.py) | LangChain cricket tools and SQL. |
| [database.py](database.py) | Read-only SQLite connection and query runner. |
| [team_data.py](team_data.py) | Group/roster/team-stat SQL. |
| [team_generator.py](team_generator.py) | Team-count validation, player scoring, and assignment. |
| [requirements.txt](requirements.txt) | Runtime Python dependencies. |
| [README.md](README.md) | Basic setup and usage documentation. |
| [.env.example](.env.example) | Environment-variable template. |
| [.gitignore](.gitignore) | Ignores `.env`, virtual environments, and Python caches. |
| [tests/](tests/) | Unit tests for tools and team features. |

## Dependencies

[requirements.txt](requirements.txt) contains:

- `langchain>=0.3,<1.0`
- `langchain-openai>=0.3,<1.0`
- `streamlit>=1.40,<2.0`
- `python-dotenv>=1.0,<2.0`

The code also uses Python standard-library modules including `sqlite3`, `pathlib`, `urllib.parse`, `statistics`, `logging`, `os`, and `random`.

Python 3.10+ is documented in [README.md](README.md). The repository currently includes a local Windows `.venv` directory, but virtual environments should not normally be committed.

## Configuration

Create `.env` from [.env.example](.env.example):

```text
OPENAI_API_KEY=your_key
DATABASE_PATH=path_to_database
```

- `OPENAI_API_KEY` is required to construct the chat model.
- `DATABASE_PATH` must point to an existing SQLite database.
- The application opens this database read-only and does not copy or modify it.
- The repository `.env` is ignored by Git. Never commit API keys or credentials.

In the current environment, the `.env` file exists, but the configured database path was not available to the inspection process. Verify and update `DATABASE_PATH` before running database-dependent features.

## Setup and Run

From the project directory on Windows:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with an OpenAI key and valid database path
streamlit run app.py
```

For macOS/Linux, activation is:

```bash
source .venv/bin/activate
```

The README's documented model name differs from [agent.py](agent.py): the README mentions `gpt-4o-mini`, while the implementation currently configures `gpt-6-luna`.

## Tests

Tests use `unittest` and mocks:

- [tests/test_tools.py](tests/test_tools.py): player stats, coaching profiles, leaderboards/comparisons/team tools/scorecards where applicable.
- [tests/test_team_generator.py](tests/test_team_generator.py): count validation, reliability/scoring, deterministic assignment, and roster sizes.
- [tests/test_team_data.py](tests/test_team_data.py): group queries, guest grouping, selected-player behavior, and selected-group/source-ID SQL.

Run the suite:

```powershell
.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -p "test_*.py"
```

Tests mock `run_query` in many cases so they do not require the external database. Tests that exercise the real Streamlit app or live OpenAI API are not evident in the repository.

## Example Questions

- Who scored the most runs?
- What was the latest match and score?
- What was match 10's score?
- How many runs did Rahul score?
- Show the top five scorers.
- Show the top five wicket takers.
- Compare Rahul, Amit, and Kiran.
- Give me a complete profile for Rahul.
- Show the batting scorecard for the latest match.
- What is Team Panthers' recent record?

## Observed Project State and Caveats

- This is an application prototype backed by an external SQLite database; no database/schema/data file is present in the repository root.
- [README.md](README.md) says the database is “existing,” and `DATABASE_PATH` must point to it.
- The README's tool description is older and narrower than the implementation (the project now includes player profiles, leaderboards, comparisons, teams, scorecards, and balanced-team generation).
- [agent.py](agent.py) catches broad exceptions and returns a generic answer. It logs the full exception for diagnostics.
- Database and external-service failures may affect chat and team features differently.
- Leaderboards and rate categories may have minimum-sample rules implemented in SQL/tool formatting.
- The team builder is based on historical/relative scores and missing categories remain unscored.
- Optional runtime DeepEval answer-relevancy, faithfulness, hallucination, bias, and toxicity validation is available behind `DEEPEVAL_VALIDATION_ENABLED=true`; project-specific DeepEval pytest cases are in `deepeval_tests/`.
- `.commandcode/taste/taste.md` contains repository/user coding preferences, not application runtime code.

## Developer Preferences

Repository-local preferences recorded in [.commandcode/taste/taste.md](.commandcode/taste/taste.md) include:

- Simple, readable, beginner-friendly solutions.
- Minimal changes that preserve architecture.
- Polished, accessible UI with playful but clear copy.
- Direct SQLite/SQL for structured factual queries.
- Deterministic calculations and evidence-grounded LLM summaries.
- Multi-factor, explainable team scoring with sample-size reliability.
- Non-destructive handling of source data.
- The `gpt-6-luna` model for this project.
