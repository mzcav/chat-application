#Please feel free to edit or let me know of any changes/fixes I should make!

import asyncio
import re
import time
from collections import deque
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
# CHANGED: removing HTMLResponse import because it was unused

app = FastAPI()

#WEBSOCKET
#Connects to websocket through ConnectionManager connect function. Checks for errors and disconnects if needed.
#Awaits for messages and then broadcasts them. There is a lot of exception handling for WebSocketDisconnect really
#anytime a message is sent throughout this file. If a user is disconnected they will be removed from the active list
#and departure announced.
@app.websocket("/{user}")
async def websocket_endpoint(ws: WebSocket, user: str):
    if await connection_manager.connect(ws, user):
    # CHANGED: Try/except now only wraps the validation
        try:
            while True:
                msg = await ws.receive_text()
                try:
                    message_processor.msg_valid(msg)
                    message_processor.rate_check(ws)
                except InvalidMessageException as e:
                    await notification_handler.send_error(ws, e)
                    continue

                # CHANGED: Sends a JSON event so the client can identify the username and text separately
                # CHANGED: goes through broadcast_message so it takes the lock (see ConnectionManager)
                await connection_manager.broadcast_message({
                    "type": "message",
                    "username": user,
                    "text": msg
                })
        except WebSocketDisconnect:
            pass
        finally:
            await connection_manager.disconnect(ws)
            message_processor.clear_rate(ws)

