#Please feel free to edit or let me know of any changes/fixes I should make!

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

app = FastAPI()

#WEBSOCKET
#Connects to websocket through ConnectionManager connect function. Checks for errors and disconnects if needed.
#Awaits for messages and then broadcasts them. There is a lot of exception handling for WebSocketDisconnect really
#anytime a message is sent throughout this file. If a user is disconnected they will be removed from the active list
#and departure announced.
@app.websocket("/{user}")
async def websocket_endpoint(ws: WebSocket, user: str):
    if await connection_manager.connect(ws, user):
        while True:
            try:
                msg = await ws.receive_text()
                message_processor.msg_valid(msg)
                await connection_manager.broadcast_message(user + ": " + msg)
            except WebSocketDisconnect:
                connection_manager.active.pop(ws)
                await notification_handler.announce_leave(user)
            except InvalidMessageException as e:
                notification_handler.send_error(ws, e)

#Used for usernames under minimum length or over maximum length. See UserRegistry Class.
class InvalidUsernameException(Exception):
    pass

#Used for usernames that are already active. See UserRegistry Class.
class UnavailableUserException(Exception):
    pass

#Used for messages that are < 1 or > 500.
class InvalidMessageException(Exception):
    pass

#Connection Manager which makes calls to many other classes to manage usernames, messages, and notifications.
class ConnectionManager:

    #Creates a dict for all active websockets and corresponding usernames
    def __init__(self):
        self.active: dict[WebSocket, str] = {}

    #Connects to the websocket. Makes calls to UserRegistry for checks and throws exceptions as necessary. Error
    #messages are processed through the notification-handler before user is disconnected if necessary. If username
    #passes, the websocket and its username is added to active dict, and they are announced.
    async def connect(self, ws: WebSocket, user: str) -> bool:
        await ws.accept()
        try:
            user_registry.user_valid(user)
            user_registry.user_available(user)
        except InvalidUsernameException as e:
            notification_handler.send_error(ws, e)
            await self.disconnect(ws)
            return False
        except UnavailableUserException as e:
            notification_handler.send_error(ws, e)
            await self.disconnect(ws)
            return False
        self.active[ws] = user
        await notification_handler.announce_join(user)
        return True

    #WebSocket's corresponding username is saved before the entry is popped from dict.
    #The user leaving is announced and the connection is closed.
    async def disconnect(self, ws: WebSocket):
        user = self.active.get(ws)
        self.active.pop(ws)
        await notification_handler.announce_leave(user)
        await notification_handler.update_user_list()
        try:
            await ws.close()
        except RuntimeError:
            pass

    #Returns a list from the values of the dict (usernames)
    def get_user_list(self) -> list[str]:
        user_list = list(self.active.values())
        return user_list

    #For every websocket in active dict the msg passed is sent. Included the
    #WebSocketDisconnect handling.
    async def broadcast_message(self, msg: str):
        for ws in self.active:
             try:
                 await ws.send_text(msg)
             except WebSocketDisconnect:
                  await self.disconnect(ws)
connection_manager = ConnectionManager()

#NotificationHandler sends messages for player count changes, user lists, and errors.
class NotificationHandler:

    #Pulls from connection manager.
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    #Sends a message to all active websockets for a user joining. Includes exception handling.
    async def announce_join(self, user: str):
        for ws in self.connection_manager.active:
            try:
                await ws.send_text(user + " has connected.")
                await self.update_user_list()
            except WebSocketDisconnect:
                await connection_manager.disconnect(ws)

    #Sends a message to all active websockets for a user leaving. Includes exception handling.
    async def announce_leave(self, user: str):
        for ws in self.connection_manager.active:
            try:
                await ws.send_text(user + " has disconnected.")
            except WebSocketDisconnect:
                await connection_manager.disconnect(ws)

    #Sends a formatted list of active users pulled from the connection manager function.
    async def update_user_list(self):
        for ws in connection_manager.active:
            try:
                await ws.send_json(connection_manager.get_user_list())
            except WebSocketDisconnect:
                await connection_manager.disconnect(ws)

    #Sends an error to appropriate websocket with passed exception message.
    def send_error(self, ws: WebSocket, error: Exception):
        ws.send_text(str(error))
notification_handler = NotificationHandler(connection_manager)

#UserRegistry handles username requirements and checks with exception raising.
class UserRegistry:

    MIN_NAME_LENGTH = 3
    MAX_NAME_LENGTH = 16

    #Pulls from connection manager.
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    #Checks if user length is within parameters. Raises exception with detailed message.
    def user_valid(self, user: str) -> bool:
        if(len(user) < self.MIN_NAME_LENGTH):
            raise InvalidUsernameException("Username must be at least " + str(self.MIN_NAME_LENGTH) + " characters long.")
        if(len(user) > self.MAX_NAME_LENGTH):
            raise InvalidUsernameException("Username must be at most " + str(self.MAX_NAME_LENGTH) + " characters long.")
        return True

    #Checks if username is available. Raises exception with appropriate message.
    def user_available(self, user: str) -> bool:
        if user in self.connection_manager.get_user_list():
            raise UnavailableUserException("Username is taken.")
        return True
user_registry = UserRegistry(connection_manager)

#MessageProcessor Class ensures messages are appropriate length. Passes if so, otherwise raises an exception.
class MessageProcessor:

    MAX_MESSAGE_LENGTH = 500
    MIN_MESSAGE_LENGTH = 1

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager

    def msg_valid(self, msg: str) -> bool:
        if (len(msg) > self.MAX_MESSAGE_LENGTH or len(msg) < self.MIN_MESSAGE_LENGTH):
            raise InvalidMessageException("Message must be between " + str(self.MIN_MESSAGE_LENGTH) + " and " + str(self.MAX_MESSAGE_LENGTH) + " characters long.")
        return True
message_processor = MessageProcessor(connection_manager)
