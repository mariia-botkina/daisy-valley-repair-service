"""Daisy Valley Repair: a local coursework demo with synthetic credentials."""
import base64
import binascii
import json
import hashlib
import secrets
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4
from accounts import initialise_accounts, account_from_cookie, create_session, logout, credentials, password_hash, verify_password

DB = os.environ.get('DB_PATH', 'data/tickets.db')
TOKENS = {'demo-token-a': 'A', 'demo-token-b': 'B'}
NEXT = {'submitted': ['accepted', 'rejected'], 'accepted': ['picked_up'],
        'picked_up': ['repairing'], 'repairing': ['ready'], 'ready': ['returned'],
        'returned': [], 'rejected': []}
PLANS = {'basic': {'allowance': 3, 'photo_limit': 1, 'visit_history_limit': 5},
         'plus': {'allowance': 10, 'photo_limit': 3, 'visit_history_limit': 20}}


def active_count(db, tenant):
    return db.execute(
        "SELECT COUNT(*) FROM tickets WHERE tenant_id=? AND status NOT IN ('returned','rejected')",
        (tenant,)).fetchone()[0]


MAX_PHOTO = 1024 * 1024
WORKSHOPS = {'pin': 'A', 'kopatych': 'B'}


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    try:
        with db:
            yield db
    finally:
        db.close()


