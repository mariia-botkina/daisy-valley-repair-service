"""Exercise a fresh Docker service and save real HTTP evidence."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8080')
OUT = Path(__file__).resolve().parents[1] / 'evidence'
LOG, RESULTS = [], []
# Synthetic 1x1 PNG; no personal photos.
PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aN1cAAAAASUVORK5CYII='
PHOTO = {'name': 'test.png', 'mime_type': 'image/png', 'data_base64': PNG}


def call(tenant, method, path, data=None, expected=200, token=None):
    auth = token if token is not None else f'demo-token-{tenant.lower()}'
    headers = {'Authorization': f'Bearer {auth}', 'Content-Type': 'application/json'}
    req = Request(BASE + path, data=None if data is None else json.dumps(data).encode(), headers=headers, method=method)
    try:
        response = urlopen(req, timeout=15)
    except HTTPError as error:
        response = error
    with response:
        status, body = response.status, json.loads(response.read())
    LOG.append({'method': method, 'url': BASE + path, 'headers': headers, 'request_body': data, 'status': status, 'response_body': body})
    assert status in (expected if isinstance(expected, tuple) else (expected,)), (method, path, expected, status, body)
    return body


def payload(title='Broken scooter'):
    return {'title': title, 'customer': 'Krosh', 'contact': 'krosh@example.test',
            'address': 'Synthetic address: Daisy Valley 1', 'description': 'The wheel is stuck. Please review before pickup.'}


def passed(name, expected, actual):
    RESULTS.append((name, expected, actual, 'PASS'))


def run():
    tickets = {}
    for tenant in ('A', 'B'):
        assert call(tenant, 'GET', '/tickets')['tickets'] == [], 'Use a fresh database'
        ticket = call(tenant, 'POST', '/tickets', payload('Krosh scooter' if tenant == 'A' else 'Hedgehog torch'), 201)
        assert ticket['status'] == 'submitted'
        assert ticket['customer'] == 'Krosh'
        photo = call(tenant, 'POST', f"/tickets/{ticket['id']}/photos", PHOTO, 201)
        assert call(tenant, 'GET', f"/tickets/{ticket['id']}/photos/{photo['id']}")['data_base64'] == PNG
        tickets[tenant] = call(tenant, 'GET', '/tickets/' + ticket['id'])
    b = tickets['B']
    # Check every implemented operation on ticket/photo data with the other token.
    path = '/tickets/' + b['id']
    for method, suffix, data in [('GET', '', None), ('PATCH', '', {'status': 'accepted'}),
                                 ('GET', '/photos/' + b['photos'][0]['id'], None),
                                 ('POST', '/photos', PHOTO)]:
        assert call('A', method, path + suffix, data, 404) == {'error': 'ticket_not_found'}
    assert call('B', 'GET', path) == b
    assert all(row['id'] != b['id'] for row in call('A', 'GET', '/tickets')['tickets'])
    passed('Tenant isolation', 'A cannot list/read/change B tickets or read/add photos; B stays intact', 'All 4 direct attempts: 404; B ticket, photo metadata and history unchanged')
    # Plans differ in stored photos as well as tickets and analytics history.
    a_path = '/tickets/' + tickets['A']['id']
    assert call('A', 'POST', a_path + '/photos', PHOTO, 409)['error'] == 'photo_limit_reached'
    for _ in range(2):
        call('B', 'POST', path + '/photos', PHOTO, 201)
    assert call('B', 'POST', path + '/photos', PHOTO, 409)['error'] == 'photo_limit_reached'
    assert len(call('A', 'GET', a_path)['photos']) == 1
    assert len(call('B', 'GET', path)['photos']) == 3
    passed('Photo allowance', 'Basic keeps 1 photo per ticket, Plus keeps 3; next upload rejected', '1 and 3 photos stored; extra uploads: 409')
    for tenant in ('A', 'B'):
        path = '/tickets/' + tickets[tenant]['id']
        assert call(tenant, 'PATCH', path, {'status': 'returned'}, 409)['error'] == 'invalid_status_transition'
        for status in ('accepted', 'picked_up', 'repairing', 'ready', 'returned'):
            ticket = call(tenant, 'PATCH', path, {'status': status, 'note': 'Synthetic repair update'})
            assert ticket['status'] == status
        assert [h['status'] for h in ticket['history']] == ['submitted', 'accepted', 'picked_up', 'repairing', 'ready', 'returned']
        assert call(tenant, 'GET', path) == ticket
        assert any(t == ticket for t in call(tenant, 'GET', '/tickets')['tickets'])
    passed('Normal use', 'A and B submit remotely, attach photo, review, pick up, repair and return; history preserved', 'Both workflows completed with 6 history entries each')
    reject = call('A', 'POST', '/tickets', payload('Unsupported repair'), 201)
    path = '/tickets/' + reject['id']
    call('A', 'PATCH', path, {'status': 'rejected'}, 400)
    rejected = call('A', 'PATCH', path, {'status': 'rejected', 'note': 'No suitable tools; no pickup needed'})
    assert rejected['history'][-1]['note'] == 'No suitable tools; no pickup needed'
    assert rejected['status'] == 'rejected'
    call('A', 'PATCH', path, {'status': 'picked_up'}, 409)
    passed('Reject before pickup', 'Workshop can decline with a reason, without pickup; reason required', 'Empty reason: 400; explained rejection saved; pickup after rejection: 409')
    assert call('A', 'GET', '/me')['used'] == 0
    assert len(call('A', 'GET', '/tickets')['tickets']) == 2
    assert call('B', 'GET', '/me')['used'] == 0
    for n in range(3):
        call('A', 'POST', '/tickets', payload(f'Active request {n}'), 201)
    call('B', 'POST', '/tickets', payload('First active request'), 201)
    for n in (2, 3):
        call('B', 'POST', '/tickets', payload(f'Request {n}'), 201)
    before = call('A', 'GET', '/tickets')
    assert call('A', 'POST', '/tickets', payload('Fourth request'), 409) == {'error': 'plan_limit_reached', 'limit': 3, 'used': 3}
    assert call('A', 'GET', '/tickets') == before
    call('B', 'POST', '/tickets', payload('Fourth request'), 201)
    assert call('B', 'GET', '/me')['used'] == 4
    passed('Ticket allowance', 'A fourth ticket fails without changing count=3; B fourth succeeds', 'A: 409 and unchanged list; B: 201, used=4')
    for tenant, count, keep in [('A', 7, 5), ('B', 22, 20)]:
        assert call(tenant, 'GET', '/visits')['total'] == 0
        for _ in range(count):
            stats = call(tenant, 'POST', '/visits', expected=201)
        assert stats['total'] == count and len(stats['visits']) == keep
        assert stats == call(tenant, 'GET', '/visits')
    assert call('A', 'GET', '/visits')['total'] == 7
    assert call('B', 'GET', '/visits')['total'] == 22
    passed('Visit history', 'A retains last 5 of 7 visits; B last 20 of 22; totals preserved and isolated', 'A: total 7 / saved 5; B: total 22 / saved 20')
    call('A', 'GET', '/tickets', expected=401, token='wrong-token')
    call('A', 'GET', '/visits', expected=401, token='')
    call('A', 'POST', '/tickets', {**payload(), 'tenant_id': 'B'}, 400)
    call('B', 'POST', '/tickets/' + tickets['B']['id'] + '/photos', {**PHOTO, 'data_base64': 'not-base64'}, 400)
    assert call('B', 'GET', '/me')['used'] == 4
    passed('Validation', 'Unknown/missing tokens, forged tenant and malformed image rejected', '401 / 401 / 400 / 400; B count unchanged')
    def attempt(n):
        return call('B', 'POST', '/tickets', payload(f'Concurrent {n}'), (201, 409))
    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(attempt, range(10)))
    assert sum('id' in r for r in responses) == 6
    assert sum(r.get('error') == 'plan_limit_reached' for r in responses) == 4
    assert call('B', 'GET', '/me')['used'] == 10
    passed('Concurrent allowance', '6 remaining B slots cannot admit more than 6 of 10 simultaneous requests', '6 created, 4 rejected; final count 10')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    failure = None
    try:
        run()
    except BaseException as error:
        failure = str(error)
        raise
    finally:
        (OUT / 'http-transcript.json').write_text(json.dumps(LOG, indent=2) + '\n')
        rows = ['# Container test results', '', f'Run: {datetime.now(timezone.utc).isoformat()}', f'Target: {BASE}', '', '| Check | Expected | Actual | Result |', '| --- | --- | --- | --- |']
        rows += ['| ' + ' | '.join(row) + ' |' for row in RESULTS]
        if failure is not None:
            rows += ['', 'RUN FAILED: ' + failure]
        rows += ['', 'Requests and responses: [http-transcript.json](http-transcript.json).', 'Only synthetic records, demo tokens and a 1x1 test PNG were used. A fresh database is required.', '']
        (OUT / 'results.md').write_text('\n'.join(rows))
    print(f'PASS: {len(RESULTS)} checks; evidence saved in {OUT}')
