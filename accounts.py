"""Customer accounts and cookie sessions for the local coursework service."""
import hashlib
import hmac
import re
import secrets
import time
from http.cookies import SimpleCookie, CookieError

ITERATIONS = 600_000
SESSION_DAYS = 7


def initialise_accounts(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS customer_accounts (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
        password_salt TEXT NOT NULL, password_hash TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS account_sessions (
        token_hash TEXT PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES customer_accounts(id),
        expires_at INTEGER NOT NULL);
    ''')
    for table in ('tickets', 'customer_sessions'):
        columns = {r['name'] for r in db.execute(f'PRAGMA table_info({table})')}
        if 'account_id' not in columns:
            db.execute(f'ALTER TABLE {table} ADD COLUMN account_id INTEGER REFERENCES customer_accounts(id)')
    db.execute('CREATE INDEX IF NOT EXISTS tickets_account ON tickets(account_id)')


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def account_from_cookie(db, raw_cookie):
    cookie = SimpleCookie()
    try:
        cookie.load(raw_cookie or '')
    except CookieError:
        return None
    value = cookie.get('daisy_session')
    if not value:
        return None
    row = db.execute('''SELECT a.id,a.name,a.email FROM account_sessions s
        JOIN customer_accounts a ON a.id=s.account_id WHERE s.token_hash=? AND s.expires_at>?''',
        (hashlib.sha256(value.value.encode()).hexdigest(), int(time.time()))).fetchone()
    return dict(row) if row else None


def create_session(db, account_id):
    value = secrets.token_urlsafe(32)
    db.execute('DELETE FROM account_sessions WHERE expires_at<=?', (int(time.time()),))
    db.execute('INSERT INTO account_sessions VALUES (?,?,?)',
               (hashlib.sha256(value.encode()).hexdigest(), account_id, int(time.time()) + SESSION_DAYS*86400))
    return f'daisy_session={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_DAYS*86400}'


def logout(db, raw_cookie):
    cookie = SimpleCookie()
    try:
        cookie.load(raw_cookie or '')
        if cookie.get('daisy_session'):
            db.execute('DELETE FROM account_sessions WHERE token_hash=?',
                       (hashlib.sha256(cookie['daisy_session'].value.encode()).hexdigest(),))
    except CookieError:
        pass
    return 'daisy_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'


def credentials(data, registering=False):
    fields = {'name', 'email', 'password'} if registering else {'email', 'password'}
    if set(data) != fields or not all(isinstance(data[k], str) for k in fields):
        return None
    email = data['email'].strip().lower()
    if len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        return None
    if not 10 <= len(data['password']) <= 128:
        return None
    if registering and not 1 <= len(data['name'].strip()) <= 100:
        return None
    return {**data, 'email': email}


def verify_password(row, password):
    # Do the same KDF work even when no account was found.
    salt = row['password_salt'] if row else '00'*16
    expected = row['password_hash'] if row else '00'*32
    actual = password_hash(password, salt)
    return row is not None and hmac.compare_digest(actual, expected)
