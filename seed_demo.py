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
    ('A', 'krosh-scooter', 'Самокат Кроша: заедает тормоз', 'Крош', 'krosh@example.test',
     'Ромашковая долина, дом у морковной грядки',
     'После поездки с Ёжиком заднее колесо крутится с трудом. Самокат пока дома. Посмотрите фото — нужно ли менять тормоз?', 'scooter',
     [('submitted', 'Фото тормоза приложено. До решения мастера самокат никуда не везём.')]),
    ('A', 'hedgehog-torch', 'Фонарик Ёжика гаснет на ходу', 'Ёжик', 'hedgehog@example.test',
     'Ромашковая долина, дом рядом с кактусами',
     'Новые батарейки не помогли. Свет включается, если нажать на крышку. Забрать можно после обеда.', 'torch',
     [('submitted', 'Фонарик нужен для вечерних прогулок.'), ('accepted', 'Похоже на контакт в крышке. Возьмусь.'),
      ('picked_up', 'Забрал у калитки, батарейки оставил у Ёжика.'), ('repairing', 'Контакт окислился. Чищу и закрепляю пружину.')]),
    ('A', 'nyusha-clock', 'Будильник Нюши не звонит', 'Нюша', 'nyusha@example.test',
     'Ромашковая долина, розовый дом', 'Стрелки идут, но звонка нет. Нюша уже дважды проспала зарядку.', 'clock',
     [('submitted', 'Часы не падали.'), ('accepted', 'Проверю механизм звонка.'), ('picked_up', 'Часы у мастера.'),
      ('repairing', 'Поставил пружину на место.'), ('ready', 'Звонок проверен. Можно возвращать вечером.')]),
    ('B', 'kopatych-can', 'Лейка Копатыча протекает по шву', 'Копатыч', 'kopatych@example.test',
     'Огород у большого подсолнуха', 'На дне трещина, вода уходит по дороге к грядкам. Ручка и носик целые.', 'watering_can',
     [('submitted', 'Течь видна на учебной иллюстрации.'), ('accepted', 'Запаяю шов, новую лейку покупать рано.'),
      ('picked_up', 'Забрал с огорода.'), ('repairing', 'Зачистил место пайки, проверяю герметичность.')]),
    ('B', 'sovunya-clock', 'Кухонный таймер Совуньи застревает', 'Совунья', 'sovunya@example.test',
     'Дом на холме, нижняя полка у двери', 'Таймер останавливается на пяти минутах. Нужен для упражнений и приготовления отвара.', 'clock',
     [('submitted', 'Без таймера трудно следить за временем.'), ('accepted', 'Разберу и почищу механизм.'),
      ('picked_up', 'Таймер в мастерской.'), ('repairing', 'Убрал засохший сироп из механизма.'),
      ('ready', 'Проверил три цикла, всё работает.')]),
    ('B', 'barash-radio', 'Радио Бараша шипит вместо музыки', 'Бараш', 'barash@example.test',
     'Дом у сиреневого куста', 'На всех станциях слышно шипение. Антенна немного погнулась после переезда стола.', 'radio',
     [('submitted', 'Без музыки стихи не складываются.')]),
    ('B', 'losyash-radio', 'Приёмник Лосяша: не работает ручка громкости', 'Лосяш', 'losyash@example.test',
     'Лаборатория, стол у окна', 'Ручка свободно вращается. Питание включается, звук остаётся очень тихим.', 'radio',
     [('submitted', 'Просьба сохранить настройки станций.'), ('accepted', 'Есть подходящая ручка, настройки не трогаю.')]),
    ('B', 'kar-karych-torch', 'Старинный фонарь Кар-Карыча', 'Кар-Карыч', 'kar-karych@example.test',
     'Дом со сценой, вещь остаётся у владельца', 'Коллекционный фонарь с необычным креплением. На фото заметна трещина в стекле.', 'torch',
     [('submitted', 'Просьба оценить ремонт по изображению.'), ('rejected', 'Нет подходящего стекла и крепления. Не забираем: посоветовал реставратора.')]),
    ('B', 'bibi-scooter', 'Самокат Биби: ослаб руль', 'Биби', 'bibi@example.test',
     'Площадка рядом с ангаром', 'Руль поворачивается отдельно от колеса. После осмотра можно забрать с площадки.', 'scooter',
     [('submitted', 'Самокат пока не используем.'), ('accepted', 'Подтяну крепление и проверю люфт.'),
      ('picked_up', 'Самокат привезён в мастерскую.')]),
    ('B', 'nyusha-can', 'Маленькая лейка Нюши', 'Нюша', 'nyusha@example.test',
     'Клумба перед розовым домом', 'Капает из соединения носика, хотя сама ёмкость целая.', 'watering_can',
     [('submitted', 'Нужна для полива клумбы.'), ('accepted', 'Заменю уплотнение.'), ('picked_up', 'Лейка у мастера.'),
      ('repairing', 'Новое уплотнение установлено.'), ('ready', 'Проверка водой — без протечек.'), ('returned', 'Вернул Нюше, вместе полили клумбу.')]),
    ('B', 'krosh-clock', 'Секундомер Кроша сбрасывает результат', 'Крош', 'krosh@example.test',
     'Спортивная площадка', 'Результат пропадает при лёгком ударе по корпусу. Батарейка новая.', 'clock',
     [('submitted', 'Хотим замерять забеги с Ёжиком.'), ('accepted', 'Проверю крепление батарейки.'),
      ('picked_up', 'Секундомер забран с площадки.'), ('repairing', 'Заменил фиксатор батарейки.')]),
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
                        description + '\nУчебная заявка. Изображение — условная иллюстрация предмета.', created.isoformat()))
            for n, (status, note) in enumerate(stages):
                db.execute('INSERT INTO events (tenant_id,ticket_id,status,note,created_at) VALUES (?,?,?,?,?)',
                           (tenant, ticket_id, status, note, (created+timedelta(hours=3*n)).isoformat()))
            db.execute('INSERT INTO photos VALUES (?,?,?,?,?,?)',
                       ('photo-'+slug, tenant, ticket_id, item+'-учебная-иллюстрация.png', 'image/png', illustration(item)))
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
