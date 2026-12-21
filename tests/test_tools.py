import unittest
from unittest.mock import patch

from tools import (
    compare_players,
    get_player_coaching_stats,
    get_player_stats,
    get_team_stats,
    get_top_scorers,
)


class GetPlayerStatsTests(unittest.TestCase):
    def test_returns_batting_totals_and_calculated_strike_rate(self):
        with patch(
            "tools.run_query",
            return_value=[
                {
                    "name": "Rahul",
                    "total_runs": 42,
                    "total_balls": 28,
                    "total_fours": 4,
                    "total_sixes": 2,
                    "innings": 1,
                }
            ],
        ):
            result = get_player_stats.invoke({"player_name": "Rahul"})

        self.assertIn("Runs: 42", result)
        self.assertIn("Balls: 28", result)
        self.assertIn("Fours: 4", result)
        self.assertIn("Sixes: 2", result)
        self.assertIn("Innings: 1", result)
        self.assertIn("Strike rate: 150.00", result)

    def test_zero_balls_makes_strike_rate_unavailable(self):
        with patch(
            "tools.run_query",
            return_value=[
                {
                    "name": "Rahul",
                    "total_runs": 0,
                    "total_balls": 0,
                    "total_fours": 0,
                    "total_sixes": 0,
                    "innings": 1,
                }
            ],
        ):
            result = get_player_stats.invoke({"player_name": "Rahul"})

        self.assertIn("Strike rate: not available", result)

    def test_missing_batting_values_are_not_invented(self):
        with patch(
            "tools.run_query",
            return_value=[
                {
                    "name": "Rahul",
                    "total_runs": None,
                    "total_balls": None,
                    "total_fours": None,
                    "total_sixes": None,
                    "innings": 1,
                }
            ],
        ):
            result = get_player_stats.invoke({"player_name": "Rahul"})

        self.assertIn("Runs: not recorded", result)
        self.assertIn("Balls: not recorded", result)
        self.assertIn("Fours: not recorded", result)
        self.assertIn("Sixes: not recorded", result)
        self.assertIn("Strike rate: not available", result)

    def test_player_not_found_returns_clear_message_and_suggestion(self):
        with patch(
            "tools.run_query",
            side_effect=[[], [{"name": "Rahul Sharma"}]],
        ):
            result = get_player_stats.invoke({"player_name": "Rahul S"})

        self.assertIn("I couldn't find an exact player match", result)
        self.assertIn("Rahul Sharma", result)

    def test_player_not_found_without_suggestions_is_clear(self):
        with patch("tools.run_query", side_effect=[[], []]):
            result = get_player_stats.invoke({"player_name": "Unknown"})

        self.assertIn("Player 'Unknown' was not found", result)


