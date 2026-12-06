# Daycare Management System

A Flask and MySQL portfolio application by Jarrell Warren, adapted from a university final project. Manage facilities, classrooms, teachers, and fictional child records through a responsive browser interface.

## Features

- Server-side administrator login with a hashed password
- Add, list, edit, and delete all four record types
- Classroom assignments for teachers and children
- Foreign-key restrictions prevent deleting occupied classrooms or facilities
- Parameterized queries, input validation, and CSRF tokens
- MySQL storage with an optional SQLite mode for a quick local demo

## Quick start (SQLite demo)

Requires Python 3.10 or newer. From the project folder:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_ENGINE=sqlite
export ADMIN_USERNAME=admin
export ADMIN_PASSWORD_HASH="$(python3 -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass("Choose a demo password: ")))')"
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
flask --app app:create_app init-db
flask --app app:create_app run --host 127.0.0.1
```

Visit http://127.0.0.1:5000 and sign in with `admin` and your chosen password. These shell commands target macOS/Linux. Settings are read from the process environment; `.env` files are not loaded automatically. Keep secrets out of Git.

Add a facility first, then a classroom using the facility ID shown in the table. Add teachers and children using the classroom ID. Children’s ages must be whole numbers from 0 to 18. Remove dependent records before deleting their classroom or facility.

## MySQL setup

Use a new database; this schema does not migrate the original assignment database. Create `daycare_demo` and a dedicated database user with CREATE, SELECT, INSERT, UPDATE, and DELETE permissions on it. Set:

```sh
export DATABASE_ENGINE=mysql
export DB_HOST=localhost
export DB_PORT=3306
export DB_NAME=daycare_demo
export DB_USER=daycare_user
read -s -p 'MySQL password: ' DB_PASSWORD; echo
export DB_PASSWORD
flask --app app:create_app init-db
flask --app app:create_app run --host 127.0.0.1
```

Set the administrator hash and secret key as in the quick start. No previous database address, password, or student ID is included.

## API

All API requests require a signed-in session. POST, PUT, DELETE, and logout also require the session’s `X-CSRF-Token` header.

| Resource | Fields |
| --- | --- |
| `/api/facilities` | name |
| `/api/classrooms` | name, facility_id |
| `/api/teachers` | firstname, lastname, classroom_id |
| `/api/children` | firstname, lastname, age, classroom_id |

GET lists records; POST creates one. PUT and DELETE use `/api/<resource>/<id>`. PUT expects all fields for that record type.

## Project structure

- `app.py`: application factory, authentication, validation, and database access
- `schema.sql`: relational database schema
- `templates/`: login and dashboard pages
- `static/`: JavaScript and responsive CSS
- `tests/test_app.py`: local integration checks using SQLite

## Validation

Run `python3 -m unittest discover -s tests -v`. Tests use temporary SQLite databases. MySQL integration and visual browser testing have not been run in the preparation environment.

## Project background and limits

This portfolio edition rebuilds the original assignment’s separate HTML pages and Flask handlers into one connected app. It replaces browser-only authentication, removes embedded credentials and duplicate older backend files, and standardizes classroom references. The original ZIP is not published because it contains credentials.

This is a local educational demo for fictional data, not a production childcare system. It has a single administrator and no login rate limiting, audit trail, or account management. Use a production server, HTTPS/secure cookies, and a security review before any deployment. The development server binds to loopback by default. If SECRET_KEY is omitted, a fresh key is generated on startup and existing sessions expire.
