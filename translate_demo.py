"""Translate the earlier demo fixtures in place, preserving IDs and workflow state."""
import json
import re
from pathlib import Path

from app import connect, initialise

LEGACY = json.loads(Path(__file__).with_name('legacy_demo_translations.json').read_text())


def english(text):
    for old, new in sorted(LEGACY.items(), key=lambda pair: -len(pair[0])):
        text = text.replace(old, new)
    return text


def translate():
    initialise()
    changes = []
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        for table, columns in [('tickets', ('title', 'customer', 'contact', 'address', 'description')),
                               ('events', ('note',)), ('photos', ('name',))]:
            for row in db.execute(f'SELECT id,{",".join(columns)} FROM {table}').fetchall():
                for column in columns:
                    before, after = row[column], english(row[column])
                    if re.search('[\u0400-\u04ff]', after):
                        raise ValueError(f'Unknown text in {table}/{row["id"]}/{column}; no changes committed')
                    if before != after:
                        changes.append((table, row['id'], column, after))
        for table, row_id, column, after in changes:
            db.execute(f'UPDATE {table} SET {column}=? WHERE id=?', (after, row_id))
        for tenant, name, old in [('A', 'Pin’s Workshop', 'Pin Repair'), ('B', 'Kopatych’s Workshop', 'Kopatych Repair')]:
            db.execute('UPDATE tenants SET name=? WHERE id=? AND name=?', (name, tenant, old))
    return {'translated_fields': len(changes), 'message': 'English demo ready. IDs, statuses, timestamps, photos and counts kept.'}


if __name__ == '__main__':
    print(json.dumps(translate(), indent=2))
