import unittest

from app.api.routes.configuration_routes import (
    CHAT_HISTORY_MAX_CHARS,
    CHAT_MESSAGE_MAX_CHARS,
    _trim_chat_history,
)


def _msg(role: str, size: int) -> dict:
    return {"role": role, "content": "x" * size}


class ChatHistoryLimitTests(unittest.TestCase):
    def test_short_history_is_kept_intact(self):
        items = [_msg("user", 10), _msg("assistant", 10), _msg("user", 10)]
        self.assertEqual(_trim_chat_history(items), items)

    def test_oldest_messages_are_dropped_to_fit_budget(self):
        items = [_msg("user", 30000), _msg("assistant", 30000), _msg("user", 30000)]
        trimmed = _trim_chat_history(items)
        total = sum(len(item["content"]) for item in trimmed)
        self.assertLessEqual(total, CHAT_HISTORY_MAX_CHARS)
        self.assertEqual(trimmed[-1]["role"], "user")
        # Sobrou uma resposta do assistente antes da ultima pergunta; ela sai para a conversa comecar com o usuario.
        self.assertEqual(len(trimmed), 1)

    def test_last_message_is_always_kept_even_if_it_alone_fills_budget(self):
        items = [_msg("user", 5), _msg("assistant", CHAT_MESSAGE_MAX_CHARS), _msg("user", CHAT_MESSAGE_MAX_CHARS)]
        trimmed = _trim_chat_history(items)
        self.assertEqual(trimmed[-1]["content"], "x" * CHAT_MESSAGE_MAX_CHARS)

    def test_conversation_starts_with_user_message(self):
        items = [_msg("user", 30000), _msg("assistant", 30000), _msg("assistant", 100), _msg("user", 100)]
        trimmed = _trim_chat_history(items)
        self.assertEqual(trimmed[0]["role"], "user")
        self.assertEqual(trimmed[-1]["role"], "user")

    def test_individual_message_is_capped(self):
        trimmed = _trim_chat_history([_msg("user", CHAT_MESSAGE_MAX_CHARS + 500)])
        self.assertEqual(len(trimmed[0]["content"]), CHAT_MESSAGE_MAX_CHARS)


if __name__ == "__main__":
    unittest.main()
