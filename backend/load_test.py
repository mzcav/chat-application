import argparse
import asyncio
import json
import random
import sys
import time

import websockets

# Load test for the SRS performance and reliability requirements:
# 2.3.1.1 (10 users), 2.3.1.2 (95% of messages within 1 sec),
# 2.3.2.1 (1 hour), 2.3.2.2 (every message delivered), 2.3.2.3 (same order for everyone)
#
# Usage: python load_test.py --url ws://localhost:8000 --users 10 --minutes 60

sent_times = {}
received = {}
timer = {"stop": None}
joined = []
dropped = []
errors = []


async def run_user(name, url, start_event, num_users, total_seconds):
    received[name] = []
    try:
        async with websockets.connect(f"{url}/{name}") as ws:
            # other users' events can show up before our own "joined", so skip past them
            while True:
                first = json.loads(await ws.recv())
                if first["type"] == "joined":
                    break
                if first["type"] == "error":
                    errors.append(f"{name} could not join: {first['code']}")
                    return
            joined.append(name)
            if len(joined) == num_users:
                timer["stop"] = time.monotonic() + total_seconds
                print("All users connected, chatting started")
                start_event.set()

            receiver = asyncio.create_task(receive_loop(ws, name))
            await start_event.wait()

            count = 0
            while time.monotonic() < timer["stop"]:
                await asyncio.sleep(random.uniform(2, 6))
                if time.monotonic() >= timer["stop"]:
                    break
                count += 1
                text = f"{name} message {count}"
                sent_times[text] = time.monotonic()
                await ws.send(text)

            # give the last messages time to arrive before leaving
            await asyncio.sleep(3)
            receiver.cancel()
    except (OSError, websockets.exceptions.WebSocketException) as e:
        errors.append(f"{name} connection problem: {e}")


async def receive_loop(ws, name):
    try:
        while True:
            event = json.loads(await ws.recv())
            if event["type"] == "message":
                received[name].append((event["text"], time.monotonic()))
            elif event["type"] == "error":
                errors.append(f"{name} got error: {event['code']}")
    except websockets.exceptions.ConnectionClosed:
        dropped.append(name)


async def print_progress(start_event, total_seconds):
    await start_event.wait()
    while time.monotonic() < timer["stop"]:
        await asyncio.sleep(min(60, max(0, timer["stop"] - time.monotonic())))
        done = (total_seconds - max(0, timer["stop"] - time.monotonic())) / 60
        print(f"  {done:.1f} min done, {len(sent_times)} messages sent so far")


async def main(url, num_users, minutes):
    names = [f"loadtest{i:02d}" for i in range(1, num_users + 1)]
    start_event = asyncio.Event()
    total_seconds = minutes * 60

    print(f"Connecting {num_users} users to {url} for {minutes:g} minute(s)...")
    tasks = [asyncio.create_task(run_user(n, url, start_event, num_users, total_seconds)) for n in names]
    progress = asyncio.create_task(print_progress(start_event, total_seconds))

    try:
        await asyncio.wait_for(start_event.wait(), timeout=15)
    except asyncio.TimeoutError:
        print("Not every user could connect within 15 seconds, stopping")
        for t in tasks + [progress]:
            t.cancel()
        await asyncio.gather(*tasks, progress, return_exceptions=True)
        return

    await asyncio.gather(*tasks)
    await progress


def report(num_users):
    print()
    print("===== Results =====")
    results = []

    results.append(("2.3.1.1", f"{len(joined)}/{num_users} users connected at the same time",
                    len(joined) == num_users))

    still_connected = num_users - len(set(dropped)) if joined else 0
    results.append(("2.3.2.1", f"{still_connected}/{num_users} users stayed connected the whole time",
                    len(joined) == num_users and not dropped))

    missing = 0
    latencies = []
    for name in joined:
        got = {text: t for text, t in received[name]}
        for text, sent_at in sent_times.items():
            if text in got:
                latencies.append(got[text] - sent_at)
            else:
                missing += 1
    expected = len(sent_times) * len(joined)
    results.append(("2.3.2.2", f"{expected - missing}/{expected} message deliveries made it",
                    expected > 0 and missing == 0))

    if latencies:
        latencies.sort()
        under_1s = sum(1 for x in latencies if x <= 1.0) / len(latencies) * 100
        p95 = latencies[int(len(latencies) * 0.95) - 1]
        detail = (f"{under_1s:.1f}% delivered within 1 sec "
                  f"(95th percentile {p95 * 1000:.0f} ms, slowest {latencies[-1] * 1000:.0f} ms)")
        results.append(("2.3.1.2", detail, under_1s >= 95))
    else:
        results.append(("2.3.1.2", "no messages delivered", False))

    orders = [[text for text, _ in received[name]] for name in joined]
    same_order = len(orders) > 0 and len(orders[0]) > 0 and all(o == orders[0] for o in orders)
    results.append(("2.3.2.3", "every user saw messages in the same order" if same_order
                    else "users saw messages in different orders", same_order))

    all_passed = True
    for req, detail, passed in results:
        print(f"[{'PASS' if passed else 'FAIL'}] SRS {req}: {detail}")
        all_passed = all_passed and passed

    print(f"\nTotal messages sent: {len(sent_times)}")
    if errors:
        print(f"Errors ({len(errors)}):")
        for e in errors[:10]:
            print("  " + e)
    return all_passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chat server load test")
    parser.add_argument("--url", default="ws://localhost:8000",
                        help="server address, like ws://localhost:8000 or wss://yourapp.up.railway.app")
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--minutes", type=float, default=60)
    args = parser.parse_args()

    asyncio.run(main(args.url.rstrip("/"), args.users, args.minutes))
    sys.exit(0 if report(args.users) else 1)
