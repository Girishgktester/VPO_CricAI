import logging

from langchain.tools import tool

from database import run_query

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@tool
def get_latest_match() -> str:
    """Get the latest non-deleted match and its innings scores."""
    sql = """
        SELECT m.match_name, m.date, m.team1_name, m.team2_name, m.status, m.result,
               i.number AS innings, i.batting_team, i.total_runs, i.total_wickets
        FROM cricket_matches AS m
        LEFT JOIN innings AS i ON i.match_id = m.id
        WHERE LOWER(COALESCE(m.status, '')) != 'deleted'
          AND m.id = (
              SELECT id
              FROM cricket_matches
              WHERE LOWER(COALESCE(status, '')) != 'deleted'
              ORDER BY date DESC, created_at DESC, id DESC
              LIMIT 1
          )
        ORDER BY i.number
    """
    try:
        rows = run_query(sql)
        if not rows:
            return "No matches were found in the database."

        first = rows[0]
        answer = f"Latest match: {first['match_name']} ({first['date']})"
        for row in rows:
            team = row["team1_name"] if row["batting_team"] == 1 else row["team2_name"]
            answer += f"\nInnings {row['innings']} ({team}): {row['total_runs']} runs, {row['total_wickets']} wickets"
        if first["result"]:
            answer += f"\nResult: {first['result']}"
        return answer
    except Exception as error:
        logger.exception("Could not get the latest match")
        return f"I couldn't read the latest match: {error}"


@tool
def get_match_score(match_name: str) -> str:
    """Find a match by name and return its innings scores."""
    if not match_name.strip():
        return "Please provide a match name."

    sql = """
        SELECT m.id AS match_id, m.match_name, m.date, m.team1_name, m.team2_name, m.result,
               i.number AS innings, i.batting_team, i.total_runs, i.total_wickets
        FROM cricket_matches AS m
        LEFT JOIN innings AS i ON i.match_id = m.id
        WHERE LOWER(m.match_name) = LOWER(?)
          AND LOWER(COALESCE(m.status, '')) != 'deleted'
        ORDER BY m.date DESC, m.created_at DESC, i.number
    """
    try:
        search_name = match_name.strip()
        rows = run_query(sql, (search_name,))
        if not rows:
            partial_sql = sql.replace(
                "LOWER(m.match_name) = LOWER(?)",
                "LOWER(m.match_name) LIKE LOWER(?)",
            )
            rows = run_query(partial_sql, (f"%{search_name}%",))
        if not rows:
            return f"No match was found with a name containing '{match_name}'."

        answer = []
        current_match = None
        for row in rows:
            if row["match_id"] != current_match:
                current_match = row["match_id"]
                answer.append(f"{row['match_name']} ({row['date']})")
                if row["result"]:
                    answer.append(f"Result: {row['result']}")
            if row["innings"] is not None:
                team = row["team1_name"] if row["batting_team"] == 1 else row["team2_name"]
                answer.append(f"Innings {row['innings']} ({team}): {row['total_runs']} runs, {row['total_wickets']} wickets")
        return "\n".join(answer)
    except Exception as error:
        logger.exception("Could not get match score")
        return f"I couldn't read that match score: {error}"


