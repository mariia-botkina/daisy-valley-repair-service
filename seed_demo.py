"""Add fictional repair cases once, without resetting data or exceeding plans.

Run: docker exec cloud-work6-tickets python seed_demo.py
Illustrations are generated test fixtures, not real customer photographs.
"""
import json
import math
import struct
import zlib
from datetime import datetime, timedelta, timezone

from app import connect, initialise


class Picture:
    """Tiny dependency-free drawing helper for synthetic PNG fixtures."""
    def __init__(self):
        self.width, self.height = 256, 180
        self.pixels = [list((220, 241, 248)) for _ in range(self.width * self.height)]
        self.rect(0, 147, 256, 180, (184, 212, 178))

    def dot(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[y * self.width + x] = colour

    def rect(self, x1, y1, x2, y2, colour):
        for y in range(max(0, y1), min(self.height, y2)):
            for x in range(max(0, x1), min(self.width, x2)):
                self.dot(x, y, colour)

    def circle(self, cx, cy, radius, colour):
        for y in range(cy-radius, cy+radius+1):
            for x in range(cx-radius, cx+radius+1):
                if (x-cx)**2 + (y-cy)**2 <= radius**2:
                    self.dot(x, y, colour)

    def line(self, x1, y1, x2, y2, colour, width=5):
        steps = max(abs(x2-x1), abs(y2-y1), 1)
        for n in range(steps+1):
            self.circle(round(x1+(x2-x1)*n/steps), round(y1+(y2-y1)*n/steps), width//2, colour)

    def png(self):
        raw = b''.join(b'\x00' + bytes(v for p in self.pixels[y*self.width:(y+1)*self.width] for v in p) for y in range(self.height))
        def chunk(kind, data):
            return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind+data))
        return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', self.width, self.height, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def illustration(item):
    p = Picture()
    ink, orange, blue, red = (34, 62, 77), (245, 165, 48), (58, 139, 176), (194, 72, 57)
    if item == 'scooter':
        for x in (67, 187):
            p.circle(x, 137, 18, ink); p.circle(x, 137, 10, (235, 240, 240))
        p.line(65, 123, 177, 123, orange, 10)
        p.line(179, 123, 166, 49, blue, 9); p.line(150, 48, 187, 48, ink, 7)
        p.line(187, 125, 179, 134, red, 4); p.line(179, 134, 193, 139, red, 4)
    elif item == 'torch':
        p.rect(54, 86, 168, 125, blue); p.rect(162, 78, 185, 133, ink)
        p.circle(183, 105, 27, ink); p.circle(183, 105, 20, (255, 220, 102))
        p.line(181, 86, 176, 102, red, 3); p.line(176, 102, 191, 114, red, 3)
        p.rect(93, 80, 119, 87, orange)
    elif item == 'watering_can':
        p.circle(166, 97, 35, blue); p.circle(166, 97, 24, (220, 241, 248))
        p.rect(76, 69, 156, 135, blue); p.rect(73, 65, 160, 74, ink)
        p.line(80, 105, 49, 72, blue, 17); p.line(40, 63, 57, 77, ink, 9)
        p.line(102, 117, 110, 124, red, 3); p.line(110, 124, 100, 131, red, 3)
        p.circle(106, 145, 4, blue); p.circle(110, 160, 5, blue)
    elif item == 'clock':
        p.circle(128, 100, 48, orange); p.circle(128, 100, 39, (255, 253, 242))
        p.line(128, 100, 128, 74, ink, 5); p.line(128, 100, 149, 110, ink, 5)
        p.circle(128, 100, 5, ink)
        for angle in range(0, 360, 30):
            a = math.radians(angle)
            p.circle(round(128+32*math.sin(a)), round(100+32*math.cos(a)), 2, ink)
        p.circle(92, 56, 15, blue); p.circle(164, 56, 15, blue)
        p.line(99, 141, 92, 153, ink, 6); p.line(155, 141, 162, 153, ink, 6)
    else:
        p.rect(55, 62, 202, 141, blue); p.rect(64, 71, 194, 132, orange)
        p.circle(101, 101, 24, ink); p.circle(101, 101, 14, blue)
        p.rect(141, 79, 183, 94, (232, 245, 231))
        p.circle(151, 114, 7, ink); p.circle(177, 114, 7, ink)
        p.line(182, 63, 193, 31, ink, 4)
    return p.png()


