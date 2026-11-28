"""Check demo seeding against fresh and already-used temporary databases."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
import seed_demo


def snapshot():
    with app.connect() as db:
        return {table: [tuple(r) for r in db.execute(f'SELECT * FROM {table} ORDER BY rowid')]
                for table in ('tenants', 'tickets', 'photos', 'events', 'visits', 'demo_seed_runs')}


def check(existing):
    app.initialise()
    if existing:
        with app.connect() as db:
            db.execute("INSERT INTO tickets (id,tenant_id,title,status) VALUES ('existing','A','Keep my repair','returned')")
            db.execute("UPDATE tenants SET total_visits=2 WHERE id='A'")
    first = seed_demo.seed()
    with app.connect() as db:
        counts = {r['tenant_id']: r['n'] for r in db.execute('SELECT tenant_id,COUNT(*) AS n FROM tickets GROUP BY tenant_id')}
        assert counts == {'A': 4 if existing else 3, 'B': 8}, counts
        for row in db.execute("SELECT * FROM tickets WHERE id LIKE 'demo-%'"):
            history = list(db.execute('SELECT status FROM events WHERE ticket_id=? ORDER BY id', (row['id'],)))
            assert history[0][0] == 'submitted' and history[-1][0] == row['status']
            for before, after in zip(history, history[1:]):
                assert after[0] in app.NEXT[before[0]]
            photo = db.execute('SELECT content FROM photos WHERE ticket_id=? AND tenant_id=?', (row['id'], row['tenant_id'])).fetchone()
            assert photo and photo[0].startswith(b'\x89PNG\r\n\x1a\n')
        for tenant, total, kept in [('A', 14 if existing else 12, 5), ('B', 37, 20)]:
            assert db.execute('SELECT total_visits FROM tenants WHERE id=?', (tenant,)).fetchone()[0] == total
            assert db.execute('SELECT COUNT(*) FROM visits WHERE tenant_id=?', (tenant,)).fetchone()[0] == kept
        if existing:
            assert db.execute("SELECT title,status FROM tickets WHERE id='existing'").fetchone()[:] == ('Keep my repair', 'returned')
    before = snapshot()
    second = seed_demo.seed()
    assert snapshot() == before, 'Repeated seeding changed data'
    assert second['added'] == []
    return {'existing_record': existing, 'result': 'PASS', 'counts': counts,
            'added': len(first['added']), 'skipped': first['skipped'], 'repeat_unchanged': True}


if __name__ == '__main__':
    results = []
    with tempfile.TemporaryDirectory() as folder:
        for existing in (False, True):
            app.DB = str(Path(folder) / f'case-{existing}.db')
            results.append(check(existing))
    out = Path(__file__).resolve().parents[1] / 'evidence' / 'seed-check.json'
    out.write_text(json.dumps(results, indent=2) + '\n')
    print('PASS: demo seeding preserves records, plans, history and repeated runs')
