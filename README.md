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

## Usage
Will add screenshots, use cases, etc

## Contributing

## License
Distributed under the MIT license. See [LICENSE](LICENSE).