# Each tuple gives the stage and a note made by the fictional workshop.
CASES = [
    ('A', 'krosh-scooter', 'Krosh’s scooter: the brake is sticking', 'Krosh', 'krosh@example.test',
     'Daisy Valley, the house by the carrot patch',
     'The rear wheel barely turns after a ride with Hedgehog. The scooter is still at home. Can you check the picture and see if the brake needs replacing?', 'scooter',
     [('submitted', 'Brake picture attached. We will keep the scooter at home until the workshop replies.')]),
    ('A', 'hedgehog-torch', 'Hedgehog’s torch keeps going out', 'Hedgehog', 'hedgehog@example.test',
     'Daisy Valley, the house next to the cacti',
     'New batteries did not help. The light comes on when I press the cap. You can collect it after lunch.', 'torch',
     [('submitted', 'I need the torch for evening walks.'), ('accepted', 'Looks like a loose contact in the cap. I can fix it.'),
      ('picked_up', 'Collected at the gate. Hedgehog kept the batteries.'), ('repairing', 'The contact is corroded. Cleaning it and securing the spring.')]),
    ('A', 'nyusha-clock', 'Nyusha’s alarm clock does not ring', 'Nyusha', 'nyusha@example.test',
     'Daisy Valley, the pink house', 'The hands move, but the alarm is silent. Nyusha has missed morning exercise twice already.', 'clock',
     [('submitted', 'The clock has not been dropped.'), ('accepted', 'I will check the alarm mechanism.'), ('picked_up', 'The clock is at the workshop.'),
      ('repairing', 'Put the spring back in place.'), ('ready', 'Alarm tested. Ready to return this evening.')]),
    ('B', 'kopatych-can', 'Kopatych’s watering can has a leaking seam', 'Kopatych', 'kopatych@example.test',
     'Vegetable garden by the big sunflower', 'There is a crack in the bottom. Water leaks out before I reach the beds. The handle and spout are fine.', 'watering_can',
     [('submitted', 'The leak is marked in the sample illustration.'), ('accepted', 'I can solder the seam. No need for a new can yet.'),
      ('picked_up', 'Collected from the garden.'), ('repairing', 'Cleaned the seam. Checking for leaks after soldering.')]),
    ('B', 'sovunya-clock', 'Sovunya’s kitchen timer gets stuck', 'Sovunya', 'sovunya@example.test',
     'House on the hill, bottom shelf by the door', 'The timer stops at five minutes. I use it for exercise and brewing herbal tea.', 'clock',
     [('submitted', 'It is hard to keep track of time without it.'), ('accepted', 'I will take it apart and clean the mechanism.'),
      ('picked_up', 'The timer is at the workshop.'), ('repairing', 'Removed dried syrup from the mechanism.'),
      ('ready', 'Tested three cycles. Everything works.')]),
    ('B', 'barash-radio', 'Barash’s radio plays static instead of music', 'Barash', 'barash@example.test',
     'House by the lilac bush', 'All stations play static. The aerial got slightly bent when I moved the desk.', 'radio',
     [('submitted', 'I cannot write poetry without music.')]),
    ('B', 'losyash-radio', 'Losyash’s receiver: the volume knob is loose', 'Losyash', 'losyash@example.test',
     'Laboratory, desk by the window', 'The knob spins freely. Power works, but the sound stays very quiet.', 'radio',
     [('submitted', 'Please keep the saved stations.'), ('accepted', 'I have a suitable replacement knob. The settings will stay as they are.')]),
    ('B', 'kar-karych-torch', 'Kar-Karych’s antique lantern', 'Kar-Karych', 'kar-karych@example.test',
     'House with the stage; the owner is keeping the lantern', 'A collectible lantern with an unusual fitting. The picture shows a crack in the glass.', 'torch',
     [('submitted', 'Please assess the repair from the picture.'), ('rejected', 'No matching glass or fitting available. No pickup needed. Recommended a restoration specialist.')]),
    ('B', 'bibi-scooter', 'Bibi’s scooter: loose handlebars', 'Bibi', 'bibi@example.test',
     'Play area next to the hangar', 'The handlebars turn without moving the wheel. You can collect it from the play area after reviewing the request.', 'scooter',
     [('submitted', 'We are not using the scooter for now.'), ('accepted', 'I will tighten the fitting and check for play.'),
      ('picked_up', 'The scooter has arrived at the workshop.')]),
    ('B', 'nyusha-can', 'Nyusha’s small watering can', 'Nyusha', 'nyusha@example.test',
     'Flower bed in front of the pink house', 'Water drips from the spout joint, but the can itself is intact.', 'watering_can',
     [('submitted', 'I need it for the flower bed.'), ('accepted', 'I will replace the seal.'), ('picked_up', 'The watering can is at the workshop.'),
      ('repairing', 'New seal fitted.'), ('ready', 'Water test passed. No leaks.'), ('returned', 'Returned to Nyusha. We watered the flower bed together.')]),
    ('B', 'krosh-clock', 'Krosh’s stopwatch loses the result', 'Krosh', 'krosh@example.test',
     'Sports ground', 'A light tap on the case clears the result. The battery is new.', 'clock',
     [('submitted', 'Hedgehog and I want to time our races.'), ('accepted', 'I will check the battery holder.'),
      ('picked_up', 'Collected the stopwatch from the sports ground.'), ('repairing', 'Replaced the battery clip.')]),
]


