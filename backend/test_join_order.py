import asyncio
import json
import threading
import time
import unittest

import uvicorn
import websockets

import server


# This one runs a real server because the bug only showed up when lots of
# people join at the same time, which TestClient doesn't really do.
class TestJoinOrder(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        server.connection_manager.active.clear()
        server.message_processor.message_timestamps.clear()
        server.connection_manager.lock = asyncio.Lock()
        config = uvicorn.Config(server.app, host="127.0.0.1", port=0, log_level="warning")
        cls.uv = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.uv.run, daemon=True)
        cls.thread.start()
        while not cls.uv.started:
            time.sleep(0.05)
        port = cls.uv.servers[0].sockets[0].getsockname()[1]
        cls.url = f"ws://127.0.0.1:{port}"

    @classmethod
    def tearDownClass(cls):
        cls.uv.should_exit = True
        cls.thread.join(timeout=5)

    def test_many_users_joining_at_once(self):
        problems = asyncio.run(self.join_rounds(rounds=10, users_per_round=10))
        self.assertEqual(problems, [])

    async def join_rounds(self, rounds, users_per_round):
        problems = []
        for r in range(rounds):
            names = [f"r{r}u{i}" for i in range(users_per_round)]
            all_joined = asyncio.Event()
            joined_count = [0]
            results = await asyncio.gather(
                *[self.join_and_watch(n, all_joined, joined_count, users_per_round) for n in names])
            for name, first_event, final_list in results:
                if first_event != "joined":
                    problems.append(f"{name} got '{first_event}' before 'joined'")
                if sorted(final_list) != sorted(names):
                    problems.append(f"{name} ended with user list {sorted(final_list)}")
        return problems

    async def join_and_watch(self, name, all_joined, joined_count, total):
        async with websockets.connect(f"{self.url}/{name}") as ws:
            first = json.loads(await ws.recv())
            users = first.get("users", [])
            joined_count[0] += 1
            if joined_count[0] == total:
                all_joined.set()
            await all_joined.wait()
            # keep reading events until things settle
            while True:
                try:
                    event = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.5))
                except asyncio.TimeoutError:
                    break
                if event["type"] in ("joined", "user_joined", "user_left"):
                    users = event["users"]
            # stay connected a bit so everyone reads the full list before anyone leaves
            await asyncio.sleep(0.5)
            return name, first["type"], users


if __name__ == "__main__":
    unittest.main()