#Used for usernames under minimum length or over maximum length. See UserRegistry Class.
class InvalidUsernameException(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

#Used for usernames that are already active. See UserRegistry Class.
class UnavailableUserException(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

#Used for messages that are < 1 or > 500.
class InvalidMessageException(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

#Connection Manager which makes calls to many other classes to manage usernames, messages, and notifications.
class ConnectionManager:

    #Creates a dict for all active websockets and corresponding usernames
    # CHANGED: Added a lock so joins, leaves, and messages go out one at a time. Before this, when
    # people joined at the same time a new user could get someone else's event before their own
    # "joined" event, and sometimes ended up with a user list that was missing someone.
    def __init__(self):
        self.active: dict[WebSocket, str] = {}
        self.lock = asyncio.Lock()

    #Connects to the websocket. Makes calls to UserRegistry for checks and throws exceptions as necessary. Error
    #messages are processed through the notification-handler before user is disconnected if necessary. If username
    #passes, the websocket and its username is added to active dict, and they are announced.
    # CHANGED: Adding await to send errors as JSON events.
    # CHANGED: Everything after accept happens while holding the lock, so the new user always
    # gets "joined" first and nobody else's join/leave/message can sneak in before it.
    async def connect(self, ws: WebSocket, user: str) -> bool:
        await ws.accept()
        async with self.lock:
            try:
                user_registry.user_valid(user)
                user_registry.user_available(user)
            except (InvalidUsernameException, UnavailableUserException) as e:
                await notification_handler.send_error(ws, e)
                await self._close_websocket(ws)
                return False
            self.active[ws] = user
            await notification_handler.announce_join(ws, user)
        return True

    #WebSocket's corresponding username is saved before the entry is popped from dict.
    #The user leaving is announced and the connection is closed.
    # CHANGED: pop(ws, None) returns None instead of raising KeyError.
    # CHANGED: disconnect takes the lock, _remove is the part that runs once we have it.
    async def disconnect(self, ws: WebSocket):
        async with self.lock:
            await self._remove(ws)

    async def _remove(self, ws: WebSocket):
        user = self.active.pop(ws, None)
        if user is None:
            return
        await notification_handler.announce_leave(user)
        await self._close_websocket(ws)

    # Closing a socket that's already closed raises an error, so we catch it and ignore.
    async def _close_websocket(self, ws: WebSocket):
        try:
            await ws.close()
        except (WebSocketDisconnect, RuntimeError, OSError):
            pass

    #Returns a list from the values of the dict (usernames)
    def get_user_list(self) -> list[str]:
        user_list = list(self.active.values())
        return user_list

    # CHANGED: Sends a JSON event to one client and returns whether it was successful.
    async def send_to(self, ws: WebSocket, event: dict) -> bool:
        try:
            await ws.send_json(event)
            return True
        except (WebSocketDisconnect, RuntimeError, OSError):
            return False

    # CHANGED: Chat messages use this so they wait their turn behind joins and leaves.
    async def broadcast_message(self, event: dict):
        async with self.lock:
            await self.broadcast(event)

    # CHANGED: Sends a JSON event to all active websockets with optional
    # exclusion of one client. Removes connections that don't receive the event.
    # CHANGED: Only call this while holding the lock (it calls _remove, not disconnect,
    # because asyncio locks can't be taken twice by the same task).
    async def broadcast(self, event: dict, exclude: Optional[WebSocket] = None):
        disconnected_clients = []
        for ws in list(self.active):
            if ws is exclude:
                continue
            if not await self.send_to(ws, event):
                disconnected_clients.append(ws)
        for ws in disconnected_clients:
            await self._remove(ws)

connection_manager = ConnectionManager()

#NotificationHandler sends messages for player count changes, user lists, and errors.
class NotificationHandler:

    #Pulls from connection manager.
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    #Sends a message to all active websockets for a user joining. Includes exception handling.
    # CHANGED: Sends a JSON event with the updated list.
    async def announce_join(self, ws: WebSocket, user: str):
        users = self.connection_manager.get_user_list()
        await self.connection_manager.send_to(
            ws,
            {"type": "joined", "username": user, "users": users}
        )
        await self.connection_manager.broadcast(
            {"type": "user_joined", "username": user, "users": users},
            exclude=ws
        )

    #Sends a message to all active websockets for a user leaving. Includes exception handling.
    # CHANGED: Sends a JSON event, includes the updated list of connected users.
    async def announce_leave(self, user: str):
        users = self.connection_manager.get_user_list()
        await self.connection_manager.broadcast(
            {"type": "user_left", "username": user, "users": users}
        )

    # CHANGED: User lists are now included in join and leave events,
    # so a separate update_user_list() method is unnecessary.

    # CHANGED: Sends a JSON event so the frontend can identify it
    async def send_error(
            self,
            ws: WebSocket,
            error: InvalidUsernameException | UnavailableUserException | InvalidMessageException
        ):
        await self.connection_manager.send_to(
            ws,
            {"type": "error", "code": error.code}
        )
notification_handler = NotificationHandler(connection_manager)

#UserRegistry handles username requirements and checks with exception raising.
class UserRegistry:

    MIN_NAME_LENGTH = 3
    MAX_NAME_LENGTH = 16
    NAME_PATTERN = re.compile(r"[A-Za-z0-9_-]+")

    #Pulls from connection manager.
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    #Checks if user length is within parameters. Raises exception with detailed message.
    def user_valid(self, user: str) -> bool:
        if(len(user) < self.MIN_NAME_LENGTH or len(user) > self.MAX_NAME_LENGTH):
            raise InvalidUsernameException("username_invalid_length")
        if not self.NAME_PATTERN.fullmatch(user):
            raise InvalidUsernameException("username_invalid_chars")
        return True

    #Checks if username is available. Raises exception with appropriate message.
    def user_available(self, user: str) -> bool:
        if user in self.connection_manager.get_user_list():
            raise UnavailableUserException("username_taken")
        return True
user_registry = UserRegistry(connection_manager)

#MessageProcessor Class ensures messages are appropriate length. Passes if so, otherwise raises an exception.
class MessageProcessor:

    MAX_MESSAGE_LENGTH = 500
    # Maximum number of messages allowed within the rate-limiting window.
    MAX_MESSAGES_PER_WINDOW = 5
    RATE_WINDOW_SECONDS = 5
    # CHANGED: Removed MIN_MESSAGE_LENGTH as empty messages are checked separately.

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
        self.message_timestamps: dict[WebSocket, deque[float]] = {}

    def msg_valid(self, msg: str) -> bool:
        if msg.strip() == "":
            raise InvalidMessageException("message_empty")
        if len(msg) > self.MAX_MESSAGE_LENGTH:
            raise InvalidMessageException("message_too_long")
        return True

    def rate_check(self, ws: WebSocket) -> bool:
        now = time.monotonic()
        timestamps = self.message_timestamps.setdefault(ws, deque())

        while timestamps and now - timestamps[0] >= self.RATE_WINDOW_SECONDS:
            timestamps.popleft()

        if len(timestamps) >= self.MAX_MESSAGES_PER_WINDOW:
            raise InvalidMessageException("message_rate_limited")
        timestamps.append(now)
        return True

    def clear_rate(self, ws: WebSocket) -> None:
        self.message_timestamps.pop(ws, None)
message_processor = MessageProcessor(connection_manager)
