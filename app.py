"""Daycare portfolio project by Jarrell Warren; Flask + MySQL with a SQLite demo mode."""
import os
import secrets
import sqlite3
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, session
from werkzeug.security import check_password_hash

SCHEMAS = {
    'facilities': ('facility', {'name': 'text'}),
    'classrooms': ('classroom', {'name': 'text', 'facility_id': 'id'}),
    'teachers': ('teacher', {'firstname': 'text', 'lastname': 'text', 'classroom_id': 'id'}),
    'children': ('child', {'firstname': 'text', 'lastname': 'text', 'age': 'age', 'classroom_id': 'id'}),
}


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
        DATABASE_ENGINE=os.getenv('DATABASE_ENGINE', 'mysql'),
        SQLITE_PATH=os.getenv('SQLITE_PATH', 'demo.sqlite3'),
        ADMIN_USERNAME=os.getenv('ADMIN_USERNAME', 'admin'),
        ADMIN_PASSWORD_HASH=os.getenv('ADMIN_PASSWORD_HASH', ''),
    )
    if test_config:
        app.config.update(test_config)

    def connect():
        if app.config['DATABASE_ENGINE'] == 'sqlite':
            conn = sqlite3.connect(app.config['SQLITE_PATH'])
            conn.row_factory = sqlite3.Row
            conn.execute('PRAGMA foreign_keys = ON')
            return conn
        import mysql.connector
        return mysql.connector.connect(
            host=os.getenv('DB_HOST', 'localhost'), port=int(os.getenv('DB_PORT', '3306')),
            user=os.getenv('DB_USER', 'daycare_user'), password=os.environ['DB_PASSWORD'],
            database=os.getenv('DB_NAME', 'daycare_demo'), connection_timeout=5,
        )

    def query(sql, params=(), write=False):
        conn = connect()
        cursor = None
        try:
            sqlite = app.config['DATABASE_ENGINE'] == 'sqlite'
            cursor = conn.cursor() if sqlite else conn.cursor(dictionary=True)
            cursor.execute(sql.replace('%s', '?') if sqlite else sql, params)
            if write:
                result = {'id': cursor.lastrowid, 'changed': cursor.rowcount}
                conn.commit()
                return result
            return [dict(row) for row in cursor.fetchall()]
        except Exception:
            conn.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conn.close()

    def protected(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            if not session.get('authenticated'):
                return jsonify(error='Sign in required'), 401
            if request.method != 'GET' and not secrets.compare_digest(
                session.get('csrf', ''), request.headers.get('X-CSRF-Token', '')
            ):
                return jsonify(error='Invalid request token'), 403
            return func(*args, **kwargs)
        return wrapped

    @app.get('/')
    def home():
        if not session.get('authenticated'):
            return redirect('/login')
        return render_template('dashboard.html', csrf=session['csrf'], schemas=SCHEMAS)

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'GET':
            session.setdefault('login_csrf', secrets.token_hex(32))
            return render_template('login.html', csrf=session['login_csrf'])
        if not secrets.compare_digest(session.get('login_csrf', ''), request.form.get('csrf', '')) or not session.get('login_csrf'):
            return 'Invalid request token. Reload the login page.', 403
        configured_hash = app.config['ADMIN_PASSWORD_HASH']
        if not configured_hash:
            return 'Set ADMIN_PASSWORD_HASH before signing in. See README.', 503
        if request.form.get('username') != app.config['ADMIN_USERNAME'] or not check_password_hash(configured_hash, request.form.get('password', '')):
            return render_template('login.html', csrf=session['login_csrf'], error='Invalid username or password'), 401
        session.clear()
        session.update(authenticated=True, csrf=secrets.token_hex(32))
        return redirect('/')

    @app.post('/logout')
    @protected
    def logout():
        session.clear()
        return jsonify(message='Signed out')

    @app.route('/api/<resource>', methods=['GET', 'POST'])
    @app.route('/api/<resource>/<int:record_id>', methods=['PUT', 'DELETE'])
    @protected
    def records(resource, record_id=None):
        if resource not in SCHEMAS:
            return jsonify(error='Unknown record type'), 404
        table, fields = SCHEMAS[resource]  # SQL identifiers come only from this fixed allowlist.
        try:
            if request.method == 'GET':
                return jsonify(query(f'SELECT * FROM {table} ORDER BY id'))
            if record_id is not None and not query(f'SELECT id FROM {table} WHERE id = %s', (record_id,)):
                return jsonify(error='Record not found'), 404
            if request.method == 'DELETE':
                # The schema restricts deleting facilities/classrooms that still have dependents.
                query(f'DELETE FROM {table} WHERE id = %s', (record_id,), write=True)
                return jsonify(message='Record deleted')
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return jsonify(error='A JSON object is required'), 400
            values = []
            for field, kind in fields.items():
                value = data.get(field)
                if kind == 'text':
                    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
                        return jsonify(error=f'{field} must contain 1–100 characters'), 400
                    value = value.strip()
                else:
                    if isinstance(value, bool) or not isinstance(value, int) or not (0 <= value <= 18 if kind == 'age' else value > 0):
                        return jsonify(error=f'{field} must be a valid whole number'), 400
                values.append(value)
            for foreign_key, parent in [('facility_id', 'facility'), ('classroom_id', 'classroom')]:
                if foreign_key in fields and not query(f'SELECT id FROM {parent} WHERE id = %s', (data[foreign_key],)):
                    return jsonify(error=f'{foreign_key} does not exist'), 400
            if request.method == 'POST':
                result = query(f"INSERT INTO {table} ({', '.join(fields)}) VALUES ({', '.join(['%s'] * len(fields))})", tuple(values), write=True)
                return jsonify(message='Record added', id=result['id']), 201
            query(f"UPDATE {table} SET {', '.join(field + ' = %s' for field in fields)} WHERE id = %s", tuple(values) + (record_id,), write=True)
            return jsonify(message='Record updated')
        except Exception as exc:
            is_integrity = isinstance(exc, sqlite3.IntegrityError) or getattr(exc, 'errno', None) in {1451, 1452, 1062}
            if is_integrity:
                return jsonify(error='Record conflicts with existing data. Remove dependent records before deleting.'), 409
            app.logger.exception('Database operation failed')
            return jsonify(error='Database operation failed. Check local database settings.'), 503

    @app.cli.command('init-db')
    def init_db():
        """Create demo tables without dropping existing data."""
        schema = Path(__file__).with_name('schema.sql').read_text()
        if app.config['DATABASE_ENGINE'] == 'sqlite':
            schema = schema.replace('INT AUTO_INCREMENT PRIMARY KEY', 'INTEGER PRIMARY KEY AUTOINCREMENT')
        conn = connect()
        cursor = conn.cursor()
        try:
            for statement in schema.split(';'):
                if statement.strip():
                    cursor.execute(statement)
            conn.commit()
            print('Demo tables are ready.')
        finally:
            cursor.close()
            conn.close()
    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', debug=False)
