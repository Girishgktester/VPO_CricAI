import unittest
from unittest.mock import patch

from team_data import get_group_players, get_groups, get_player_team_stats


class TeamDataTests(unittest.TestCase):
    def test_get_groups_reads_non_deleted_groups(self):
        with patch("team_data.run_query", return_value=[{"id": 1, "name": "Panthers"}]) as query:
            result = get_groups()

        self.assertEqual(result, [{"id": 1, "name": "Panthers"}])
        self.assertIn("groups", query.call_args.args[0])
        self.assertIn("deleted", query.call_args.args[0])

    def test_group_players_group_guest_records_by_name(self):
        with patch(
            "team_data.run_query",
            return_value=[{"id": 9, "name": "Guest", "is_guest": 1, "player_ids": "9,10"}],
        ) as query:
            result = get_group_players(3)

        self.assertEqual(result[0]["is_guest"], 1)
        self.assertEqual(result[0]["player_ids"], "9,10")
        self.assertIn("is_active_player = 1", query.call_args.args[0])
        self.assertIn("GROUP_CONCAT(id)", query.call_args.args[0])
        self.assertIn("LOWER(name)", query.call_args.args[0])
        self.assertEqual(query.call_args.args[1], (3,))

    def test_empty_selected_players_skip_stats_query(self):
        with patch("team_data.run_query") as query:
            self.assertEqual(get_player_team_stats(3, []), [])
        query.assert_not_called()

    def test_invalid_selected_player_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid"):
            get_player_team_stats(3, [True])
        with self.assertRaisesRegex(ValueError, "invalid"):
            get_player_team_stats(3, ["not-an-id"])

    def test_player_stats_query_uses_only_selected_group_and_source_ids(self):
        with patch("team_data.run_query", return_value=[]) as query:
            get_player_team_stats(3, [9, [12, 13]])

        sql, parameters = query.call_args.args
        self.assertIn("group_id = ? AND is_active_player = 1", sql)
        self.assertIn("LOWER(u.name) = LOWER(p.name)", sql)
        self.assertIn("id IN (?, ?, ?)", sql)
        self.assertIn("deleted", sql)
        self.assertIn("fielding_dismissals", sql)
        self.assertIn("b.fielder_id = sm.source_id", sql)
        self.assertEqual(parameters[0], 3)
        self.assertEqual(parameters[1:4], (9, 12, 13))
        self.assertEqual(parameters[4], 3)
        self.assertEqual(parameters[5:8], (9, 12, 13))


if __name__ == "__main__":
    unittest.main()
