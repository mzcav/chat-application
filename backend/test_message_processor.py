import unittest
from unittest.mock import patch

from server import MessageProcessor, InvalidMessageException, ConnectionManager


class TestMsgValid(unittest.TestCase):

    def setUp(self):
        self.mp = MessageProcessor(ConnectionManager())

    def test_normal_message(self):
        self.assertTrue(self.mp.msg_valid("hello"))

    def test_one_char(self):
        self.assertTrue(self.mp.msg_valid("a"))

    def test_empty_message(self):
        with self.assertRaises(InvalidMessageException) as cm:
            self.mp.msg_valid("")
        self.assertEqual(cm.exception.code, "message_empty")

    def test_only_spaces(self):
        with self.assertRaises(InvalidMessageException) as cm:
            self.mp.msg_valid("    ")
        self.assertEqual(cm.exception.code, "message_empty")

    def test_only_whitespace_chars(self):
        with self.assertRaises(InvalidMessageException) as cm:
            self.mp.msg_valid("\n\t ")
        self.assertEqual(cm.exception.code, "message_empty")

    def test_500_chars(self):
        self.assertTrue(self.mp.msg_valid("a" * 500))

    def test_501_chars(self):
        with self.assertRaises(InvalidMessageException) as cm:
            self.mp.msg_valid("a" * 501)
        self.assertEqual(cm.exception.code, "message_too_long")

    def test_spaces_around_text(self):
        self.assertTrue(self.mp.msg_valid("  hi  "))


class TestRateCheck(unittest.TestCase):

    def setUp(self):
        self.mp = MessageProcessor(ConnectionManager())
        # rate_check only uses the websocket as a dict key so any object works here
        self.ws = object()

    @patch("server.time.monotonic")
    def test_five_messages_allowed(self, mock_time):
        mock_time.return_value = 100.0
        for i in range(5):
            self.assertTrue(self.mp.rate_check(self.ws))

    @patch("server.time.monotonic")
    def test_sixth_message_blocked(self, mock_time):
        mock_time.return_value = 100.0
        for i in range(5):
            self.mp.rate_check(self.ws)
        with self.assertRaises(InvalidMessageException) as cm:
            self.mp.rate_check(self.ws)
        self.assertEqual(cm.exception.code, "message_rate_limited")

    @patch("server.time.monotonic")
    def test_still_blocked_before_5_seconds(self, mock_time):
        mock_time.return_value = 100.0
        for i in range(5):
            self.mp.rate_check(self.ws)
        mock_time.return_value = 104.9
        with self.assertRaises(InvalidMessageException):
            self.mp.rate_check(self.ws)

    @patch("server.time.monotonic")
    def test_allowed_again_after_5_seconds(self, mock_time):
        mock_time.return_value = 100.0
        for i in range(5):
            self.mp.rate_check(self.ws)
        mock_time.return_value = 105.0
        self.assertTrue(self.mp.rate_check(self.ws))

    @patch("server.time.monotonic")
    def test_spread_out_messages(self, mock_time):
        for t in [100.0, 101.0, 102.0, 103.0, 104.0]:
            mock_time.return_value = t
            self.mp.rate_check(self.ws)

        mock_time.return_value = 104.5
        with self.assertRaises(InvalidMessageException):
            self.mp.rate_check(self.ws)

        # first message from t=100 should be out of the window now
        mock_time.return_value = 105.0
        self.assertTrue(self.mp.rate_check(self.ws))

    @patch("server.time.monotonic")
    def test_blocked_messages_dont_count(self, mock_time):
        mock_time.return_value = 100.0
        for i in range(5):
            self.mp.rate_check(self.ws)
        for i in range(3):
            with self.assertRaises(InvalidMessageException):
                self.mp.rate_check(self.ws)
        self.assertEqual(len(self.mp.message_timestamps[self.ws]), 5)

        mock_time.return_value = 105.0
        self.assertTrue(self.mp.rate_check(self.ws))

    @patch("server.time.monotonic")
    def test_users_tracked_separately(self, mock_time):
        mock_time.return_value = 100.0
        other_ws = object()
        for i in range(5):
            self.mp.rate_check(self.ws)
        self.assertTrue(self.mp.rate_check(other_ws))
        with self.assertRaises(InvalidMessageException):
            self.mp.rate_check(self.ws)

    @patch("server.time.monotonic")
    def test_clear_rate_resets_user(self, mock_time):
        mock_time.return_value = 100.0
        for i in range(5):
            self.mp.rate_check(self.ws)
        self.mp.clear_rate(self.ws)
        self.assertNotIn(self.ws, self.mp.message_timestamps)
        self.assertTrue(self.mp.rate_check(self.ws))


if __name__ == "__main__":
    unittest.main()
