# HEALTHCARE 360

HEALTHCARE 360 is a professional Community Service Project mini application for conducting an anonymous community survey on chronic diseases and preventive healthcare practices in Powerpet, Eluru, Andhra Pradesh.

## Demo account

- Email: `admin@healthcare360.local`
- Password: `Admin@360`

The password is hashed with Werkzeug and is never stored as plaintext.

## Features

- Session-based authentication and volunteer/admin roles
- Anonymous, validated community survey
- SQLite persistence
- Dynamic dashboard statistics and Chart.js analytics
- Search, filtering, pagination and record management
- CSV export and PDF report export
- Health-awareness education
- Light/dark mode and responsive layout
- CSRF protection and secure session cookies
- 36 synthetic demo responses to demonstrate charts and reports
- Chart labels show category totals and percentages; hover/tap for exact values

## Requirements

- Python 3.10 or newer
- pip

## Installation

```powershell
cd healthcare360
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Database

SQLite database location: `instance/healthcare.db`.

The database initializes automatically on first application start. It adds 36 synthetic illustrative responses so dashboard visualizations are populated for a demonstration. These rows are marked `is_demo` in SQLite and labeled throughout the app and CSV export; they are not actual survey findings. Real submissions are stored separately as survey responses. No names, phone numbers or unnecessary personal medical details are collected.

## Testing

```powershell
python -m pip install pytest
python -m pytest -q
```

## Limitations

- Password reset is an administrator-assisted demonstration interface.
- PDF output is a text-based summary; Chart.js browser charts are displayed in the web interface.
- The application should be backed up and deployed behind HTTPS before public use.
