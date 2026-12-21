import unittest

from agent import format_conversation_history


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


if __name__ == "__main__":
    unittest.main()
