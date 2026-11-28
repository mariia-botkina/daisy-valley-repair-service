"""Customer intake and role boundaries. Run against a fresh container."""
import json
import os
import runpy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sample = runpy.run_path(str(ROOT / 'tests/checks.py'))
call, payload, photo = sample['call'], sample['payload'], sample['PHOTO']
results = []


def session(slug):
    return call('A', 'POST', '/customer/session', {'workshop': slug}, 201, token='not-a-staff-token')['token']


def customer(key, method, path, data=None, expected=200):
    return call('A', method, path, data, expected, token=key)


def passed(name, expected, actual):
    results.append({'check': name, 'expected': expected, 'actual': actual, 'result': 'PASS'})


def run():
    base = os.environ.get('BASE_URL', 'http://127.0.0.1:8080')
    with urlopen(base, timeout=10) as response:
        page = response.read().decode()
    assert 'demo-token-a' not in page and 'demo-token-b' not in page
    assert 'Staff token' not in page and 'id="trackingForm"' in page and 'id="tickets"' not in page
    directory = call('A', 'GET', '/workshops', token='invalid')['workshops']
    assert {w['slug'] for w in directory} == {'pin', 'kopatych'}
    assert all('token' not in w and 'tenant_id' not in w for w in directory)
    call('A', 'POST', '/customer/session', {'workshop': 'pin', 'tenant_id': 'B'}, 400)
    call('A', 'POST', '/customer/session', {'workshop': 'unknown'}, 400)
    passed('Public customer site', 'Public directory and intake need no staff token; forged tenant routing rejected', 'Customer page and directory available, no staff credential in page; bad session inputs: 400')
    key_a, peer_key, key_b = session('pin'), session('pin'), session('kopatych')
    customer(key_a, 'GET', '/customer/request', expected=404)
    a = customer(key_a, 'POST', '/tickets', payload('Customer scooter'), 201)
    peer = customer(peer_key, 'POST', '/tickets', payload('Another customer torch'), 201)
    b = customer(key_b, 'POST', '/tickets', payload('Customer watering can'), 201)
    assert a['next_statuses'] == [] and a['workshop'] == 'Pin’s Workshop'
    assert b['workshop'] == 'Kopatych’s Workshop'
    a_photo = customer(key_a, 'POST', '/tickets/' + a['id'] + '/photos', photo, 201)
    peer_photo = customer(peer_key, 'POST', '/tickets/' + peer['id'] + '/photos', photo, 201)
    assert customer(key_a, 'GET', f"/tickets/{a['id']}/photos/{a_photo['id']}")['data_base64'] == sample['PNG']
    assert customer(key_a, 'GET', '/customer/request')['id'] == a['id']
    assert any(t['id'] == a['id'] for t in call('A', 'GET', '/tickets')['tickets'])
    passed('Customer submission', 'Customer selects a workshop, submits details and pictures, then tracks own request; staff receives it', 'A and B submissions: 201; own picture and tracking: 200; request present in staff queue')
    before_peer = customer(peer_key, 'GET', '/customer/request')
    for other in (peer, b):
        customer(key_a, 'GET', '/tickets/' + other['id'], expected=404)
        customer(key_a, 'POST', '/tickets/' + other['id'] + '/photos', photo, 404)
    customer(key_a, 'GET', f"/tickets/{peer['id']}/photos/{peer_photo['id']}", expected=404)
    customer(key_a, 'GET', f"/tickets/{a['id']}/photos/{peer_photo['id']}", expected=404)
    assert customer(peer_key, 'GET', '/customer/request') == before_peer
    customer('unknown-tracking-key', 'GET', '/customer/request', expected=401)
    call('A', 'GET', '/customer/request', expected=403)
    passed('Customer privacy', 'Tracking key grants only one request, including within the same workshop; foreign photos hidden', 'Same-tenant and cross-tenant reads/uploads: 404; other customer intact; unknown key: 401; staff token is not a tracking key: 403')
    for path in ('/tickets', '/me', '/visits'):
        customer(key_a, 'GET', path, expected=403)
    customer(key_a, 'POST', '/visits', expected=403)
    customer(key_a, 'PATCH', '/tickets/' + a['id'], {'status': 'accepted'}, 403)
    customer(key_a, 'POST', '/tickets', payload('Second request with same key'), 409)
    assert customer(key_a, 'GET', '/customer/request')['status'] == 'submitted'
    passed('Customer/staff permissions', 'Customer cannot list queue, inspect plans/analytics, update status or reuse key for another request', 'All staff-only actions: 403; second create: 409; original status unchanged')
    for status in ('accepted', 'picked_up', 'repairing', 'ready', 'returned'):
        call('A', 'PATCH', '/tickets/' + a['id'], {'status': status, 'note': 'Customer-visible update'})
        tracked = customer(key_a, 'GET', '/customer/request')
        assert tracked['status'] == status and tracked['next_statuses'] == []
    assert len(tracked['history']) == 6
    rejected = call('B', 'PATCH', '/tickets/' + b['id'], {'status': 'rejected', 'note': 'No suitable spare part'})
    assert customer(key_b, 'GET', '/customer/request')['history'][-1]['note'] == 'No suitable spare part'
    passed('Track staff progress', 'Staff alone updates repair; customer sees all stages or an explained rejection', 'A customer sees all 6 stages; B customer sees rejection reason')
    # Third A record reaches the configured allowance; a new public intake must fail.
    third_key = session('pin')
    customer(third_key, 'POST', '/tickets', payload('Third customer request'), 201)
    call('A', 'POST', '/customer/session', {'workshop': 'pin'}, 409)
    assert call('A', 'GET', '/me')['used'] == 3
    directory = call('A', 'GET', '/workshops')['workshops']
    assert next(w for w in directory if w['slug'] == 'pin')['accepting_requests'] is False
    assert next(w for w in directory if w['slug'] == 'kopatych')['accepting_requests'] is True
    passed('Public plan limit', 'Public intake cannot bypass allowance; directory shows closed/full workshop', 'A remains at 3 records; new intake: 409; A closed, B available')
    concurrent_key = session('kopatych')
    def attempt(n):
        return customer(concurrent_key, 'POST', '/tickets', payload(f'Concurrent customer {n}'), (201, 409))
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(attempt, range(2)))
    assert sum('id' in r for r in responses) == 1
    assert sum(r.get('error') == 'one_request_per_tracking_key' for r in responses) == 1
    assert call('B', 'GET', '/me')['used'] == 2
    passed('Concurrent customer submission', 'One customer key cannot create two records under concurrent requests', 'One created, one rejected, B count=2')


if __name__ == '__main__':
    failure = None
    try:
        run()
    except BaseException as error:
        failure = str(error)
        raise
    finally:
        report = {'run_at': datetime.now(timezone.utc).isoformat(), 'results': results, 'failure': failure}
        (ROOT / 'evidence/customer-results.json').write_text(json.dumps(report, indent=2) + '\n')
        (ROOT / 'evidence/customer-http-transcript.json').write_text(json.dumps(sample['LOG'], indent=2) + '\n')
    print(f'PASS: {len(results)} customer intake and permission checks')
