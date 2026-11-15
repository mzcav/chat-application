# Real-Time Chat Application
A simple web application that allows multiple users to connect and exchange real-time text messages with each other.

## Getting Started
The following instructions describe how to run the application in its current development state. The setup process may change as development progresses.
### Requirements
- Python 3.12-3.14
- Git
#### 1. Clone the repository
#### 2. Create and activate a virtual environment
##### macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
```
##### Windows
```powershell
python3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
#### 3. Install dependencies
```
python -m pip install -r requirements.txt
```
#### 4. Start the backend server
From the project root directory:
```
python -m uvicorn backend.server:app --reload --host 0.0.0.0 --ws-ping-interval 5 --ws-ping-timeout 5
```
#### 5. Start the frontend server
Open a second terminal, navigate to the project root, and enter:
```
python -m http.server 8080 --directory client --bind 0.0.0.0
```
#### 6. Open the application
Open the following address in your browser, replacing localhost with the IP address of the computer running the frontend server:
```
http://localhost:8080
```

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
To test the deployed server instead, use its address with `wss://`, like `--url wss://your-app.up.railway.app`. For a quick check, use `--minutes 1`.

## Usage
Will add screenshots, use cases, etc

## Contributing

## License
Distributed under the MIT license. See [LICENSE](LICENSE).
