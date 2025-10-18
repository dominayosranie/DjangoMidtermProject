## Django Facebook Login (django-allauth)

### 1) Setup

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt  # optional if you export
```

Or install directly (already done here): `django`, `django-allauth`, `python-dotenv`.

### 2) Environment

Copy `.env.example` to `.env` and set:

- `SITE_ID=1`
- `FACEBOOK_APP_ID=<your_app_id>`
- `FACEBOOK_APP_SECRET=<your_app_secret>`

In Facebook Developer settings, add an OAuth Redirect URL:

- `http://localhost:8000/accounts/facebook/login/callback/`

### 3) Run

```bash
python manage.py migrate
python manage.py runserver
```

Visit `http://localhost:8000/` and click "Continue with Facebook".

Admin and allauth:
- Allauth URLs under `/accounts/`
- Admin at `/admin/`

### Notes
- `core.apps.CoreConfig` auto-creates/updates the `Facebook` SocialApp upon migrations if `FACEBOOK_APP_ID` and `FACEBOOK_APP_SECRET` are present. It also links it to `SITE_ID`.

