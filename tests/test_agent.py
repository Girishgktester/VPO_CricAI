import unittest
from unittest.mock import patch

from agent import ask_cricket_agent, format_conversation_history


class ConversationHistoryTests(unittest.TestCase):
    def test_empty_history_has_simple_default_message(self):
        self.assertEqual(
            format_conversation_history([]),
            "No previous conversation.",
        )

    def test_formats_recent_messages_in_conversation_order(self):
        history = format_conversation_history(
            [
                {"role": "user", "content": "Who scored the most runs?"},
                {"role": "assistant", "content": "Rahul scored the most runs."},
            ]
        )

        self.assertIn("User: Who scored the most runs?", history)
        self.assertIn(
            "Assistant: Rahul scored the most runs.",
            history,
        )

    def test_only_uses_most_recent_six_messages(self):
        messages = [
            {"role": "user", "content": f"Question {number}"}
            for number in range(8)
        ]

        history = format_conversation_history(messages)

        self.assertNotIn("User: Question 0", history)
        self.assertNotIn("User: Question 1", history)
        self.assertIn("User: Question 7", history)

    def test_skips_malformed_and_blank_history_entries(self):
        history = format_conversation_history(
            [None, {"role": "user", "content": "   "}, {"role": "user", "content": "  Rahul  "}]
        )
        self.assertEqual(history, "User: Rahul")

    def test_rejects_blank_question_before_creating_agent(self):
        with patch("agent.create_cricket_agent") as create_agent:
            self.assertEqual(
                ask_cricket_agent("   "),
                "Please enter a question.",
            )
        create_agent.assert_not_called()


if __name__ == "__main__":
    unittest.main()