@tool
def get_player_stats(player_name: str) -> str:
    """Get a player's batting totals and strike rate across non-deleted matches."""
    if not player_name.strip():
        return "Please provide a player name."

    sql = """
        SELECT u.name, SUM(b.runs) AS total_runs, SUM(b.balls) AS total_balls,
               SUM(b.fours) AS total_fours, SUM(b.sixes) AS total_sixes,
               COUNT(*) AS innings
        FROM users AS u
        JOIN batting_cards AS b ON b.player_id = u.id
        JOIN innings AS i ON i.id = b.innings_id
        JOIN cricket_matches AS m ON m.id = i.match_id
        WHERE LOWER(u.name) = LOWER(?)
          AND LOWER(COALESCE(m.status, '')) != 'deleted'
        GROUP BY u.id, u.name
        ORDER BY total_runs DESC
    """
    try:
        rows = run_query(sql, (player_name.strip(),))
        if not rows:
            name_rows = run_query(
                "SELECT DISTINCT name FROM users WHERE LOWER(name) LIKE LOWER(?) ORDER BY name LIMIT 10",
                (f"%{player_name.strip()}%",),
            )
            if name_rows:
                names = ", ".join(row["name"] for row in name_rows)
                return f"I couldn't find an exact player match for '{player_name}'. Did you mean: {names}?"
            return f"Player '{player_name}' was not found or has no recorded batting stats."

        answer = []
        for row in rows:
            runs = row["total_runs"]
            balls = row["total_balls"]
            fours = row["total_fours"]
            sixes = row["total_sixes"]
            strike_rate = f"{runs * 100 / balls:.2f}" if runs is not None and balls else "not available"
            answer.append(
                f"Player: {row['name']}\n"
                f"Runs: {runs if runs is not None else 'not recorded'}\n"
                f"Balls: {balls if balls is not None else 'not recorded'}\n"
                f"Fours: {fours if fours is not None else 'not recorded'}\n"
                f"Sixes: {sixes if sixes is not None else 'not recorded'}\n"
                f"Innings: {row['innings']}\n"
                f"Strike rate: {strike_rate}"
            )
        return "\n\n".join(answer)
    except Exception as error:
        logger.exception("Could not get player stats")
        return f"I couldn't read player stats: {error}"


