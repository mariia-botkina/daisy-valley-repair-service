"""Verify English fixtures and non-destructive migration of the old demo."""
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
import seed_demo
import translate_demo

with tempfile.TemporaryDirectory() as folder:
    app.DB = str(Path(folder) / 'legacy.db')
    app.initialise()
    legacy_title = next(iter(translate_demo.LEGACY))
    expected_title = translate_demo.LEGACY[legacy_title]
    with app.connect() as db:
        db.execute('INSERT INTO tickets (id,tenant_id,title,status,created_at) VALUES (?,?,?,?,?)', ('legacy', 'A', legacy_title, 'repairing', '2026-11-25T12:00:00+00:00'))
        db.execute('INSERT INTO events (tenant_id,ticket_id,status,note,created_at) VALUES (?,?,?,?,?)', ('A', 'legacy', 'repairing', legacy_title, '2026-11-26T12:00:00+00:00'))
        db.execute("UPDATE tenants SET name='Pin Repair' WHERE id='A'")
    result = translate_demo.translate()
    assert result['translated_fields'] == 2
    with app.connect() as db:
        row = db.execute("SELECT * FROM tickets WHERE id='legacy'").fetchone()
        assert row['title'] == expected_title
        assert row['status'] == 'repairing' and row['created_at'] == '2026-11-25T12:00:00+00:00'
        assert db.execute("SELECT name FROM tenants WHERE id='A'").fetchone()[0] == 'Pin’s Workshop'
        assert db.execute('SELECT COUNT(*) FROM tickets').fetchone()[0] == 1
        assert db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 1
    assert translate_demo.translate()['translated_fields'] == 0
    seed_demo.seed()
    with app.connect() as db:
        for table, columns in [('tickets','title,customer,address,description'),('events','note'),('photos','name')]:
            for row in db.execute(f'SELECT {columns} FROM {table}'):
                assert not re.search('[\u0400-\u04ff]', ' '.join(row))
    assert not re.search('[\u0400-\u04ff]', Path('index.html').read_text())
    assert '<html lang="en">' in Path('index.html').read_text()
Path('evidence/translation-check.json').write_text(json.dumps({'result':'PASS','legacy_fields_translated':2,'repeat_changed_fields':0,'ids_statuses_dates_counts_preserved':True,'seeded_content_and_ui_english':True},indent=2)+'\n')
print('PASS: English UI and seed content; translation preserves state and is idempotent')