def seed():
    initialise()
    stamp = datetime.now(timezone.utc)
    added, skipped = [], []
    with connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS demo_seed_runs (name TEXT PRIMARY KEY, created_at TEXT NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM demo_seed_runs WHERE name='repair-cases-v1'").fetchone():
            return {'message': 'Demo data was already added. Existing edits kept.', 'added': []}
        for index, case in enumerate(CASES):
            tenant, slug, title, customer, contact, address, description, item, stages = case
            ticket_id = 'demo-' + slug
            plan = db.execute('SELECT * FROM tenants WHERE id=?', (tenant,)).fetchone()
            if db.execute('SELECT 1 FROM tickets WHERE id=?', (ticket_id,)).fetchone():
                continue
            used = db.execute('SELECT COUNT(*) FROM tickets WHERE tenant_id=?', (tenant,)).fetchone()[0]
            if used >= plan['allowance']:
                skipped.append({'id': ticket_id, 'reason': 'plan allowance already used'})
                continue
            created = stamp - timedelta(days=4, hours=index)
            db.execute('INSERT INTO tickets (id,tenant_id,title,status,customer,contact,address,description,created_at) VALUES (?,?,?,?,?,?,?,?,?)',
                       (ticket_id, tenant, title, stages[-1][0], customer, contact, address,
                        description + '\nSample request. The image is a simple illustration of the item.', created.isoformat()))
            for n, (status, note) in enumerate(stages):
                db.execute('INSERT INTO events (tenant_id,ticket_id,status,note,created_at) VALUES (?,?,?,?,?)',
                           (tenant, ticket_id, status, note, (created+timedelta(hours=3*n)).isoformat()))
            db.execute('INSERT INTO photos VALUES (?,?,?,?,?,?)',
                       ('photo-'+slug, tenant, ticket_id, item+'-sample-illustration.png', 'image/png', illustration(item)))
            added.append(ticket_id)
        # Fictional visits demonstrate the retention difference while keeping real counts.
        for tenant, count in [('A', 12), ('B', 37)]:
            limit = db.execute('SELECT visit_history_limit FROM tenants WHERE id=?', (tenant,)).fetchone()[0]
            for n in range(count):
                visit_time = stamp - timedelta(minutes=17*(count-n)+3)
                db.execute('INSERT INTO visits (tenant_id,created_at) VALUES (?,?)', (tenant, visit_time.isoformat()))
            db.execute('UPDATE tenants SET total_visits=total_visits+? WHERE id=?', (count, tenant))
            db.execute('DELETE FROM visits WHERE tenant_id=? AND id NOT IN (SELECT id FROM visits WHERE tenant_id=? ORDER BY created_at DESC, id DESC LIMIT ?)', (tenant, tenant, limit))
        db.execute('INSERT INTO demo_seed_runs VALUES (?,?)', ('repair-cases-v1', stamp.isoformat()))
    return {'message': 'Fictional demo data added; existing records kept.', 'added': added, 'skipped': skipped}


if __name__ == '__main__':
    print(json.dumps(seed(), ensure_ascii=False, indent=2))