@tool
def get_player_coaching_stats(player_name: str) -> str:
    """Get a complete player profile from available cricket records."""
    if not player_name.strip():
        return "Please provide a player name."

    try:
        players = run_query(
            "SELECT id AS player_id, name FROM users WHERE LOWER(name) = LOWER(?) ORDER BY id",
            (player_name.strip(),),
        )
        if not players:
            name_rows = run_query(
                "SELECT DISTINCT name FROM users WHERE LOWER(name) LIKE LOWER(?) ORDER BY name LIMIT 10",
                (f"%{player_name.strip()}%",),
            )
            if name_rows:
                names = ", ".join(row["name"] for row in name_rows)
                return f"I couldn't find an exact player match for '{player_name}'. Did you mean: {names}?"
            return f"Player '{player_name}' was not found."
        if len(players) > 1:
            return (
                f"I found {len(players)} player records named '{players[0]['name']}'. "
                "Please provide a more specific name so I don't combine different players' records."
            )

        player = players[0]
        player_id = player["player_id"]
        batting = run_query(
            """
            SELECT COUNT(*) AS innings,
                   COUNT(DISTINCT i.match_id) AS matches,
                   SUM(b.runs) AS runs,
                   SUM(b.balls) AS balls,
                   SUM(b.fours) AS fours,
                   SUM(b.sixes) AS sixes,
                   SUM(CASE WHEN b.runs = 0 AND LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS ducks,
                   MAX(b.runs) AS highest_score,
                   SUM(CASE WHEN LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS dismissals,
                   SUM(CASE WHEN LOWER(COALESCE(b.status, '')) NOT IN ('out', 'not_out', 'retired_hurt') THEN 1 ELSE 0 END) AS unknown_statuses
            FROM batting_cards AS b
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE b.player_id = ?
              AND COALESCE(b.status, '') != 'yet_to_bat'
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            """,
            (player_id,),
        )[0]
        bowling = run_query(
            """
            SELECT COUNT(*) AS innings,
                   COUNT(DISTINCT i.match_id) AS matches,
                   SUM(b.overs_complete * 6 + b.balls_in_over) AS balls_bowled,
                   SUM(b.runs) AS runs_conceded,
                   SUM(b.wickets) AS wickets,
                   SUM(b.wides) AS wides,
                   SUM(b.maidens) AS maidens,
                   SUM(b.noballs) AS no_balls
            FROM bowling_cards AS b
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE b.player_id = ?
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            """,
            (player_id,),
        )[0]
        fielding = run_query(
            """
            SELECT SUM(CASE
                           WHEN LOWER(b.wicket_type) = 'caught' AND b.fielder_id = ? THEN 1
                           WHEN LOWER(b.wicket_type) = 'caught_bowled' AND b.bowler_id = ? THEN 1
                           ELSE 0
                       END) AS catches,
                   SUM(CASE WHEN LOWER(b.wicket_type) = 'stumped' AND b.fielder_id = ? THEN 1 ELSE 0 END) AS stumpings,
                   SUM(CASE WHEN LOWER(b.wicket_type) = 'run_out' AND b.fielder_id = ? THEN 1 ELSE 0 END) AS run_outs
            FROM balls AS b
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE (b.fielder_id = ? OR (LOWER(b.wicket_type) = 'caught_bowled' AND b.bowler_id = ?))
              AND b.is_wicket = 1
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            """,
            (player_id, player_id, player_id, player_id, player_id, player_id),
        )[0]
        appearances = run_query(
            """
            SELECT COUNT(DISTINCT mp.match_id) AS matches
            FROM match_players AS mp
            JOIN cricket_matches AS m ON m.id = mp.match_id
            WHERE mp.user_id = ?
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            """,
            (player_id,),
        )[0]["matches"]
        milestones = run_query(
            """
            SELECT milestone_type, MAX(value) AS value, COUNT(*) AS achieved
            FROM milestones AS ms
            LEFT JOIN cricket_matches AS m ON m.id = ms.match_id
            WHERE ms.user_id = ?
              AND (ms.match_id IS NULL OR LOWER(COALESCE(m.status, '')) != 'deleted')
            GROUP BY milestone_type
            ORDER BY milestone_type
            """,
            (player_id,),
        )
        recent = run_query(
            """
            SELECT m.match_name, m.date,
                   COALESCE(batting.runs, 0) AS batting_runs,
                   COALESCE(bowling.wickets, 0) AS bowling_wickets,
                   COALESCE(bowling.runs_conceded, 0) AS bowling_runs_conceded,
                   bowling.balls_bowled AS bowling_balls
            FROM match_players AS mp
            JOIN cricket_matches AS m ON m.id = mp.match_id
            LEFT JOIN (
                SELECT i.match_id, SUM(b.runs) AS runs
                FROM batting_cards AS b
                JOIN innings AS i ON i.id = b.innings_id
                WHERE b.player_id = ? AND COALESCE(b.status, '') != 'yet_to_bat'
                GROUP BY i.match_id
            ) AS batting ON batting.match_id = m.id
            LEFT JOIN (
                SELECT i.match_id, SUM(b.wickets) AS wickets, SUM(b.runs) AS runs_conceded,
                       SUM(b.overs_complete * 6 + b.balls_in_over) AS balls_bowled
                FROM bowling_cards AS b
                JOIN innings AS i ON i.id = b.innings_id
                WHERE b.player_id = ?
                GROUP BY i.match_id
            ) AS bowling ON bowling.match_id = m.id
            WHERE mp.user_id = ?
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            ORDER BY m.date DESC, m.created_at DESC, m.id DESC
            LIMIT 5
            """,
            (player_id, player_id, player_id),
        )

        batting_present = batting["innings"] > 0
        bowling_present = bowling["innings"] > 0
        runs = batting["runs"]
        balls = batting["balls"]
        average = (
            f"{runs / batting['dismissals']:.2f}"
            if batting_present and runs is not None and batting["dismissals"] and not batting["unknown_statuses"]
            else "not available"
        )
        strike_rate = (
            f"{runs * 100 / balls:.2f}"
            if batting_present and runs is not None and balls
            else "not available"
        )
        boundary_runs = (batting["fours"] or 0) * 4 + (batting["sixes"] or 0) * 6
        boundary_percentage = (
            f"{boundary_runs * 100 / runs:.1f}%"
            if batting_present and runs
            else "not available"
        )
        bowling_balls = bowling["balls_bowled"] or 0
        economy = (
            f"{bowling['runs_conceded'] * 6 / bowling_balls:.2f}"
            if bowling_present and bowling_balls and bowling["runs_conceded"] is not None
            else "not available"
        )
        bowling_average = (
            f"{bowling['runs_conceded'] / bowling['wickets']:.2f}"
            if bowling_present and bowling["wickets"] and bowling["runs_conceded"] is not None
            else "not available"
        )
        fielding_values = {
            "catches": fielding["catches"] or 0,
            "stumpings": fielding["stumpings"] or 0,
            "run-outs": fielding["run_outs"] or 0,
        }
        milestones_text = (
            ", ".join(
                f"{row['milestone_type']}: {row['value']} (achieved {row['achieved']} times)"
                for row in milestones
            )
            if milestones
            else "none recorded"
        )

        lines = [
            f"Player: {player['name']}",
            f"Match appearances: {appearances}",
            "Batting: " + (
                f"{batting['matches']} matches, {batting['innings']} innings, {runs} runs, "
                f"{balls} balls, average {average}, strike rate {strike_rate}, "
                f"{batting['fours']} fours, {batting['sixes']} sixes, {batting['ducks']} ducks, "
                f"boundary-run percentage {boundary_percentage}, highest score {batting['highest_score']}"
                if batting_present else "no batting records available"
            ),
            "Bowling: " + (
                f"{bowling['matches']} matches, {bowling['innings']} innings, "
                f"{bowling['wickets']} wickets, {bowling['runs_conceded']} runs conceded, "
                f"{bowling_balls // 6}.{bowling_balls % 6} overs, economy {economy}, "
                f"bowling average {bowling_average}, {bowling['maidens']} maidens, "
                f"{bowling['wides']} wides, {bowling['no_balls']} no-balls"
                if bowling_present else "no bowling records available"
            ),
            "Fielding: " + ", ".join(f"{key} {value}" for key, value in fielding_values.items()),
            f"Milestones: {milestones_text}",
            "Recent match profile (most recent first):",
        ]
        if recent:
            lines.extend(
                f"{row['match_name']} ({row['date']}): batting {row['batting_runs']} runs, "
                f"bowling {row['bowling_wickets']} wickets for {row['bowling_runs_conceded']} runs "
                f"in {row['bowling_balls'] // 6}.{row['bowling_balls'] % 6} overs "
                f"(economy {row['bowling_runs_conceded'] * 6 / row['bowling_balls']:.2f})"
                if row["bowling_balls"] else
                f"{row['match_name']} ({row['date']}): batting {row['batting_runs']} runs, "
                f"bowling {row['bowling_wickets']} wickets for {row['bowling_runs_conceded']} runs"
                for row in recent
            )
        else:
            lines.append("not available")
        return "\n".join(lines)
    except Exception as error:
        logger.exception("Could not get player coaching stats")
        return f"I couldn't read player stats: {error}"


