"""Run against a fresh service; save real HTTP requests and responses."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8080')
OUT = Path(__file__).resolve().parents[1] / 'evidence'
LOG = []
RESULTS = []


def call(tenant, method, path, data=None, expected=200, token=None):
    auth = token if token is not None else f'demo-token-{tenant.lower()}'
    headers = {'Authorization': f'Bearer {auth}', 'Content-Type': 'application/json'}
    req = Request(BASE + path, data=None if data is None else json.dumps(data).encode(), headers=headers, method=method)
    try:
        response = urlopen(req, timeout=15)
    except HTTPError as error:
        response = error
    with response:
        status = response.status
        body = json.loads(response.read())
    LOG.append({'method': method, 'url': BASE + path, 'headers': headers, 'request_body': data, 'status': status, 'response_body': body})
    assert status == expected, (method, path, expected, status, body)
    return body


def run():
    for tenant in ('A', 'B'):
        assert call(tenant, 'GET', '/tickets')['tickets'] == [], 'Use a fresh database for these checks'
    for tenant in ('A', 'B'):
        created = call(tenant, 'POST', '/tickets', {'title': 'Krosh: broken scooter' if tenant == 'A' else 'Hedgehog: broken torch'}, 201)
        assert call(tenant, 'GET', '/tickets/' + created['id']) == created
        closed = call(tenant, 'PATCH', '/tickets/' + created['id'], {'status': 'closed'})
        assert closed['status'] == 'closed'
        assert call(tenant, 'GET', '/tickets')['tickets'] == [closed]
    RESULTS.append(('Normal use', 'A and B create, read, list and close their own ticket', 'Both workflows completed', 'PASS'))
    own_b = call('B', 'GET', '/tickets')['tickets'][0]
    for method, data in [('GET', None), ('PATCH', {'status': 'open'})]:
        result = call('A', method, '/tickets/' + own_b['id'], data, 404)
        assert result == {'error': 'ticket_not_found'}
    assert call('B', 'GET', '/tickets/' + own_b['id']) == own_b
    assert all(row['id'] != own_b['id'] for row in call('A', 'GET', '/tickets')['tickets'])
    RESULTS.append(('Tenant isolation', 'A cannot read/change B ticket; B retains the original record', 'A received 404 for GET and PATCH; B record unchanged and readable', 'PASS'))
    for tenant in ('A', 'B'):
        for n in range(2, 4):
            call(tenant, 'POST', '/tickets', {'title': f'Test request {n}'}, 201)
    before = call('A', 'GET', '/tickets')
    error = call('A', 'POST', '/tickets', {'title': 'Fourth request'}, 409)
    assert error == {'error': 'plan_limit_reached', 'limit': 3, 'used': 3}
    assert call('A', 'GET', '/tickets') == before
    call('B', 'POST', '/tickets', {'title': 'Fourth request'}, 201)
    assert call('B', 'GET', '/me')['used'] == 4
    RESULTS.append(('Plan limit', 'A fourth ticket rejected, count stays 3; B fourth ticket succeeds', 'A: 409, used=3; B: 201, used=4', 'PASS'))
    call('A', 'GET', '/tickets', expected=401, token='wrong-token')
    call('A', 'POST', '/tickets', {'title': 'Forged', 'tenant_id': 'B'}, 400)
    assert call('B', 'GET', '/me')['used'] == 4
    RESULTS.append(('Credentials / tenant spoofing', 'Unknown token rejected; client cannot set tenant_id', '401 for token, 400 for tenant_id, B count unchanged', 'PASS'))
    # Six remaining B slots; ten simultaneous requests must create exactly six.
    def attempt(n):
        req = Request(BASE + '/tickets', data=json.dumps({'title': f'Concurrent {n}'}).encode(), headers={'Authorization': 'Bearer demo-token-b', 'Content-Type': 'application/json'}, method='POST')
        try:
            response = urlopen(req, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            status, body = response.status, json.loads(response.read())
        LOG.append({'method': 'POST', 'url': BASE + '/tickets', 'headers': dict(req.header_items()), 'request_body': {'title': f'Concurrent {n}'}, 'status': status, 'response_body': body})
        return status
    with ThreadPoolExecutor(max_workers=10) as pool:
        statuses = list(pool.map(attempt, range(10)))
    assert statuses.count(201) == 6 and statuses.count(409) == 4, statuses
    assert call('B', 'GET', '/me')['used'] == 10
    RESULTS.append(('Concurrent limit', 'Concurrent requests cannot exceed B allowance of 10', '6 created, 4 rejected, final count 10', 'PASS'))


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    try:
        run()
    finally:
        (OUT / 'http-transcript.json').write_text(json.dumps(LOG, indent=2) + '\n')
        rows = ['# Container test results', '', f'Run: {datetime.now(timezone.utc).isoformat()}', f'Target: {BASE}', '', '| Check | Expected | Actual | Result |', '| --- | --- | --- | --- |']
        rows += ['| ' + ' | '.join(row) + ' |' for row in RESULTS]
        rows += ['', 'Requests and responses: [http-transcript.json](http-transcript.json).', 'The script requires a fresh database and uses synthetic data only.', '']
        (OUT / 'results.md').write_text('\n'.join(rows))
    print(f'PASS: {len(RESULTS)} checks; evidence saved in {OUT}')