class GetPlayerCoachingStatsTests(unittest.TestCase):
    def setUp(self):
        self.batting = {
            "innings": 3,
            "matches": 2,
            "runs": 120,
            "balls": 80,
            "fours": 10,
            "sixes": 5,
            "ducks": 1,
            "highest_score": 60,
            "dismissals": 2,
            "unknown_statuses": 0,
        }
        self.bowling = {
            "innings": 2,
            "matches": 2,
            "balls_bowled": 42,
            "runs_conceded": 56,
            "wickets": 4,
            "maidens": 1,
            "wides": 2,
            "no_balls": 1,
        }
        self.fielding = {"catches": 2, "stumpings": 0, "run_outs": 1}
        self.recent = [
            {
                "match_name": "Match 2",
                "date": "2026-05-02",
                "batting_runs": 45,
                "bowling_wickets": 2,
                "bowling_runs_conceded": 20,
                "bowling_balls": 6,
            },
            {
                "match_name": "Match 1",
                "date": "2026-05-01",
                "batting_runs": 75,
                "bowling_wickets": 2,
                "bowling_runs_conceded": 36,
                "bowling_balls": 12,
            },
        ]

    def test_returns_batting_bowling_fielding_and_career_profile(self):
        with patch(
            "tools.run_query",
            side_effect=[
                [{"player_id": 7, "name": "Rahul"}],
                [self.batting],
                [self.bowling],
                [self.fielding],
                [{"matches": 5}],
                [
                    {"milestone_type": "runs_100", "value": 100, "achieved": 1},
                    {"milestone_type": "wickets_5", "value": 5, "achieved": 1},
                ],
                self.recent,
            ],
        ) as query:
            result = get_player_coaching_stats.invoke({"player_name": "Rahul"})

        self.assertIn("Match appearances: 5", result)
        self.assertIn("3 innings", result)
        self.assertIn("120 runs", result)
        self.assertIn("average 60.00", result)
        self.assertIn("strike rate 150.00", result)
        self.assertIn("boundary-run percentage 58.3%", result)
        self.assertIn("highest score 60", result)
        self.assertIn("4 wickets", result)
        self.assertIn("economy 8.00", result)
        self.assertIn("bowling average 14.00", result)
        self.assertIn("catches 2", result)
        self.assertIn("run-outs 1", result)
        self.assertIn("runs_100: 100", result)
        self.assertLess(result.index("Match 2"), result.index("Match 1"))
        self.assertIn("batting 45 runs, bowling 2 wickets for 20 runs", result)
        self.assertEqual(query.call_count, 7)
        self.assertIn("yet_to_bat", query.call_args_list[1].args[0])
        self.assertIn("deleted", query.call_args_list[1].args[0])
        self.assertIn("deleted", query.call_args_list[2].args[0])
        self.assertIn("fielder_id", query.call_args_list[3].args[0])
        self.assertEqual(query.call_args_list[3].args[1], (7, 7, 7, 7, 7, 7))
        self.assertIn("match_players", query.call_args_list[4].args[0])
        self.assertIn("milestones", query.call_args_list[5].args[0])
        self.assertIn("deleted", query.call_args_list[5].args[0])
        self.assertIn("LIMIT 5", query.call_args_list[6].args[0])

    def test_unknown_dismissal_status_makes_average_unavailable(self):
        batting = {**self.batting, "unknown_statuses": 1}
        with patch(
            "tools.run_query",
            side_effect=[
                [{"player_id": 7, "name": "Rahul"}],
                [batting],
                [self.bowling],
                [self.fielding],
                [{"matches": 5}],
                [],
                self.recent,
            ],
        ):
            result = get_player_coaching_stats.invoke({"player_name": "Rahul"})

        self.assertIn("average not available", result)

    def test_missing_bowling_category_is_reported(self):
        bowling = {**self.bowling, "innings": 0, "matches": 0}
        with patch(
            "tools.run_query",
            side_effect=[
                [{"player_id": 7, "name": "Rahul"}],
                [self.batting],
                [bowling],
                [{"catches": 0, "stumpings": 0, "run_outs": 0}],
                [{"matches": 2}],
                [],
                self.recent,
            ],
        ):
            result = get_player_coaching_stats.invoke({"player_name": "Rahul"})

        self.assertIn("Bowling: no bowling records available", result)

    def test_invalid_player_returns_suggestions(self):
        with patch(
            "tools.run_query",
            side_effect=[[], [{"name": "Rahul Sharma"}]],
        ):
            result = get_player_coaching_stats.invoke({"player_name": "Rahul S"})

        self.assertIn("I couldn't find an exact player match", result)
        self.assertIn("Rahul Sharma", result)

    def test_duplicate_player_names_are_not_combined(self):
        with patch(
            "tools.run_query",
            return_value=[
                {"player_id": 7, "name": "Kp (Guest)"},
                {"player_id": 8, "name": "Kp (Guest)"},
            ],
        ) as query:
            result = get_player_coaching_stats.invoke({"player_name": "Kp (Guest)"})

        self.assertIn("2 player records", result)
        self.assertIn("don't combine", result)
        self.assertEqual(query.call_count, 1)

    def test_records_without_any_stat_category_are_reported_clearly(self):
        batting = {**self.batting, "innings": 0, "matches": 0}
        bowling = {**self.bowling, "innings": 0, "matches": 0}
        with patch(
            "tools.run_query",
            side_effect=[
                [{"player_id": 7, "name": "Rahul"}],
                [batting],
                [bowling],
                [{"catches": 0, "stumpings": 0, "run_outs": 0}],
                [{"matches": 0}],
                [],
                [],
            ],
        ):
            result = get_player_coaching_stats.invoke({"player_name": "Rahul"})

        self.assertIn("Batting: no batting records available", result)
        self.assertIn("Bowling: no bowling records available", result)
        self.assertIn("Recent match profile (most recent first):\nnot available", result)