@tool
def get_top_scorers(category: str = "runs", limit: int = 5) -> str:
    """Rank players by runs, wickets, batting rates, boundaries, fielding, or bowling."""
    categories = {
        "runs": ("runs", "batting.runs", False, "total runs", "batting"),
        "wickets": ("wickets", "bowling.wickets", False, "wickets", "bowling"),
        "highest_score": ("highest_score", "batting.highest_score", False, "highest score", "batting"),
        "average": ("average", "batting.average", False, "batting average", "batting"),
        "strike_rate": ("strike_rate", "batting.strike_rate", False, "strike rate", "batting"),
        "fours": ("fours", "batting.fours", False, "fours", "batting"),
        "sixes": ("sixes", "batting.sixes", False, "sixes", "batting"),
        "ducks": ("ducks", "batting.ducks", False, "ducks", "batting"),
        "catches": ("catches", "fielding.catches", False, "catches", "fielding"),
        "run_outs": ("run_outs", "fielding.run_outs", False, "run-outs", "fielding"),
        "bowling_figures": ("bowling figures", "bowling.best_wickets", False, "wickets in best bowling figures", "bowling"),
        "economy": ("economy", "bowling.economy", True, "economy rate", "bowling"),
        "wides": ("wides", "bowling.wides", False, "wides", "bowling"),
    }
    if category not in categories:
        return f"Unsupported leaderboard category '{category}'. Choose from: {', '.join(categories)}."
    if limit < 1 or limit > 20:
        return "Leaderboard limit must be between 1 and 20."

    sql = """
        WITH batting AS (
            SELECT u.id AS player_id, u.name,
                   COUNT(*) AS innings,
                   COUNT(DISTINCT i.match_id) AS matches,
                   SUM(b.runs) AS runs,
                   SUM(b.balls) AS balls,
                   SUM(b.fours) AS fours,
                   SUM(b.sixes) AS sixes,
                   MAX(b.runs) AS highest_score,
                   SUM(CASE WHEN b.runs = 0 AND LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS ducks,
                   SUM(CASE WHEN LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS dismissals,
                   SUM(CASE WHEN LOWER(COALESCE(b.status, '')) NOT IN ('out', 'not_out', 'retired_hurt', 'yet_to_bat') THEN 1 ELSE 0 END) AS unknown_statuses
            FROM users AS u
            JOIN batting_cards AS b ON b.player_id = u.id
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE COALESCE(b.status, '') != 'yet_to_bat'
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            GROUP BY u.id, u.name
        ),
        bowling_ranked AS (
            SELECT u.id AS player_id, u.name, b.wickets, b.runs, b.wides,
                   b.overs_complete * 6 + b.balls_in_over AS balls,
                   ROW_NUMBER() OVER (
                       PARTITION BY u.id
                       ORDER BY b.wickets DESC, b.runs ASC
                   ) AS figure_rank
            FROM users AS u
            JOIN bowling_cards AS b ON b.player_id = u.id
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE LOWER(COALESCE(m.status, '')) != 'deleted'
        ),
        bowling AS (
            SELECT player_id, COUNT(*) AS innings,
                   SUM(balls) AS balls,
                   SUM(runs) AS runs_conceded,
                   SUM(wickets) AS wickets,
                   SUM(wides) AS wides,
                   MAX(CASE WHEN figure_rank = 1 THEN wickets END) AS best_wickets,
                   MAX(CASE WHEN figure_rank = 1 THEN runs END) AS best_runs
            FROM bowling_ranked
            GROUP BY player_id
        ),
        fielding AS (
            SELECT u.id AS player_id,
                   SUM(CASE WHEN LOWER(b.wicket_type) = 'caught' AND b.fielder_id = u.id THEN 1
                            WHEN LOWER(b.wicket_type) = 'caught_bowled' AND b.bowler_id = u.id THEN 1 ELSE 0 END) AS catches,
                   SUM(CASE WHEN LOWER(b.wicket_type) = 'run_out' AND b.fielder_id = u.id THEN 1 ELSE 0 END) AS run_outs
            FROM users AS u
            JOIN balls AS b ON b.fielder_id = u.id OR (b.bowler_id = u.id AND LOWER(b.wicket_type) = 'caught_bowled')
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE b.is_wicket = 1
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            GROUP BY u.id
        )
        SELECT u.id, u.name, batting.innings AS batting_innings, batting.matches,
               batting.runs, batting.balls, batting.fours, batting.sixes,
               batting.highest_score, batting.ducks, batting.dismissals, batting.unknown_statuses,
               bowling.innings AS bowling_innings, bowling.balls AS bowling_balls,
               bowling.runs_conceded, bowling.wickets, bowling.wides, bowling.best_wickets, bowling.best_runs,
               fielding.catches, fielding.run_outs
        FROM users AS u
        LEFT JOIN batting ON batting.player_id = u.id
        LEFT JOIN bowling ON bowling.player_id = u.id
        LEFT JOIN fielding ON fielding.player_id = u.id
        WHERE batting.player_id IS NOT NULL OR bowling.player_id IS NOT NULL OR fielding.player_id IS NOT NULL
        ORDER BY u.name, u.id
    """
    try:
        rows = run_query(sql)
        if not rows:
            return "No player statistics were found in the database."

        key, _, lower_is_better, label, kind = categories[category]
        ranked = []
        for row in rows:
            if category == "average":
                value = row["runs"] / row["dismissals"] if row["runs"] is not None and row["dismissals"] and not row["unknown_statuses"] and row["batting_innings"] >= 5 else None
            elif category == "strike_rate":
                value = row["runs"] * 100 / row["balls"] if row["runs"] is not None and row["balls"] and row["batting_innings"] >= 5 else None
            elif category == "economy":
                value = row["runs_conceded"] * 6 / row["bowling_balls"] if row["runs_conceded"] is not None and row["bowling_balls"] and row["bowling_innings"] >= 5 else None
            elif category == "bowling_figures":
                value = (row["best_wickets"], -row["best_runs"]) if row["best_wickets"] is not None and row["best_runs"] is not None else None
            else:
                value = row[key]
            if value is not None:
                ranked.append((value, row))

        ranked.sort(key=lambda item: ((item[0] if not isinstance(item[0], tuple) else item[0]), item[1]["name"].casefold()), reverse=not lower_is_better)
        if not ranked:
            return f"No players have enough recorded data for the {label} leaderboard. Rate leaderboards require at least 5 {kind} innings."

        lines = [f"Top players by {label}:"]
        for index, (value, row) in enumerate(ranked[:limit], start=1):
            if category == "bowling_figures":
                result = f"{row['best_wickets']}/{row['best_runs']}"
            elif category in ("average", "strike_rate", "economy"):
                result = f"{value:.2f}"
            else:
                result = str(value)
            if kind == "bowling":
                sample = row.get("bowling_innings")
            elif kind == "batting":
                sample = row.get("batting_innings")
            else:
                sample = None
            sample_text = f" ({sample} {kind} innings)" if sample is not None else ""
            lines.append(f"{index}. {row['name']} - {result}{sample_text}")
        if category in ("average", "strike_rate", "economy"):
            lines.append("Rate leaderboards include players with at least 5 relevant innings.")
        return "\n".join(lines)
    except Exception as error:
        logger.exception("Could not get leaderboard")
        return f"I couldn't read the {category} leaderboard: {error}"


