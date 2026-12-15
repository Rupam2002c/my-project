# CareDesk

CareDesk is a hospital data management web application built with **Python**, **Flask**, and **SQLite**.

## Features

- Staff login and logout
- Dashboard with patient and doctor statistics
- Add, edit, and delete patient records
- Search patients by ID, name, condition, or doctor
- Sort patient records by table columns
- SQLite database initialized automatically on first run

## Project structure

```text
CareDesk/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── static/
│   └── style.css
└── templates/
    ├── base.html
    ├── dashboard.html
    ├── login.html
    ├── patient_form.html
    └── patients.html
```

## Setup

1. Create and activate a Python virtual environment.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Set a strong secret key and initial admin password before starting the app:

   **Windows PowerShell**

   ```powershell
   $env:SECRET_KEY = "replace-with-a-long-random-secret"
   $env:ADMIN_PASSWORD = "choose-a-strong-password"
   python app.py
   ```

   **macOS / Linux**

   ```bash
   export SECRET_KEY="replace-with-a-long-random-secret"
   export ADMIN_PASSWORD="choose-a-strong-password"
   python app.py
   ```

4. Open `http://127.0.0.1:5000` in your browser and sign in with username `admin` and the `ADMIN_PASSWORD` you set.

The SQLite database (`hospital.db`) is created locally when the application starts. It is intentionally excluded from this repository so patient records are not published.

## Notes

- Do not commit real patient information, database files, passwords, or secret keys.
- The application is a learning/demo project; review and harden authentication, authorization, CSRF protection, and deployment settings before using it with real patient data.
