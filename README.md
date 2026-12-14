# Canteen Khata

Credit (khata) manager for a college canteen, written in Python with OOP.
It registers customers, records purchases and payments, and reminds returning customers of unpaid dues.

## Features
- Separate credit limits for students and faculty, with a faculty discount
- Terminal version (`canteen_khata.py`) and web version (`app.py`)
- PIN-protected counter
- JSON file locally, PostgreSQL online

## Run locally
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000 (local PIN: 1234).

## Deploy (Render + Neon)
1. Create a project on neon.com and copy its connection string.
2. On render.com create a Web Service from this repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Environment variables: `DATABASE_URL` (Neon string), `KHATA_PIN` (a long PIN), `SECRET_KEY` (random text), `TZ` = `Asia/Kolkata`.

## OOP concepts
`Student` and `Faculty` inherit `Member`; `DatabaseCanteen` inherits `Canteen` and overrides `load` and `save`. The purchase history is private.

## Limits
Built as a learning project for one counter. All records are stored in a single row, so it is not meant for several counters writing at once.