class ExtendedCoachToolsTests(unittest.TestCase):
    def test_leaderboard_categories_use_verified_query_and_format_rows(self):
        cases = {
            "runs": ({"name": "A", "runs": 300, "batting_innings": 12}, "300"),
            "wickets": ({"name": "B", "wickets": 20, "bowling_innings": 9}, "20"),
            "highest_score": ({"name": "C", "highest_score": 95, "batting_innings": 8}, "95"),
            "fours": ({"name": "D", "fours": 30, "batting_innings": 8}, "30"),
            "sixes": ({"name": "E", "sixes": 15, "batting_innings": 8}, "15"),
            "ducks": ({"name": "F", "ducks": 4, "batting_innings": 8}, "4"),
            "catches": ({"name": "G", "catches": 6, "fielding_innings": 8}, "6"),
            "run_outs": ({"name": "H", "run_outs": 3, "fielding_innings": 8}, "3"),
            "bowling_figures": ({"name": "I", "best_wickets": 5, "best_runs": 12, "bowling_innings": 8}, "5/12"),
            "wides": ({"name": "J", "wides": 18, "bowling_innings": 8}, "18"),
        }
        for category, (row, expected) in cases.items():
            with self.subTest(category=category), patch("tools.run_query", return_value=[row]) as query:
                result = get_top_scorers.invoke({"category": category, "limit": 1})
            self.assertIn(expected, result)
            self.assertEqual(query.call_count, 1)
            self.assertIn("deleted", query.call_args.args[0])

    def test_rate_categories_require_five_innings(self):
        row = {
            "name": "A", "runs": 100, "dismissals": 4, "balls": 50,
            "unknown_statuses": 0, "batting_innings": 4,
        }
        with patch("tools.run_query", return_value=[row]):
            result = get_top_scorers.invoke({"category": "average"})
        self.assertIn("No players have enough recorded data", result)

        row["batting_innings"] = 5
        with patch("tools.run_query", return_value=[row]):
            result = get_top_scorers.invoke({"category": "average"})
        self.assertIn("25.00", result)
        self.assertIn("5 batting innings", result)

    def test_invalid_leaderboard_category_and_limit_are_rejected(self):
        self.assertIn("Unsupported leaderboard category", get_top_scorers.invoke({"category": "sql"}))
        self.assertIn("between 1 and 20", get_top_scorers.invoke({"category": "runs", "limit": 21}))

    def test_economy_leaderboard_is_lowest_first(self):
        with patch(
            "tools.run_query",
            return_value=[
                {"name": "Economical", "runs_conceded": 100, "bowling_balls": 60, "bowling_innings": 6},
                {"name": "Expensive", "runs_conceded": 200, "bowling_balls": 60, "bowling_innings": 6},
            ],
        ):
            result = get_top_scorers.invoke({"category": "economy", "limit": 2})
        self.assertLess(result.index("Economical"), result.index("Expensive"))

    def test_compare_players_returns_metrics_for_each_selected_player(self):
        with patch(
            "tools.run_query",
            side_effect=[
                [{"id": 1, "name": "A"}],
                [{"id": 2, "name": "B"}],
                [
                    {
                        "id": 1, "name": "A", "runs": 100, "balls": 50, "fours": 10,
                        "sixes": 3, "ducks": 1, "dismissals": 4, "unknown_statuses": 0,
                        "innings": 6, "batting_matches": 5, "bowling_innings": 3, "bowling_matches": 3,
                        "wickets": 5, "runs_conceded": 60, "bowling_balls": 36,
                        "catches": 2, "run_outs": 1,
                    },
                    {
                        "id": 2, "name": "B", "runs": 80, "balls": 60, "fours": 8,
                        "sixes": 2, "ducks": 0, "dismissals": 5, "unknown_statuses": 0,
                        "innings": 7, "batting_matches": 6, "bowling_innings": 4, "bowling_matches": 4,
                        "wickets": 8, "runs_conceded": 72, "bowling_balls": 48,
                        "catches": 1, "run_outs": 0,
                    },
                ],
            ],
        ) as query:
            result = compare_players.invoke({"player_names": "A, B"})
        self.assertIn("A: batting 100 runs across 5 matches and 6 innings", result)
        self.assertIn("strike rate 200.00", result)
        self.assertIn("B: batting 80 runs", result)
        self.assertIn("8 wickets", result)
        self.assertEqual(query.call_count, 3)

    def test_compare_players_rejects_missing_and_ambiguous_names(self):
        with patch("tools.run_query", side_effect=[[], []]):
            result = compare_players.invoke({"player_names": "A, Missing"})
        self.assertIn("Player 'A' was not found", result)

        with patch("tools.run_query", return_value=[{"id": 1}, {"id": 2}]):
            result = compare_players.invoke({"player_names": "Guest, A"})
        self.assertIn("multiple player records", result)

    def test_team_stats_returns_recorded_scores_and_results(self):
        with patch(
            "tools.run_query",
            return_value=[
                {
                    "match_id": 10, "match_name": "Final", "date": "2026-05-01",
                    "team1_name": "Panthers", "team2_name": "Tigers", "result": "Panthers won",
                    "innings": 1, "batting_team": 1, "total_runs": 120, "total_wickets": 4,
                },
                {
                    "match_id": 10, "match_name": "Final", "date": "2026-05-01",
                    "team1_name": "Panthers", "team2_name": "Tigers", "result": "Panthers won",
                    "innings": 2, "batting_team": 2, "total_runs": 100, "total_wickets": 8,
                },
            ],
        ) as query:
            result = get_team_stats.invoke({"team_name": "Panthers"})
        self.assertIn("Match appearances: 1", result)
        self.assertIn("Most recent recorded matches (up to 10 shown)", result)
        self.assertIn("Result: Panthers won", result)
        self.assertIn("Innings 1: 120 runs, 4 wickets", result)
        self.assertNotIn("Innings 2", result)
        self.assertIn("deleted", query.call_args.args[0])
        self.assertEqual(query.call_args.args[1], ("Panthers", "Panthers"))


if __name__ == "__main__":
    unittest.main()
