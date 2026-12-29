# Group Location Sharing

Share your live location with the groups you choose, with a separate on/off switch per group.

- [Architecture](docs/architecture.md): the project baseline
- [Decision log](docs/decisions.md): what was decided since, and why

## Set up the backend

Needs Python 3.14 and PostgreSQL 18 running locally. From the `backend` folder:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\create_database.py
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m pytest
```

`create_database.py` asks for your PostgreSQL admin password once. It creates a separate
login for this app, one database for the app and one for tests, and writes the connection
details to `backend/.env`.
