# Running Linguify yourself from the VS Code terminal (development mode)

You need 6 terminals: 5 back-end services (Python/Flask) and 1 front-end (React/Vite).
Every terminal must stay open while you use Linguify.

| Terminal | Folder | Port |
|---|---|---|
| 1 | linguify-identity-svc--main | 5001 |
| 2 | linguify-orchestrator-svc-main | 5002 |
| 3 | linguify-assessment-svc-main | 5003 |
| 4 | linguify-learning-svc-main | 5004 |
| 5 | linguify-portal-svc-main | 5005 |
| 6 | linguify-frontend-web-main | 5173 (website) |

## 0. Open VS Code
File -> Open Folder -> `C:\Linguify\Linguify new`. Then Terminal -> New Terminal (`Ctrl + backtick`).
New terminal = click **+** in the terminal panel. Every new terminal starts in `C:\Linguify\Linguify new`.

## 1. Check the databases (first terminal)
```powershell
Get-Service MySQL80, MongoDB
```
Both must say Running.

## 2. Terminal 1 - Identity
```powershell
cd linguify-identity-svc--main
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## 3. Terminal 2 - Orchestrator (click +)
```powershell
cd linguify-orchestrator-svc-main
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## 4. Terminal 3 - Assessment (click +)
```powershell
cd linguify-assessment-svc-main
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## 5. Terminal 4 - Learning (click +)
```powershell
cd linguify-learning-svc-main
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## 6. Terminal 5 - Portal (click +)
```powershell
cd linguify-portal-svc-main
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## 7. Terminal 6 - Front-end website (click +)
```powershell
cd linguify-frontend-web-main
npm install
npm run dev
```

## 8. Open the browser
http://localhost:5173

## Stop
`Ctrl + C` in each terminal.

## Notes
- `pip install -r requirements.txt` and `npm install` are only needed the first time (or on a new computer).
  Afterwards you can skip them: `cd`, `Activate.ps1`, `python run.py` / `npm run dev`.
- `(.venv)` at the start of the terminal line means the virtual environment is active.
- New computer without a `.venv` folder: run `python -m venv .venv` inside the service folder before `Activate.ps1`.
- `Activate.ps1 cannot be loaded because running scripts is disabled`: run once
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and answer `Y`.
- Port already in use: the background copy (`Start Linguify.cmd`) is running. Stop it with
  `powershell -ExecutionPolicy Bypass -File "C:\Linguify\Linguify new\hosting\stop_linguify.ps1"`.
- The website settings for this mode are in `linguify-frontend-web-main\.env.development`.

## Production-style alternative (one website address, port 8080)
`npm run build` in the front-end, then in `hosting`: `powershell -ExecutionPolicy Bypass -File start_linguify.ps1`
(or double-click `Start Linguify.cmd`), and open http://127.0.0.1:8080.
