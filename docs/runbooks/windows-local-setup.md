# Run Agrodesk on Windows

Install Docker Desktop with Linux containers enabled and Python 3.12 with the
Windows Python launcher. Start Docker Desktop, open PowerShell in the cloned
repository and update your copy after REPO-15 merges.

```powershell
git switch main
git pull --ff-only
docker compose up -d --wait db redis
```

Start the API in the same terminal. The checked-in example contains the
development database and Redis settings.

```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location apps/api
if (-not (Test-Path .env)) { Copy-Item ../../.env.example .env }
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Run each command after the previous one succeeds. Keep the API terminal open.
[API health](http://localhost:8000/health) should return `{"status":"ok"}`.

In a second PowerShell terminal opened at the repository root, start the web app.

```powershell
docker compose up -d web
docker compose logs -f web
```

When Next.js is ready, open [Agrodesk](http://localhost:3000). The first start
installs the web dependencies. During local phone sign-in, use the verification
code printed in the API terminal under `[FAKE SMS]`.

For background jobs, open a third terminal at the repository root and run the
Celery worker with the Windows-compatible solo pool.

```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location apps/api
.\.venv\Scripts\python.exe -m celery -A app.jobs worker --pool=solo -l info -Q agrodesk
```

For scheduled jobs, open a fourth terminal at the repository root and run Celery
Beat.

```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location apps/api
.\.venv\Scripts\python.exe -m celery -A app.jobs beat -l info
```

To stop the app, press Ctrl+C in the API and Celery terminals, then run
`docker compose stop` from the repository root. Your local database is retained.
