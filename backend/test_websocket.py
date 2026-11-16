import asyncio
import unittest

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import server


class TestWebSocket(unittest.TestCase):

    def setUp(self):
        # the server keeps users and rate limits in global objects so reset them between tests
        server.connection_manager.active.clear()
        server.message_processor.message_timestamps.clear()
        server.connection_manager.lock = asyncio.Lock()
        self.client = TestClient(server.app)

    def test_join(self):
        with self.client.websocket_connect("/ben") as ws:
            data = ws.receive_json()
            self.assertEqual(data["type"], "joined")
            self.assertEqual(data["username"], "ben")
            self.assertEqual(data["users"], ["ben"])

    def test_second_user_sees_both_names(self):
        with self.client.websocket_connect("/ben") as ws1:
            ws1.receive_json()
            with self.client.websocket_connect("/jaelin") as ws2:
                data = ws2.receive_json()
                self.assertEqual(data["type"], "joined")
                self.assertCountEqual(data["users"], ["ben", "jaelin"])

                data = ws1.receive_json()
                self.assertEqual(data["type"], "user_joined")
                self.assertEqual(data["username"], "jaelin")

    def test_invalid_username(self):
        with self.client.websocket_connect("/ab") as ws:
            data = ws.receive_json()
            self.assertEqual(data["type"], "error")
            self.assertEqual(data["code"], "username_invalid_length")
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()

    def test_bad_characters_in_username(self):
        with self.client.websocket_connect("/ben!!") as ws:
            data = ws.receive_json()
            self.assertEqual(data["code"], "username_invalid_chars")

    def test_username_taken(self):
        with self.client.websocket_connect("/micah") as ws1:
            ws1.receive_json()
            with self.client.websocket_connect("/micah") as ws2:
                data = ws2.receive_json()
                self.assertEqual(data["type"], "error")
                self.assertEqual(data["code"], "username_taken")

    def test_message_goes_to_everyone(self):
        with self.client.websocket_connect("/ben") as ws1:
            ws1.receive_json()
            with self.client.websocket_connect("/will") as ws2:
                ws2.receive_json()
                ws1.receive_json()

                ws1.send_text("hey whats up")
                for ws in [ws1, ws2]:
                    data = ws.receive_json()
                    self.assertEqual(data["type"], "message")
                    self.assertEqual(data["username"], "ben")
                    self.assertEqual(data["text"], "hey whats up")

    def test_empty_message_error(self):
        with self.client.websocket_connect("/ben") as ws:
            ws.receive_json()
            ws.send_text("   ")
            data = ws.receive_json()
            self.assertEqual(data["type"], "error")
            self.assertEqual(data["code"], "message_empty")

    def test_long_message_error(self):
        with self.client.websocket_connect("/ben") as ws:
            ws.receive_json()
            ws.send_text("a" * 501)
            data = ws.receive_json()
            self.assertEqual(data["code"], "message_too_long")

    def test_rate_limit(self):
        with self.client.websocket_connect("/ben") as ws:
            ws.receive_json()
            for i in range(5):
                ws.send_text("msg " + str(i))
                data = ws.receive_json()
                self.assertEqual(data["type"], "message")
            ws.send_text("one too many")
            data = ws.receive_json()
            self.assertEqual(data["type"], "error")
            self.assertEqual(data["code"], "message_rate_limited")

    def test_leave(self):
        with self.client.websocket_connect("/ben") as ws1:
            ws1.receive_json()
            with self.client.websocket_connect("/will") as ws2:
                ws2.receive_json()
                ws1.receive_json()
            data = ws1.receive_json()
            self.assertEqual(data["type"], "user_left")
            self.assertEqual(data["username"], "will")
            self.assertEqual(data["users"], ["ben"])

    def test_name_free_after_leaving(self):
        with self.client.websocket_connect("/ben") as ws:
            ws.receive_json()
        with self.client.websocket_connect("/ben") as ws:
            data = ws.receive_json()
            self.assertEqual(data["type"], "joined")


if __name__ == "__main__":
    unittest.main()
