# Real-Time Chat Application
A simple web application that allows multiple users to connect and exchange real-time text messages with each other.

## Features
- Join with a username (3-16 characters: letters, digits, underscores, dashes)
- Send plain-text messages (up to 500 characters) in real time
- Switch between light and dark mode
- Receive join, leave, and error notices
- View a live list of connected users, updated as people join and leave
- Rate limit of 5 messages per 5 seconds per user
- Unexpected disconnections detected and affected users returned to the join screen

## Getting Started
### Requirements
- Python 3.12-3.14
- Git
#### 1. Clone the repository
In a terminal, enter:
```
git clone https://github.com/mzcav/chat-application.git
cd chat-application
```
#### 2. Create and activate a virtual environment
##### macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
```
##### Windows
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
#### 3. Install dependencies
```
python -m pip install -r requirements.txt
```
#### 4. Start the backend server
Navigate to the project root directory, and run:
```
python -m uvicorn backend.server:app --reload --host 0.0.0.0 --ws-ping-interval 5 --ws-ping-timeout 5
```
#### 5. Start the frontend server
Open a second terminal, navigate to the project root, and run:
```
python -m http.server 8080 --directory client --bind 0.0.0.0
```
#### 6. Open the application
Open the following address in your (Chrome, Firefox, or Safari) browser. To open it from another device on the same network, replace `localhost` with the IP address of the computer running the servers:
```
http://localhost:8080
```

## Usage
1. Open the application in your browser (see Getting Started).
2. Enter a username and select **Join chat**.
3. Type a message, optionally using the emoji picker, and select **Send**.
4. Select **Leave chat** to disconnect.
### Desktop
![Join](docs/screenshots/desktop-join-lightmode.png)
![Chat](docs/screenshots/desktop-chat-lightmode.png)
![Chat](docs/screenshots/desktop-chat-darkmode.png)
### Mobile
![Chat](docs/screenshots/mobile-chat-darkmode.GIF)

## Tech Stack
- Frontend: HTML, CSS, JavaScript
- Backend: Python, FastAPI
- Communication: WebSockets
- Testing: pytest, unittest
- CI: GitHub Actions

## Compatibility
- Browsers: Chrome, Firefox, and Safari
- Operating Systems: macOS, Windows, and Linux (for running the backend)
- Mobile: iOS Safari

## Running the Tests
The tests are in the `backend` folder. They check the username rules, the message rules, the rate limit, and the full join/send/leave flow over a real WebSocket connection.
#### 1. Install the test packages
With your virtual environment activated:
```
python -m pip install pytest httpx2
```
#### 2. Run the tests
From the project root directory:
```
cd backend
python -m pytest -v
```
Every test should say `PASSED`. The tests also run automatically on GitHub every time someone pushes to `main` (see the Actions tab).

### Load Test
`backend/load_test.py` checks the performance and reliability requirements (SRS 2.3.1.1, 2.3.1.2, 2.3.2.1, 2.3.2.2, 2.3.2.3). It connects 10 fake users, has them chat for an hour, then prints PASS or FAIL for each requirement.

Start the backend server first (step 4 above), then in another terminal from the project root:
```
python backend/load_test.py --url ws://localhost:8000 --users 10 --minutes 60
```
For a quick check, use `--minutes 1`.

## Known Limitations
- No accounts or chat history. A server restart clears everything.
- Private messaging and file sharing are not supported.
- Messages are not end-to-end encrypted.

## License
Distributed under the MIT license. See [LICENSE](LICENSE).