@tool
def compare_players(player_names: str) -> str:
    """Compare two or more comma-separated players using recorded statistics."""
    names = [name.strip() for name in player_names.split(",") if name.strip()]
    if len(names) < 2:
        return "Please provide at least two player names separated by commas."

    try:
        players = []
        for name in names:
            matches = run_query(
                "SELECT id, name FROM users WHERE LOWER(name) = LOWER(?) ORDER BY id",
                (name,),
            )
            if not matches:
                return f"Player '{name}' was not found."
            if len(matches) > 1:
                return f"'{name}' matches multiple player records. Please use an unambiguous name."
            players.append(matches[0])

        ids = [player["id"] for player in players]
        placeholders = ", ".join("?" for _ in ids)
        rows = run_query(
            f"""
            WITH batting AS (
                SELECT b.player_id, COUNT(*) AS innings,
                       COUNT(DISTINCT i.match_id) AS matches,
                       SUM(b.runs) AS runs, SUM(b.balls) AS balls,
                       SUM(b.fours) AS fours, SUM(b.sixes) AS sixes,
                       SUM(CASE WHEN LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS dismissals,
                       SUM(CASE WHEN b.runs = 0 AND LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS ducks,
                       SUM(CASE WHEN LOWER(COALESCE(b.status, '')) NOT IN ('out', 'not_out', 'retired_hurt') THEN 1 ELSE 0 END) AS unknown_statuses
                FROM batting_cards AS b
                JOIN innings AS i ON i.id = b.innings_id
                JOIN cricket_matches AS m ON m.id = i.match_id
                WHERE b.player_id IN ({placeholders})
                  AND COALESCE(b.status, '') != 'yet_to_bat'
                  AND LOWER(COALESCE(m.status, '')) != 'deleted'
                GROUP BY b.player_id
            ),
            bowling AS (
                SELECT b.player_id, COUNT(*) AS innings,
                       COUNT(DISTINCT i.match_id) AS matches,
                       SUM(b.overs_complete * 6 + b.balls_in_over) AS balls,
                       SUM(b.runs) AS runs_conceded, SUM(b.wickets) AS wickets
                FROM bowling_cards AS b
                JOIN innings AS i ON i.id = b.innings_id
                JOIN cricket_matches AS m ON m.id = i.match_id
                WHERE b.player_id IN ({placeholders})
                  AND LOWER(COALESCE(m.status, '')) != 'deleted'
                GROUP BY b.player_id
            ),
            fielding AS (
                SELECT u.id AS player_id,
                       SUM(CASE WHEN LOWER(b.wicket_type) = 'caught' AND b.fielder_id = u.id THEN 1
                                WHEN LOWER(b.wicket_type) = 'caught_bowled' AND b.bowler_id = u.id THEN 1 ELSE 0 END) AS catches,
                       SUM(CASE WHEN LOWER(b.wicket_type) = 'run_out' AND b.fielder_id = u.id THEN 1 ELSE 0 END) AS run_outs
                FROM users AS u
                LEFT JOIN balls AS b ON b.fielder_id = u.id OR
                     (b.bowler_id = u.id AND LOWER(b.wicket_type) = 'caught_bowled')
                LEFT JOIN innings AS i ON i.id = b.innings_id
                LEFT JOIN cricket_matches AS m ON m.id = i.match_id
                WHERE u.id IN ({placeholders})
                  AND (b.id IS NULL OR (b.is_wicket = 1 AND LOWER(COALESCE(m.status, '')) != 'deleted'))
                GROUP BY u.id
            )
            SELECT u.id, u.name, batting.innings, batting.runs, batting.balls,
                   batting.fours, batting.sixes, batting.ducks, batting.dismissals,
                   batting.unknown_statuses, bowling.innings AS bowling_innings,
                   batting.matches AS batting_matches, bowling.matches AS bowling_matches,
                   bowling.balls AS bowling_balls, bowling.runs_conceded, bowling.wickets,
                   fielding.catches, fielding.run_outs
            FROM users AS u
            LEFT JOIN batting ON batting.player_id = u.id
            LEFT JOIN bowling ON bowling.player_id = u.id
            LEFT JOIN fielding ON fielding.player_id = u.id
            WHERE u.id IN ({placeholders})
            ORDER BY u.name, u.id
            """,
            (*ids, *ids, *ids, *ids),
        )
        lines = ["Player comparison (all figures use recorded, non-deleted match data):"]
        for row in rows:
            batting_average = (
                f"{row['runs'] / row['dismissals']:.2f}"
                if row["runs"] is not None and row["dismissals"] and not row["unknown_statuses"]
                else "not available"
            )
            strike_rate = (
                f"{row['runs'] * 100 / row['balls']:.2f}"
                if row["runs"] is not None and row["balls"]
                else "not available"
            )
            economy = (
                f"{row['runs_conceded'] * 6 / row['bowling_balls']:.2f}"
                if row["runs_conceded"] is not None and row["bowling_balls"]
                else "not available"
            )
            lines.append(
                f"{row['name']}: batting {row['runs'] if row['runs'] is not None else 'not available'} runs "
                f"across {row['batting_matches'] or 0} matches and {row['innings'] or 0} innings, "
                f"average {batting_average}, strike rate {strike_rate}, {row['fours'] or 0} fours, "
                f"{row['sixes'] or 0} sixes, {row['ducks'] or 0} ducks; "
                f"bowling {row['wickets'] or 0} wickets across {row['bowling_matches'] or 0} matches "
                f"and {row['bowling_innings'] or 0} innings, "
                f"{row['runs_conceded'] if row['runs_conceded'] is not None else 'not available'} conceded, "
                f"economy {economy}; fielding {row['catches'] or 0} catches and {row['run_outs'] or 0} run-outs."
            )
        return "\n".join(lines)
    except Exception as error:
        logger.exception("Could not compare players")
        return f"I couldn't compare those players: {error}"


