# Stride Shoes: booking website

A full-stack shoe store booking site built with Flask, SQLite, HTML and CSS.

- Three steps: pick a shoe, schedule a visit, track the booking
- The admin page updates each booking status, and the tracker refreshes every 15 seconds
- Booking form with server-side validation and CSRF protection
- Bookings stored in SQLite (`bookings.db`, created automatically)
- Password-protected admin page at `/admin` with CSV download

## Run on Windows (PowerShell)

```powershell
py -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
$env:ADMIN_PASSWORD = "choose-a-password"
venv\Scripts\python app.py
```

Open http://127.0.0.1:5000. The admin page is http://127.0.0.1:5000/admin (username `admin`).

## Put it on GitHub

Create an empty repository on github.com, then run this inside the project folder:

```powershell
git init
git add .
git commit -m "Shoe store booking website"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/shoe-store-booking.git
git push -u origin main
```

## Get a live link (Render)

GitHub Pages serves only static files, so it cannot run this app.

1. On render.com, create a **Web Service** from your GitHub repository.
2. Build command: `pip install -r requirements.txt`
3. Start command: `gunicorn app:app`
4. Add environment variables `ADMIN_PASSWORD` and `SECRET_KEY` (two different long random values).

**Data warning:** on a free host without a persistent disk, the SQLite file is erased on restarts and redeploys.
Use it for demos only. For real customers, use a hosted database or a persistent disk.

## Privacy

`bookings.db` and CSV exports are in `.gitignore`. Never commit customer details to GitHub.
