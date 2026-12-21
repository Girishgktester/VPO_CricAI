import unittest

from team_generator import (
    generate_balanced_teams,
    score_players,
    validate_team_counts,
)


class TeamCountTests(unittest.TestCase):
    def test_accepts_requested_team_sizes(self):
        examples = ((10, 2, 5), (12, 2, 6), (14, 2, 7), (15, 3, 5), (18, 3, 6))
        for count, teams, size in examples:
            with self.subTest(count=count, teams=teams, size=size):
                self.assertIsNone(validate_team_counts(count, teams, size))

    def test_rejects_incompatible_counts(self):
        error = validate_team_counts(10, 2, 6)
        self.assertIn("exactly 12", error)

    def test_requires_multiple_teams_and_positive_size(self):
        self.assertIn("at least 2 teams", validate_team_counts(2, 1, 2))
        self.assertIn("at least 1 player", validate_team_counts(2, 2, 0))


class TeamScoringTests(unittest.TestCase):
    def setUp(self):
        self.players = [
            {
                "id": 1,
                "name": "Experienced",
                "matches": 20,
                "runs": 500,
                "balls": 300,
                "fours": 50,
                "sixes": 20,
                "dismissals": 18,
                "unknown_statuses": 0,
                "balls_bowled": 120,
                "runs_conceded": 100,
                "wickets": 15,
                "recent_batting_runs": 30,
                "recent_bowling_wickets": 1,
            },
            {
                "id": 2,
                "name": "Small sample",
                "matches": 2,
                "runs": 100,
                "balls": 40,
                "fours": 10,
                "sixes": 8,
                "dismissals": 1,
                "unknown_statuses": 0,
                "balls_bowled": 12,
                "runs_conceded": 15,
                "wickets": 5,
                "recent_batting_runs": 50,
                "recent_bowling_wickets": 2,
            },
            {
                "id": 3,
                "name": "No records",
                "matches": 0,
                "runs": None,
                "balls": None,
                "fours": None,
                "sixes": None,
                "dismissals": None,
                "unknown_statuses": None,
                "balls_bowled": None,
                "runs_conceded": None,
                "wickets": None,
                "recent_batting_runs": None,
                "recent_bowling_wickets": None,
            },
        ]

    def test_sample_size_reduces_small_sample_strength(self):
        scored = {player["id"]: player for player in score_players(self.players)}
        self.assertGreater(scored[1]["reliability"], scored[2]["reliability"])
        self.assertLess(scored[2]["overall_strength"], scored[1]["overall_strength"])

    def test_missing_categories_are_not_fabricated(self):
        scored = {player["id"]: player for player in score_players(self.players)}
        self.assertIsNone(scored[3]["batting_strength"])
        self.assertIsNone(scored[3]["bowling_strength"])
        self.assertEqual(scored[3]["overall_strength"], 0)

    def test_assignment_is_deterministic_and_places_every_player_once(self):
        first = generate_balanced_teams(self.players, 3, 1)
        second = generate_balanced_teams(self.players, 3, 1)
        first_ids = [[player["id"] for player in team["players"]] for team in first]
        second_ids = [[player["id"] for player in team["players"]] for team in second]
        self.assertEqual(first_ids, second_ids)
        self.assertEqual(sorted(player_id for team in first_ids for player_id in team), [1, 2, 3])
        self.assertTrue(all(len(team["players"]) == 1 for team in first))

    def test_assigns_all_players_to_balanced_teams_of_requested_size(self):
        players = self.players + [{**self.players[2], "id": 4, "name": "No records 2"}]
        teams = generate_balanced_teams(players, 2, 2)
        self.assertEqual([len(team["players"]) for team in teams], [2, 2])
        self.assertTrue(all("batting_strength" in team for team in teams))
        self.assertTrue(all("bowling_strength" in team for team in teams))
        self.assertTrue(all("experience_strength" in team for team in teams))

    def test_rejects_incomplete_rosters(self):
        with self.assertRaisesRegex(ValueError, "exactly 4"):
            generate_balanced_teams(self.players, 2, 2)


if __name__ == "__main__":
    unittest.main()
