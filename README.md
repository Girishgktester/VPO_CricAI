# VPO CricAI V1

A small, beginner-friendly cricket assistant. Streamlit collects a question, a LangChain agent chooses one of four Python tools, and each tool runs a read-only SQL query against the existing SQLite database. The LLM summarizes the database results; it should not invent cricket statistics.

## Requirements

- Python 3.10 or newer
- An OpenAI API key
- The existing SQLite cricket database

## Setup

1. Open a terminal in this folder and create a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   On macOS or Linux, activate it with `source .venv/bin/activate`.

2. Install the packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env`, then edit the values:

   ```text
   OPENAI_API_KEY=your_actual_openai_api_key
   DATABASE_PATH=C:/path/to/your/cricket.db
   OPENAI_MODEL=gpt-6-luna
   DEEPEVAL_VALIDATION_ENABLED=false
   ```

   Use an absolute path to the existing database. The app opens it read-only and does not copy or modify it.
   `OPENAI_MODEL` is optional and defaults to `gpt-6-luna` when omitted.
   Set `DEEPEVAL_VALIDATION_ENABLED=true` to run optional answer-relevancy,
   faithfulness, hallucination, bias, and toxicity checks after agent responses.
   DeepEval uses retrieved tool output as context and adds a pass/review status to
   chat responses; it does not replace or rewrite the answer.

4. Start the chat app:

   ```bash
   streamlit run app.py
   ```

## Deployment

The repository is ready for Streamlit Community Cloud:

1. Sign in to Streamlit Community Cloud and create a new app from
   `Girishgktester/VPO_CricAI`.
2. Select `main` as the branch and `app.py` as the main file.
3. Add the required runtime values under **App settings → Secrets**, using the
   names from `.env.example` (such as `OPENAI_API_KEY` and `DATABASE_PATH`).
4. Ensure the configured database is available to the deployment environment;
   a machine-local `DATABASE_PATH` will not be accessible from a hosted server.

For a local production-style run:

```powershell
streamlit run app.py --server.address 0.0.0.0 --server.port 8765
```

## Example questions

- Who scored the most runs?
- What was the latest match and its score?
- What was the score of match 10?
- How many runs did Rahul score?
- Who are the top five scorers?

Player lookup uses an exact, case-insensitive name. If it cannot find that name, the tool suggests similar names where available. Match lookup searches for a partial match name and can show more than one matching match.

## How the files work

- `database.py` reads `DATABASE_PATH` and runs parameterized SQL using Python's built-in `sqlite3`.
- `tools.py` defines the four LangChain tools and handles missing results.
- `agent.py` builds a tool-calling LangChain agent using `OPENAI_MODEL` (default: `gpt-6-luna`).
- `app.py` displays the chat interface and conversation history in Streamlit.

The tools ignore matches marked `deleted`. Top scorers and player totals use batting-card run totals and aggregate across the remaining matches.

## DeepEval tests

Run the project-specific DeepEval tests with:

```bash
pytest deepeval_tests
```

The tests require `OPENAI_API_KEY` because DeepEval uses a judge model. They cover
answer relevance, faithfulness, hallucination, bias, and toxicity against explicit
cricket-data contexts.
"# VPO_CricAI" 
