from database import run_query


def get_groups():
    """Return non-deleted cricket groups for the group selector."""
    return run_query(
        """
        SELECT id, name
        FROM groups
        WHERE LOWER(COALESCE(status, '')) != 'deleted'
        ORDER BY name, id
        """
    )


def get_group_players(group_id):
    """Return active players, grouping guest records with the same exact name."""
    return run_query(
        """
        SELECT MIN(id) AS id, name, is_guest, GROUP_CONCAT(id) AS player_ids
        FROM users
        WHERE group_id = ? AND is_active_player = 1
        GROUP BY CASE WHEN is_guest = 1 THEN LOWER(name) ELSE CAST(id AS TEXT) END
        ORDER BY name, id
        """,
        (group_id,),
    )


def get_player_team_stats(group_id, player_ids):
    """Return historical stats for selected player IDs, grouping guest aliases."""
    if not player_ids:
        return []

    flattened_ids = []
    for player_id in player_ids:
        if isinstance(player_id, (list, tuple)):
            flattened_ids.extend(player_id)
        else:
            flattened_ids.append(player_id)
    flattened_ids = list(dict.fromkeys(flattened_ids))
    if not flattened_ids or any(isinstance(value, bool) or not isinstance(value, (int, str)) for value in flattened_ids):
        raise ValueError("Selected player IDs are invalid.")
    try:
        flattened_ids = [int(value) for value in flattened_ids]
    except (TypeError, ValueError) as error:
        raise ValueError("Selected player IDs are invalid.") from error
    placeholders = ", ".join("?" for _ in flattened_ids)
    return run_query(
        f"""
        WITH selected_players AS (
            SELECT MIN(id) AS id, name, is_guest
            FROM users
            WHERE group_id = ? AND is_active_player = 1 AND id IN ({placeholders})
            GROUP BY CASE WHEN is_guest = 1 THEN LOWER(name) ELSE CAST(id AS TEXT) END
        ),
        selected_map AS (
            SELECT p.id AS player_id, u.id AS source_id
            FROM selected_players AS p
            JOIN users AS u
              ON u.group_id = ?
             AND u.is_active_player = 1
             AND ((p.is_guest = 1 AND u.is_guest = 1 AND LOWER(u.name) = LOWER(p.name))
                  OR (p.is_guest = 0 AND u.id = p.id))
            WHERE u.id IN ({placeholders})
        ),
        player_matches AS (
            SELECT sm.player_id, mp.match_id
            FROM match_players AS mp
            JOIN selected_map AS sm ON sm.source_id = mp.user_id
            JOIN cricket_matches AS m ON m.id = mp.match_id
            WHERE LOWER(COALESCE(m.status, '')) != 'deleted'
            UNION
            SELECT sm.player_id, i.match_id
            FROM batting_cards AS b
            JOIN selected_map AS sm ON sm.source_id = b.player_id
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE COALESCE(b.status, '') != 'yet_to_bat'
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            UNION
            SELECT sm.player_id, i.match_id
            FROM bowling_cards AS b
            JOIN selected_map AS sm ON sm.source_id = b.player_id
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE LOWER(COALESCE(m.status, '')) != 'deleted'
        ),
        appearances AS (
            SELECT player_id, COUNT(*) AS matches
            FROM player_matches
            GROUP BY player_id
        ),
        batting AS (
            SELECT sm.player_id,
                   SUM(b.runs) AS runs,
                   SUM(b.balls) AS balls,
                   SUM(b.fours) AS fours,
                   SUM(b.sixes) AS sixes,
                   SUM(CASE WHEN LOWER(COALESCE(b.status, '')) = 'out' THEN 1 ELSE 0 END) AS dismissals,
                   SUM(CASE WHEN LOWER(COALESCE(b.status, '')) NOT IN ('out', 'not_out', 'retired_hurt', 'yet_to_bat') THEN 1 ELSE 0 END) AS unknown_statuses
            FROM batting_cards AS b
            JOIN selected_map AS sm ON sm.source_id = b.player_id
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE COALESCE(b.status, '') != 'yet_to_bat'
              AND LOWER(COALESCE(m.status, '')) != 'deleted'
            GROUP BY sm.player_id
        ),
        bowling AS (
            SELECT sm.player_id,
                   SUM(b.overs_complete * 6 + b.balls_in_over) AS balls_bowled,
                   SUM(b.runs) AS runs_conceded,
                   SUM(b.wickets) AS wickets,
                   COUNT(DISTINCT i.match_id) AS bowling_matches
            FROM bowling_cards AS b
            JOIN selected_map AS sm ON sm.source_id = b.player_id
            JOIN innings AS i ON i.id = b.innings_id
            JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE LOWER(COALESCE(m.status, '')) != 'deleted'
            GROUP BY sm.player_id
        ),
        fielding AS (
            SELECT p.id AS player_id, COUNT(b.id) AS fielding_dismissals
            FROM selected_players AS p
            JOIN selected_map AS sm ON sm.player_id = p.id
            LEFT JOIN balls AS b
              ON (b.fielder_id = sm.source_id OR
                  (b.bowler_id = sm.source_id AND LOWER(b.wicket_type) = 'caught_bowled'))
             AND b.is_wicket = 1
            LEFT JOIN innings AS i ON i.id = b.innings_id
            LEFT JOIN cricket_matches AS m ON m.id = i.match_id
            WHERE b.id IS NULL OR LOWER(COALESCE(m.status, '')) != 'deleted'
            GROUP BY p.id
        ),
        batting_by_match AS (
            SELECT sm.player_id, i.match_id, SUM(b.runs) AS runs
            FROM batting_cards AS b
            JOIN selected_map AS sm ON sm.source_id = b.player_id
            JOIN innings AS i ON i.id = b.innings_id
            WHERE COALESCE(b.status, '') != 'yet_to_bat'
            GROUP BY sm.player_id, i.match_id
        ),
        bowling_by_match AS (
            SELECT sm.player_id, i.match_id, SUM(b.wickets) AS wickets
            FROM bowling_cards AS b
            JOIN selected_map AS sm ON sm.source_id = b.player_id
            JOIN innings AS i ON i.id = b.innings_id
            GROUP BY sm.player_id, i.match_id
        ),
        recent AS (
            SELECT player_id, AVG(recent_score) AS recent_batting_runs,
                   AVG(recent_wickets) AS recent_bowling_wickets
            FROM (
                SELECT pm.player_id, pm.match_id,
                       COALESCE(batting.runs, 0) AS recent_score,
                       COALESCE(bowling.wickets, 0) AS recent_wickets,
                       ROW_NUMBER() OVER (
                           PARTITION BY pm.player_id
                           ORDER BY m.date DESC, m.created_at DESC, m.id DESC
                       ) AS match_rank
                FROM player_matches AS pm
                JOIN cricket_matches AS m ON m.id = pm.match_id
                LEFT JOIN batting_by_match AS batting
                  ON batting.player_id = pm.player_id AND batting.match_id = pm.match_id
                LEFT JOIN bowling_by_match AS bowling
                  ON bowling.player_id = pm.player_id AND bowling.match_id = pm.match_id
            ) AS ranked_matches
            WHERE match_rank <= 5
            GROUP BY player_id
        )
        SELECT p.id, p.name, p.is_guest,
               COALESCE(a.matches, 0) AS matches,
               batting.runs, batting.balls, batting.fours, batting.sixes,
               batting.dismissals, batting.unknown_statuses,
               bowling.balls_bowled, bowling.runs_conceded, bowling.wickets,
               bowling.bowling_matches, fielding.fielding_dismissals,
               recent.recent_batting_runs, recent.recent_bowling_wickets
        FROM selected_players AS p
        LEFT JOIN appearances AS a ON a.player_id = p.id
        LEFT JOIN batting ON batting.player_id = p.id
        LEFT JOIN bowling ON bowling.player_id = p.id
        LEFT JOIN fielding ON fielding.player_id = p.id
        LEFT JOIN recent ON recent.player_id = p.id
        ORDER BY p.name, p.id
        """,
        (group_id, *flattened_ids, group_id, *flattened_ids),
    )
