# Windows desktop installation

Open the repository folder containing main.py in PowerShell. Use the project Python environment. For a new client environment run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r frontend/requirements.txt
.\.venv\Scripts\python.exe main.py --profile "$HOME\Downloads\portal-team.json"
```

Choose the private profile issued for the running backend and sign in with the assigned portal account. The backend laptop must be reachable on the team network. The profile supplies the trusted certificate. Check the host address with the backend developer and verify both device clocks if TLS verification fails. After access changes, sign in again. Phone attendance needs a trusted HTTPS mobile origin configured on the host. Desktop installation requires only the frontend dependencies.
