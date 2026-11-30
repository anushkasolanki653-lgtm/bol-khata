# Bol Khata

A voice-first digital udhaar ledger prototype for small shops. It includes customer records, credit entries, repayments, a dashboard, recent transactions and browser speech input with a manual fallback.

## Run with Docker (recommended)

Requirements: Docker Desktop with Docker Compose.

```bash
docker compose up --build
```

Open http://localhost:3000. The app seeds a few clearly illustrative demo customers on the first run. Data is persisted in the `bol_khata_data` Docker volume.

Stop with `Ctrl+C`, then optionally run `docker compose down`. To remove the stored demo and transaction data too, run `docker compose down -v`.

## Run locally without Docker

Python 3.11+ recommended.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 3000
```

Open http://localhost:3000. Local database defaults to `/data/bolkhata.db`; set `DATABASE_PATH=./bolkhata.db` if you want a database file in the project directory. PowerShell: `$env:DATABASE_PATH='./bolkhata.db'` before starting Uvicorn.

## Voice input

Voice input uses the browser Web Speech API (where supported) and asks the user to review the parsed customer, amount and transaction type before saving. Browser speech recognition availability and language quality vary; manual entry is always available. No speech is sent to this application's backend until a user confirms and saves the entry.

## API

- `GET /api/health`
- `GET /api/dashboard`
- `GET /api/customers/{id}`
- `POST /api/customers`
- `GET /api/transactions`
- `POST /api/transactions`

## Notes

This is a hackathon prototype, not accounting or financial advice software. Demo customer data is fictional. Amounts are stored as numeric rupees in SQLite. For a production release, add authentication, authorization, backups, audit controls, data export and stronger financial validation.

## Run tests

```bash
pip install -r requirements.txt
pytest -q
```

The tests use a separate temporary SQLite database and cover the health endpoint, demo data, customer creation, credit, repayment, overpayment protection and invalid requests.