@tool
def get_team_stats(team_name: str) -> str:
    """Get match appearances, innings scores, and stored results for a named side."""
    if not team_name.strip():
        return "Please provide a team name."

    try:
        rows = run_query(
            """
            SELECT m.id AS match_id, m.match_name, m.date, m.team1_name, m.team2_name,
                   m.result, i.number AS innings, i.batting_team,
                   i.total_runs, i.total_wickets
            FROM cricket_matches AS m
            LEFT JOIN innings AS i ON i.match_id = m.id
            WHERE (LOWER(m.team1_name) = LOWER(?) OR LOWER(m.team2_name) = LOWER(?))
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            ORDER BY m.date DESC, m.created_at DESC, m.id DESC, i.number
            LIMIT 40
            """,
            (team_name.strip(), team_name.strip()),
        )
        if not rows:
            return f"No non-deleted match records were found for team '{team_name}'."

        match_ids = {row["match_id"] for row in rows}
        lines = [
            f"Team: {team_name.strip()}",
            f"Match appearances: {len(match_ids)}",
            "Most recent recorded matches (up to 10 shown):",
        ]
        current_match = None
        for row in rows:
            if row["match_id"] != current_match:
                current_match = row["match_id"]
                lines.append(f"{row['match_name']} ({row['date']})")
                lines.append(f"Result: {row['result'] or 'not recorded'}")
            if row["innings"] is not None:
                side = row["team1_name"] if row["batting_team"] == 1 else row["team2_name"]
                if side and side.casefold() == team_name.strip().casefold():
                    lines.append(
                        f"Innings {row['innings']}: {row['total_runs']} runs, "
                        f"{row['total_wickets']} wickets"
                    )
        return "\n".join(lines)
    except Exception as error:
        logger.exception("Could not get team stats")
        return f"I couldn't read team statistics: {error}"


