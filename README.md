# Rick's Web Development: backend

Python (Flask) + SQLite. No other services needed.

## Run on your computer
    pip install -r requirements.txt
    export ADMIN_PASSWORD='a-long-password-you-choose'
    export SECRET_KEY='any-long-random-text'
    python app.py
Open http://localhost:5000 (site) and http://localhost:5000/admin (leads).
On Windows use `set` instead of `export`.

## Put it online (PythonAnywhere free plan works)
1. Upload this folder, create a Flask web app pointing at `app.py`.
2. In the web app's environment/WSGI file set ADMIN_PASSWORD, SECRET_KEY and PRODUCTION=1.
3. Reload. The site is at your PythonAnywhere address; admin is at /admin.

## What it does
- The website's "Send this to Rick on WhatsApp" button also saves the enquiry (shop type, package, features, optional name and phone).
- /admin lists enquiries, lets you set a status, add notes, open WhatsApp, delete, and export CSV.
- Spam protection: honeypot field, 5 enquiries per 10 minutes per visitor, 8 login tries per 15 minutes.

## Before launch
- Set your own number: in static/index.html change PHONE="233XXXXXXXXX".
- Back up leads.db now and then.
- Never upload leads.db, your passwords or your keys to GitHub (the .gitignore already blocks leads.db and .env).