def initialise():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS tenants (
            id TEXT PRIMARY KEY, name TEXT NOT NULL,
            plan TEXT NOT NULL, allowance INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS tickets (
            id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
            title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'submitted');
        CREATE INDEX IF NOT EXISTS tickets_tenant ON tickets(tenant_id);
        CREATE TABLE IF NOT EXISTS photos (
            id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
            ticket_id TEXT NOT NULL REFERENCES tickets(id), name TEXT NOT NULL,
            mime_type TEXT NOT NULL, content BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
            ticket_id TEXT NOT NULL REFERENCES tickets(id), status TEXT NOT NULL,
            note TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
            created_at TEXT NOT NULL);
        ''')
        db.execute('CREATE TABLE IF NOT EXISTS customer_sessions (token_hash TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id), ticket_id TEXT REFERENCES tickets(id))')
        # Keep databases from the first, simpler prototype usable.
        additions = {'tenants': {'photo_limit': 'INTEGER NOT NULL DEFAULT 1',
                                'visit_history_limit': 'INTEGER NOT NULL DEFAULT 5',
                                'total_visits': 'INTEGER NOT NULL DEFAULT 0'},
                     'tickets': {key: "TEXT NOT NULL DEFAULT ''" for key in
                                 ('customer', 'contact', 'address', 'description', 'created_at')}}
        for table, columns in additions.items():
            existing = {row['name'] for row in db.execute(f'PRAGMA table_info({table})')}
            for column, definition in columns.items():
                if column not in existing:
                    db.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
        initialise_accounts(db)
        db.executemany('INSERT OR IGNORE INTO tenants (id,name,plan,allowance) VALUES (?,?,?,?)',
                       [('A', 'Pin’s Workshop', 'basic', 3), ('B', 'Kopatych’s Workshop', 'plus', 10)])
        for name, limits in PLANS.items():
            db.execute('UPDATE tenants SET allowance=?,photo_limit=?,visit_history_limit=? WHERE plan=?',
                       (*limits.values(), name))
        db.execute("UPDATE tickets SET status='submitted' WHERE status='open'")
        db.execute("UPDATE tickets SET status='returned' WHERE status='closed'")


def ticket_view(db, row, customer=False):
    ticket = dict(row)
    ticket.pop('tenant_id')
    ticket.pop('account_id', None)
    args = (row['tenant_id'], row['id'])
    ticket['photos'] = [dict(r) for r in db.execute(
        'SELECT id,name,mime_type,length(content) AS bytes FROM photos WHERE tenant_id=? AND ticket_id=? ORDER BY rowid', args)]
    ticket['history'] = [dict(r) for r in db.execute(
        'SELECT status,note,created_at FROM events WHERE tenant_id=? AND ticket_id=? ORDER BY id', args)]
    workshop = db.execute('SELECT name,photo_limit FROM tenants WHERE id=?', (row['tenant_id'],)).fetchone()
    ticket['workshop'] = workshop['name']
    ticket['photo_limit'] = workshop['photo_limit']
    ticket['next_statuses'] = [] if customer else NEXT[row['status']]
    return ticket


def record_visit(db, tenant, limit):
    db.execute('INSERT INTO visits (tenant_id,created_at) VALUES (?,?)', (tenant, now()))
    db.execute('UPDATE tenants SET total_visits=total_visits+1 WHERE id=?', (tenant,))
    db.execute('DELETE FROM visits WHERE tenant_id=? AND id NOT IN (SELECT id FROM visits WHERE tenant_id=? ORDER BY created_at DESC,id DESC LIMIT ?)', (tenant, tenant, limit))


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload, cookie=None):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 1 <= length <= 1500000:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError()
            return data
        except (ValueError, UnicodeDecodeError):
            self.reply(400, {'error': 'invalid_json_or_body_size'})

    def handle_api(self):
        path = self.path.split('?', 1)[0].rstrip('/') or '/'
        method = self.command
        if method in ('POST', 'PATCH'):
            origin = self.headers.get('Origin')
            host = self.headers.get('Host', '')
            if origin and origin not in ('http://' + host, 'https://' + host):
                return self.reply(403, {'error': 'cross_origin_request_rejected'})
            if self.headers.get('Content-Type', '').split(';')[0].lower() != 'application/json':
                return self.reply(415, {'error': 'json_content_type_required'})
        assets = {'/': ('index.html', 'text/html; charset=utf-8'),
                  '/staff': ('staff.html', 'text/html; charset=utf-8'),
                  '/ui.css': ('ui.css', 'text/css; charset=utf-8'),
                  '/ui.js': ('ui.js', 'text/javascript; charset=utf-8'),
                  '/customer.js': ('customer.js', 'text/javascript; charset=utf-8'),
                  '/staff.js': ('staff.js', 'text/javascript; charset=utf-8')}
        if method == 'GET' and path in assets:
            filename, mime = assets[path]
            body = Path(__file__).with_name(filename).read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return
        if path == '/workshops' and method == 'GET':
            with connect() as db:
                directory = []
                for slug, tenant_id in WORKSHOPS.items():
                    plan = db.execute('SELECT * FROM tenants WHERE id=?', (tenant_id,)).fetchone()
                    used = active_count(db, tenant_id)
                    directory.append({'slug': slug, 'name': plan['name'], 'photo_limit': plan['photo_limit'],
                                      'accepting_requests': used < plan['allowance']})
            return self.reply(200, {'workshops': directory})
        if path.startswith('/account'):
            with connect() as db:
                account = account_from_cookie(db, self.headers.get('Cookie'))
                if path in ('/account/register', '/account/login') and method == 'POST':
                    data = self.body()
                    if data is None:
                        return
                    registering = path.endswith('/register')
                    data = credentials(data, registering)
                    if data is None:
                        return self.reply(400, {'error': 'valid_email_name_and_password_10_to_128_required'})
                    if registering:
                        salt = secrets.token_hex(16)
                        hashed = password_hash(data['password'], salt)
                        try:
                            cursor = db.execute('INSERT INTO customer_accounts (name,email,password_salt,password_hash) VALUES (?,?,?,?)',
                                                (data['name'].strip(), data['email'], salt, hashed))
                        except sqlite3.IntegrityError:
                            return self.reply(409, {'error': 'email_already_registered'})
                        account = {'id': cursor.lastrowid, 'name': data['name'].strip(), 'email': data['email']}
                    else:
                        row = db.execute('SELECT * FROM customer_accounts WHERE email=?', (data['email'],)).fetchone()
                        if not verify_password(row, data['password']):
                            return self.reply(401, {'error': 'incorrect_email_or_password'})
                        account = {k: row[k] for k in ('id', 'name', 'email')}
                    cookie = create_session(db, account['id'])
                    db.commit()
                    return self.reply(201 if registering else 200, {'account': account}, cookie)
                if path == '/account/logout' and method == 'POST':
                    cookie = logout(db, self.headers.get('Cookie'))
                    db.commit()
                    return self.reply(200, {'message': 'signed_out'}, cookie)
                if not account:
                    return self.reply(401, {'error': 'sign_in_required'})
                if path == '/account' and method == 'GET':
                    return self.reply(200, {'account': account})
                if path == '/account/requests' and method == 'GET':
                    rows = db.execute('SELECT * FROM tickets WHERE account_id=? ORDER BY rowid DESC', (account['id'],)).fetchall()
                    return self.reply(200, {'tickets': [ticket_view(db, r, customer=True) for r in rows]})
                if path == '/account/claim' and method == 'POST':
                    data = self.body()
                    if data is None:
                        return
                    if set(data) != {'tracking_key'} or not isinstance(data['tracking_key'], str) or len(data['tracking_key']) > 200:
                        return self.reply(400, {'error': 'invalid_legacy_key'})
                    db.execute('BEGIN IMMEDIATE')
                    legacy = db.execute('SELECT * FROM customer_sessions WHERE token_hash=?',
                                        (hashlib.sha256(data['tracking_key'].encode()).hexdigest(),)).fetchone()
                    row = db.execute('SELECT * FROM tickets WHERE id=?', (legacy['ticket_id'],)).fetchone() if legacy else None
                    if not row or row['account_id'] not in (None, account['id']):
                        return self.reply(404, {'error': 'legacy_request_not_found'})
                    db.execute('UPDATE tickets SET account_id=? WHERE id=? AND tenant_id=?', (account['id'], row['id'], row['tenant_id']))
                    db.execute('DELETE FROM customer_sessions WHERE token_hash=?', (legacy['token_hash'],))
                    db.commit()
                    return self.reply(200, {'message': 'request_linked', 'ticket_id': row['id']})
                return self.reply(404, {'error': 'route_not_found'})
        if path == '/customer/session' and method == 'POST':
            with connect() as db:
                account = account_from_cookie(db, self.headers.get('Cookie'))
            if not account:
                return self.reply(401, {'error': 'sign_in_required'})
            data = self.body()
            if data is None:
                return
            if set(data) != {'workshop'} or not isinstance(data['workshop'], str) or data['workshop'] not in WORKSHOPS:
                return self.reply(400, {'error': 'choose_a_listed_workshop'})
            tenant_id = WORKSHOPS[data['workshop']]
            secret = secrets.token_urlsafe(32)
            with connect() as db:
                db.execute('BEGIN IMMEDIATE')
                plan = db.execute('SELECT * FROM tenants WHERE id=?', (tenant_id,)).fetchone()
                used = active_count(db, tenant_id)
                if used >= plan['allowance']:
                    return self.reply(409, {'error': 'workshop_not_accepting_requests'})
                db.execute('INSERT INTO customer_sessions (token_hash,tenant_id,account_id) VALUES (?,?,?)',
                           (hashlib.sha256(secret.encode()).hexdigest(), tenant_id, account['id']))
                record_visit(db, tenant_id, plan['visit_history_limit'])
                db.commit()
            return self.reply(201, {'token': secret, 'workshop': {'name': plan['name'], 'slug': data['workshop'], 'photo_limit': plan['photo_limit']}})
        if method == 'GET' and path == '/health':
            return self.reply(200, {'status': 'ok'})
        auth = self.headers.get('Authorization', '')
        secret = auth[7:] if auth.startswith('Bearer ') else ''
        tenant = TOKENS.get(secret)
        customer_session = None
        with connect() as db:
            account = account_from_cookie(db, self.headers.get('Cookie'))
            is_customer = tenant is None and account is not None
            if tenant is None:
                if not account:
                    return self.reply(401, {'error': 'sign_in_required'})
                if path in ('/me', '/visits', '/plan') or method == 'PATCH' or (path == '/tickets' and method == 'GET'):
                    return self.reply(403, {'error': 'staff_access_required'})
                if path == '/customer/request':
                    return self.reply(410, {'error': 'use_account_dashboard'})
                if secret:
                    customer_session = db.execute('SELECT * FROM customer_sessions WHERE token_hash=? AND account_id=?',
                        (hashlib.sha256(secret.encode()).hexdigest(), account['id'])).fetchone()
                    if not customer_session:
                        return self.reply(401, {'error': 'invalid_intake_session'})
                    tenant = customer_session['tenant_id']
                elif path.startswith('/tickets/'):
                    owner_row = db.execute('SELECT tenant_id FROM tickets WHERE id=? AND account_id=?',
                                           (path.split('/')[2], account['id'])).fetchone()
                    if not owner_row:
                        return self.reply(404, {'error': 'ticket_not_found'})
                    tenant = owner_row['tenant_id']
                elif path == '/tickets' and method == 'POST':
                    return self.reply(409, {'error': 'choose_workshop_first'})
                else:
                    return self.reply(404, {'error': 'route_not_found'})
            plan = db.execute('SELECT * FROM tenants WHERE id=?', (tenant,)).fetchone()
            if path == '/me' and method == 'GET':
                count = active_count(db, tenant)
                return self.reply(200, {**dict(plan), 'used': count, 'stored': db.execute('SELECT COUNT(*) FROM tickets WHERE tenant_id=?', (tenant,)).fetchone()[0]})
            if path == '/plan' and method == 'PATCH':
                data = self.body()
                if data is None:
                    return
                if set(data) != {'plan'} or not isinstance(data['plan'], str) or data['plan'] not in PLANS:
                    return self.reply(400, {'error': 'valid_plan_required'})
                limits = PLANS[data['plan']]
                db.execute('BEGIN IMMEDIATE')
                used = active_count(db, tenant)
                if used > limits['allowance']:
                    return self.reply(409, {'error': 'plan_downgrade_blocked', 'used': used, 'limit': limits['allowance']})
                db.execute('UPDATE tenants SET plan=?,allowance=?,photo_limit=?,visit_history_limit=? WHERE id=?',
                           (data['plan'], *limits.values(), tenant))
                db.execute('DELETE FROM visits WHERE tenant_id=? AND id NOT IN (SELECT id FROM visits WHERE tenant_id=? ORDER BY created_at DESC,id DESC LIMIT ?)',
                           (tenant, tenant, limits['visit_history_limit']))
                db.commit()
                return self.reply(200, {'plan': data['plan'], **limits, 'used': used})
            if path == '/visits':
                if method == 'POST':
                    # Called once when the authenticated demo page opens.
                    db.execute('BEGIN IMMEDIATE')
                    db.execute('INSERT INTO visits (tenant_id,created_at) VALUES (?,?)', (tenant, now()))
                    db.execute('UPDATE tenants SET total_visits=total_visits+1 WHERE id=?', (tenant,))
                    db.execute('DELETE FROM visits WHERE tenant_id=? AND id NOT IN (SELECT id FROM visits WHERE tenant_id=? ORDER BY created_at DESC, id DESC LIMIT ?)',
                               (tenant, tenant, plan['visit_history_limit']))
                    db.commit()
                if method in ('GET', 'POST'):
                    total = db.execute('SELECT total_visits FROM tenants WHERE id=?', (tenant,)).fetchone()[0]
                    rows = db.execute('SELECT id,created_at FROM visits WHERE tenant_id=? ORDER BY created_at DESC, id DESC', (tenant,))
                    return self.reply(201 if method == 'POST' else 200,
                                      {'total': total, 'history_limit': plan['visit_history_limit'], 'visits': [dict(r) for r in rows]})
            if path == '/tickets':
                if method == 'GET':
                    rows = db.execute('SELECT * FROM tickets WHERE tenant_id=? ORDER BY rowid DESC', (tenant,)).fetchall()
                    return self.reply(200, {'tickets': [ticket_view(db, row) for row in rows]})
                if method == 'POST':
                    data = self.body()
                    if data is None:
                        return
                    fields = {'title': 200, 'customer': 100, 'contact': 200, 'address': 300, 'description': 2000}
                    if set(data) != set(fields) or any(not isinstance(data[k], str) or not 1 <= len(data[k].strip()) <= size for k, size in fields.items()):
                        return self.reply(400, {'error': 'required_text_fields', 'fields_and_max_lengths': fields})
                    db.execute('BEGIN IMMEDIATE')
                    plan = db.execute('SELECT * FROM tenants WHERE id=?', (tenant,)).fetchone()
                    if is_customer:
                        bound = db.execute('SELECT ticket_id FROM customer_sessions WHERE token_hash=?', (customer_session['token_hash'],)).fetchone()[0]
                        if bound is not None:
                            return self.reply(409, {'error': 'intake_already_submitted'})
                    used = active_count(db, tenant)
                    if used >= plan['allowance']:
                        return self.reply(409, {'error': 'plan_limit_reached', 'limit': plan['allowance'], 'used': used})
                    ticket_id, stamp = str(uuid4()), now()
                    db.execute('INSERT INTO tickets (id,tenant_id,title,status,customer,contact,address,description,created_at) VALUES (?,?,?,?,?,?,?,?,?)',
                               (ticket_id, tenant, data['title'].strip(), 'submitted', data['customer'].strip(), data['contact'].strip(), data['address'].strip(), data['description'].strip(), stamp))
                    db.execute('INSERT INTO events (tenant_id,ticket_id,status,note,created_at) VALUES (?,?,?,?,?)', (tenant, ticket_id, 'submitted', '', stamp))
                    if is_customer:
                        db.execute('UPDATE tickets SET account_id=? WHERE id=? AND tenant_id=?', (account['id'], ticket_id, tenant))
                        db.execute('UPDATE customer_sessions SET ticket_id=? WHERE token_hash=?', (ticket_id, customer_session['token_hash']))
                    db.commit()
                    return self.reply(201, ticket_view(db, db.execute('SELECT * FROM tickets WHERE id=? AND tenant_id=?', (ticket_id, tenant)).fetchone(), customer=is_customer))
            parts = path.strip('/').split('/')
            if len(parts) in (2, 3, 4) and parts[0] == 'tickets':
                ticket_id = parts[1]
                row = db.execute('SELECT * FROM tickets WHERE id=? AND tenant_id=?', (ticket_id, tenant)).fetchone()
                if row is None or (is_customer and row['account_id'] != account['id']):
                    return self.reply(404, {'error': 'ticket_not_found'})
                if len(parts) == 2:
                    if method == 'GET':
                        return self.reply(200, ticket_view(db, row, customer=is_customer))
                    if method == 'PATCH':
                        data = self.body()
                        if data is None:
                            return
                        if not set(data) <= {'status', 'note'} or 'status' not in data or not isinstance(data['status'], str) or not isinstance(data.get('note', ''), str) or len(data.get('note', '')) > 1000:
                            return self.reply(400, {'error': 'provide_status_and_optional_note'})
                        note = data.get('note', '').strip()
                        if data['status'] == 'rejected' and not note:
                            return self.reply(400, {'error': 'rejection_reason_required'})
                        db.execute('BEGIN IMMEDIATE')
                        # Re-read after obtaining the lock: concurrent edits must not skip stages.
                        current = db.execute('SELECT status FROM tickets WHERE id=? AND tenant_id=?', (ticket_id, tenant)).fetchone()[0]
                        if data['status'] not in NEXT[current]:
                            return self.reply(409, {'error': 'invalid_status_transition', 'allowed': NEXT[current]})
                        db.execute('UPDATE tickets SET status=? WHERE id=? AND tenant_id=?', (data['status'], ticket_id, tenant))
                        db.execute('INSERT INTO events (tenant_id,ticket_id,status,note,created_at) VALUES (?,?,?,?,?)', (tenant, ticket_id, data['status'], note, now()))
                        db.commit()
                        return self.reply(200, ticket_view(db, db.execute('SELECT * FROM tickets WHERE id=? AND tenant_id=?', (ticket_id, tenant)).fetchone(), customer=is_customer))
                if len(parts) >= 3 and parts[2] == 'photos':
                    if len(parts) == 3 and method == 'POST':
                        data = self.body()
                        if data is None:
                            return
                        if set(data) != {'name', 'mime_type', 'data_base64'} or not isinstance(data['name'], str) or not 1 <= len(data['name']) <= 120 or not isinstance(data['data_base64'], str) or data['mime_type'] not in ('image/png', 'image/jpeg', 'image/webp'):
                            return self.reply(400, {'error': 'invalid_photo_fields'})
                        try:
                            raw = base64.b64decode(data['data_base64'], validate=True)
                        except (ValueError, binascii.Error):
                            return self.reply(400, {'error': 'invalid_base64'})
                        signature_ok = (data['mime_type'] == 'image/png' and raw.startswith(b'\x89PNG\r\n\x1a\n') or
                                        data['mime_type'] == 'image/jpeg' and raw.startswith(b'\xff\xd8\xff') or
                                        data['mime_type'] == 'image/webp' and raw.startswith(b'RIFF') and raw[8:12] == b'WEBP')
                        if not signature_ok or not 1 <= len(raw) <= MAX_PHOTO:
                            return self.reply(400, {'error': 'photo_must_be_png_jpeg_webp_up_to_1mb'})
                        db.execute('BEGIN IMMEDIATE')
                        current = db.execute('SELECT status FROM tickets WHERE id=? AND tenant_id=?', (ticket_id, tenant)).fetchone()[0]
                        if current != 'submitted':
                            return self.reply(409, {'error': 'photos_only_before_review'})
                        plan = db.execute('SELECT * FROM tenants WHERE id=?', (tenant,)).fetchone()
                        used = db.execute('SELECT COUNT(*) FROM photos WHERE ticket_id=? AND tenant_id=?', (ticket_id, tenant)).fetchone()[0]
                        if used >= plan['photo_limit']:
                            return self.reply(409, {'error': 'photo_limit_reached', 'limit': plan['photo_limit']})
                        photo_id = str(uuid4())
                        db.execute('INSERT INTO photos VALUES (?,?,?,?,?,?)', (photo_id, tenant, ticket_id, data['name'], data['mime_type'], raw))
                        db.commit()
                        return self.reply(201, {'id': photo_id, 'name': data['name'], 'mime_type': data['mime_type'], 'bytes': len(raw)})
                    if len(parts) == 4 and method == 'GET':
                        photo = db.execute('SELECT * FROM photos WHERE id=? AND ticket_id=? AND tenant_id=?', (parts[3], ticket_id, tenant)).fetchone()
                        if photo is None:
                            return self.reply(404, {'error': 'photo_not_found'})
                        return self.reply(200, {'id': photo['id'], 'name': photo['name'], 'mime_type': photo['mime_type'], 'data_base64': base64.b64encode(photo['content']).decode()})
            return self.reply(404, {'error': 'route_not_found'})

    do_GET = handle_api
    do_POST = handle_api
    do_PATCH = handle_api


if __name__ == '__main__':
    initialise()
    ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', '8080'))), Handler).serve_forever()
