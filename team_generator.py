from statistics import mean
import math


STAT_KEYS = (
    "runs_per_match",
    "batting_average",
    "strike_rate",
    "wickets_per_match",
    "bowling_economy",
    "recent_batting_runs",
    "recent_bowling_wickets",
    "fielding_per_match",
)


def validate_team_counts(selected_count, team_count, players_per_team):
    """Return an error when selected players do not exactly fill the teams."""
    for label, value in (
        ("Selected player count", selected_count),
        ("Team count", team_count),
        ("Players per team", players_per_team),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return f"{label} must be a number."
        if isinstance(value, float) and not value.is_integer():
            return f"{label} must be a whole number."

    selected_count = int(selected_count)
    team_count = int(team_count)
    players_per_team = int(players_per_team)
    if team_count < 2:
        return "Choose at least 2 teams."
    if players_per_team < 1:
        return "Each team must have at least 1 player."
    required = team_count * players_per_team
    if selected_count != required:
        return f"You selected {selected_count} players; choose exactly {required} for {team_count} teams of {players_per_team}."
    return None


def _metric_value(player, key):
    matches = player.get("matches") or 0
    batting_runs = player.get("runs")
    bowling_wickets = player.get("wickets")
    balls = player.get("balls")
    balls_bowled = player.get("balls_bowled")
    conceded = player.get("runs_conceded")

    if key == "runs_per_match" and matches and batting_runs is not None:
        return batting_runs / matches
    if key == "batting_average" and batting_runs is not None and player.get("dismissals") and not player.get("unknown_statuses"):
        return batting_runs / player["dismissals"]
    if key == "strike_rate" and batting_runs is not None and balls:
        return batting_runs * 100 / balls
    if key == "wickets_per_match" and matches and bowling_wickets is not None:
        return bowling_wickets / matches
    if key == "bowling_economy" and balls_bowled and conceded is not None:
        return conceded * 6 / balls_bowled
    if key == "recent_batting_runs" and player.get("recent_batting_runs") is not None:
        return player["recent_batting_runs"]
    if key == "recent_bowling_wickets" and player.get("recent_bowling_wickets") is not None:
        return player["recent_bowling_wickets"]
    if key == "fielding_per_match" and matches and player.get("fielding_dismissals") is not None:
        return player["fielding_dismissals"] / matches
    return None


def _percentile_ratings(players, key, lower_is_better=False):
    values = {player["id"]: _metric_value(player, key) for player in players}
    available = [value for value in values.values() if value is not None]
    if not available:
        return {player["id"]: None for player in players}

    low, high = min(available), max(available)
    ratings = {}
    for player in players:
        value = values[player["id"]]
        if value is None:
            ratings[player["id"]] = None
        elif high == low:
            ratings[player["id"]] = 50.0
        else:
            rating = (value - low) * 100 / (high - low)
            ratings[player["id"]] = 100 - rating if lower_is_better else rating
    return ratings


def score_players(players):
    """Add reliability-adjusted batting, bowling, experience, and overall scores."""
    if not players:
        return []

    ids = [player.get("id") for player in players]
    if any(player_id is None for player_id in ids):
        raise ValueError("Every player needs a unique ID.")
    if len(set(ids)) != len(ids):
        raise ValueError("The selected player list contains duplicate IDs.")

    metrics = {
        key: _percentile_ratings(players, key, lower_is_better=(key == "bowling_economy"))
        for key in STAT_KEYS
    }
    scored = []
    max_matches = max((player.get("matches") or 0 for player in players), default=0)
    for player in players:
        matches = player.get("matches") or 0
        reliability = matches / (matches + 5) if matches else 0.0
        batting_values = [
            metrics[key][player["id"]]
            for key in ("runs_per_match", "batting_average", "strike_rate", "recent_batting_runs")
            if metrics[key][player["id"]] is not None
        ]
        bowling_values = [
            metrics[key][player["id"]]
            for key in ("wickets_per_match", "bowling_economy", "recent_bowling_wickets")
            if metrics[key][player["id"]] is not None
        ]
        fielding_score = metrics["fielding_per_match"][player["id"]]
        batting_score = mean(batting_values) if batting_values else None
        bowling_score = mean(bowling_values) if bowling_values else None
        experience_score = matches * 100 / max_matches if max_matches else None
        available_categories = [score for score in (batting_score, bowling_score, fielding_score) if score is not None]
        raw_overall = mean(available_categories) if available_categories else 0.0
        if experience_score is not None:
            raw_overall = (raw_overall * 0.8) + (experience_score * 0.2)
        overall = raw_overall * reliability

        scored.append(
            {
                **player,
                "reliability": reliability,
                "batting_strength": batting_score * reliability if batting_score is not None else None,
                "bowling_strength": bowling_score * reliability if bowling_score is not None else None,
                "fielding_strength": fielding_score * reliability if fielding_score is not None else None,
                "experience_strength": experience_score,
                "overall_strength": overall,
            }
        )
    return scored


def generate_balanced_teams(players, team_count, players_per_team):
    """Balance the selected players across equal-sized teams deterministically."""
    error = validate_team_counts(len(players), team_count, players_per_team)
    if error:
        raise ValueError(error)

    teams = [[] for _ in range(team_count)]
    totals = [0.0] * team_count
    scored = score_players(players)
    ordered = sorted(
        scored,
        key=lambda player: (
            -player["overall_strength"],
            player["name"].casefold(),
            str(type(player["id"]).__name__),
            str(player["id"]),
        ),
    )
    for player in ordered:
        eligible_teams = [
            index for index, team in enumerate(teams)
            if len(team) < players_per_team
        ]
        team_index = min(eligible_teams, key=lambda index: (totals[index], index))
        teams[team_index].append(player)
        totals[team_index] += player["overall_strength"]

    summaries = []
    for team in teams:
        summaries.append(
            {
                "players": team,
                "overall_strength": mean(player["overall_strength"] for player in team),
                "batting_strength": _team_category_strength(team, "batting_strength"),
                "bowling_strength": _team_category_strength(team, "bowling_strength"),
                "fielding_strength": _team_category_strength(team, "fielding_strength"),
                "experience_strength": _team_category_strength(team, "experience_strength"),
            }
        )
    return summaries


def _team_category_strength(team, key):
    values = [player[key] for player in team if player[key] is not None]
    return mean(values) if values else None