@tool
def get_batting_scorecard(match_name: str = "latest", innings_number: int = 0) -> str:
    """Show a batting scorecard for a match; use innings_number 1 or 2 to choose an innings."""
    if not match_name.strip():
        return "Please provide a match name or use 'latest'."
    if innings_number not in (0, 1, 2):
        return "Innings number must be 1 or 2. Use 0 to show all innings."

    try:
        match_sql = """
            SELECT id, match_name, date, team1_name, team2_name
            FROM cricket_matches
            WHERE LOWER(COALESCE(status, '')) != 'deleted'
        """
        if match_name.strip().lower() == "latest":
            matches = run_query(
                match_sql + " ORDER BY date DESC, created_at DESC, id DESC LIMIT 1"
            )
        else:
            matches = run_query(
                match_sql + " AND LOWER(match_name) = LOWER(?) ORDER BY date DESC, created_at DESC, id DESC",
                (match_name.strip(),),
            )
            if not matches:
                matches = run_query(
                    match_sql + " AND LOWER(match_name) LIKE LOWER(?) ORDER BY date DESC, created_at DESC, id DESC LIMIT 1",
                    (f"%{match_name.strip()}%",),
                )

        if not matches:
            return f"No match was found for '{match_name}'."

        match = matches[0]
        innings_sql = """
            SELECT i.id AS innings_id, i.number, i.batting_team,
                   i.total_runs, i.total_wickets, i.valid_balls, i.status
            FROM innings AS i
            WHERE i.match_id = ?
        """
        innings_params = [match["id"]]
        if innings_number:
            innings_sql += " AND i.number = ?"
            innings_params.append(innings_number)
        innings_sql += " ORDER BY i.number"
        innings_rows = run_query(innings_sql, tuple(innings_params))
        if not innings_rows:
            return f"No innings scorecard was found for match '{match['match_name']}'."

        scorecards = []
        for innings in innings_rows:
            team = match["team1_name"] if innings["batting_team"] == 1 else match["team2_name"]
            balls = innings["valid_balls"] or 0
            overs = f"{balls // 6}.{balls % 6}"
            title = (
                f"## {team}\n"
                f"**{innings['total_runs'] or 0}-{innings['total_wickets'] or 0}** "
                f"({overs} Ov)"
            )
            batter_rows = run_query(
                """
                SELECT u.name, b.runs, b.balls, b.fours, b.sixes, b.dismissal, b.status
                FROM batting_cards AS b
                JOIN users AS u ON u.id = b.player_id
                WHERE b.innings_id = ? AND COALESCE(b.status, '') != 'yet_to_bat'
                ORDER BY b.batting_order, b.id
                """,
                (innings["innings_id"],),
            )
            if not batter_rows:
                scorecards.append(title + "\n\nNo batter details were recorded.")
                continue

            table = [
                "| Batter | Dismissal | R | B | 4s | 6s | SR |",
                "|---|---|---:|---:|---:|---:|---:|",
            ]
            for batter in batter_rows:
                runs = batter["runs"] or 0
                faced = batter["balls"] or 0
                strike_rate = f"{runs * 100 / faced:.2f}" if faced else "-"
                dismissal = batter["dismissal"] or (batter["status"] or "not_out").replace("_", " ")
                table.append(
                    f"| {batter['name']} | {dismissal} | {runs} | {faced} | "
                    f"{batter['fours'] or 0} | {batter['sixes'] or 0} | {strike_rate} |"
                )
            scorecards.append(title + "\n\n" + "\n".join(table))

        return f"# {match['match_name']} · {match['date']}\n\n" + "\n\n".join(scorecards)
    except Exception as error:
        logger.exception("Could not get batting scorecard")
        return f"I couldn't read that scorecard: {error}"


cricket_tools = [
    get_latest_match,
    get_match_score,
    get_player_stats,
    get_player_coaching_stats,
    get_top_scorers,
    compare_players,
    get_team_stats,
    get_batting_scorecard,
]
