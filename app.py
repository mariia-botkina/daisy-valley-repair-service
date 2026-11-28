"""Small multi-tenant ticket API. All credentials and records are demo data."""
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

DB = os.environ.get('DB_PATH', 'data/tickets.db')
TOKENS = {'demo-token-a': 'A', 'demo-token-b': 'B'}


def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def initialise():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS tenants (
            id TEXT PRIMARY KEY, name TEXT NOT NULL,
            plan TEXT NOT NULL, allowance INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS tickets (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open');
        CREATE INDEX IF NOT EXISTS tickets_tenant ON tickets(tenant_id);
        ''')
        db.executemany('INSERT OR IGNORE INTO tenants VALUES (?, ?, ?, ?)', [
            ('A', "Pin Repair", 'basic', 3),
            ('B', "Kopatych Repair", 'plus', 10),
        ])


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length < 1 or length > 16384:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError()
            return data
        except (ValueError, UnicodeDecodeError):
            self.reply(400, {'error': 'invalid_json'})
            return None

    def handle_api(self):
        path = self.path.split('?', 1)[0].rstrip('/')
        if self.command == 'GET' and path == '/health':
            return self.reply(200, {'status': 'ok'})
        tenant = TOKENS.get(self.headers.get('Authorization', '').removeprefix('Bearer ')) if self.headers.get('Authorization', '').startswith('Bearer ') else None
        if tenant is None:
            return self.reply(401, {'error': 'invalid_token'})
        with connect() as db:
            plan = db.execute('SELECT * FROM tenants WHERE id = ?', (tenant,)).fetchone()
            if path == '/me' and self.command == 'GET':
                count = db.execute('SELECT COUNT(*) FROM tickets WHERE tenant_id = ?', (tenant,)).fetchone()[0]
                return self.reply(200, {**dict(plan), 'used': count})
            if path == '/tickets':
                if self.command == 'GET':
                    rows = db.execute('SELECT id, title, status FROM tickets WHERE tenant_id = ? ORDER BY rowid', (tenant,)).fetchall()
                    return self.reply(200, {'tickets': [dict(row) for row in rows]})
                if self.command == 'POST':
                    data = self.body()
                    if data is None:
                        return
                    title = data.get('title')
                    if set(data) != {'title'} or not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
                        return self.reply(400, {'error': 'provide_title_only', 'max_length': 200})
                    # Serialise the count and insert, including concurrent requests.
                    db.execute('BEGIN IMMEDIATE')
                    used = db.execute('SELECT COUNT(*) FROM tickets WHERE tenant_id = ?', (tenant,)).fetchone()[0]
                    if used >= plan['allowance']:
                        return self.reply(409, {'error': 'plan_limit_reached', 'limit': plan['allowance'], 'used': used})
                    ticket = {'id': str(uuid4()), 'title': title.strip(), 'status': 'open'}
                    db.execute('INSERT INTO tickets VALUES (?, ?, ?, ?)', (ticket['id'], tenant, ticket['title'], ticket['status']))
                    db.commit()
                    return self.reply(201, ticket)
            if path.startswith('/tickets/') and path.count('/') == 2:
                ticket_id = path.rsplit('/', 1)[1]
                row = db.execute('SELECT id, title, status FROM tickets WHERE id = ? AND tenant_id = ?', (ticket_id, tenant)).fetchone()
                if row is None:
                    return self.reply(404, {'error': 'ticket_not_found'})
                if self.command == 'GET':
                    return self.reply(200, dict(row))
                if self.command == 'PATCH':
                    data = self.body()
                    if data is None:
                        return
                    if set(data) != {'status'} or data['status'] not in ('open', 'closed'):
                        return self.reply(400, {'error': 'status_must_be_open_or_closed'})
                    db.execute('UPDATE tickets SET status = ? WHERE id = ? AND tenant_id = ?', (data['status'], ticket_id, tenant))
                    db.commit()
                    return self.reply(200, {**dict(row), 'status': data['status']})
            self.reply(404, {'error': 'route_not_found'})

    do_GET = handle_api
    do_POST = handle_api
    do_PATCH = handle_api


if __name__ == '__main__':
    initialise()
    ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', '8080'))), Handler).serve_forever()
