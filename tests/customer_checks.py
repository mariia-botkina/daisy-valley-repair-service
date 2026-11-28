"""Account-based customer workflow and access checks. Use a fresh container."""
import http.cookiejar
import json
import os
import runpy
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPCookieProcessor, urlopen

ROOT = Path(__file__).resolve().parents[1]
sample = runpy.run_path(str(ROOT / 'tests/checks.py'))
BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8080')
PASSWORD = secrets.token_urlsafe(24)
LOG, RESULTS = [], []


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.jar))
        self.last_cookie = ''

    def call(self, method, path, data=None, expected=200, token='', headers=None):
        request_headers = {'Content-Type': 'application/json'}
        if token:
            request_headers['Authorization'] = 'Bearer ' + token
        request_headers.update(headers or {})
        req = Request(BASE + path, data=None if data is None else json.dumps(data).encode(), headers=request_headers, method=method)
        try:
            response = self.opener.open(req, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            status, body = response.status, json.loads(response.read())
            self.last_cookie = response.headers.get('Set-Cookie', '')
        safe_body = {k: ('[redacted]' if k in ('password', 'tracking_key') else v) for k, v in data.items()} if isinstance(data, dict) else data
        safe_response = {k: ('[redacted]' if k == 'token' else v) for k, v in body.items()}
        LOG.append({'method': method, 'path': path, 'body': safe_body, 'credential': 'staff token' if token in ('demo-token-a','demo-token-b') else 'account cookie and optional intake nonce', 'status': status, 'response': safe_response})
        assert status in (expected if isinstance(expected, tuple) else (expected,)), (method, path, expected, status, body)
        return body

    def register(self, name, email):
        return self.call('POST', '/account/register', {'name': name, 'email': email, 'password': PASSWORD}, 201)

    def start(self, workshop):
        return self.call('POST', '/customer/session', {'workshop': workshop}, 201)['token']

    def submit(self, workshop, title):
        nonce = self.start(workshop)
        ticket = self.call('POST', '/tickets', sample['payload'](title), 201, nonce)
        return ticket, nonce


def passed(name, expected, actual):
    RESULTS.append({'check': name, 'expected': expected, 'actual': actual, 'result': 'PASS'})


def run():
    anonymous, alice, bob, carol, staff = (Client() for _ in range(5))
    with urlopen(BASE, timeout=10) as response:
        page = response.read().decode()
    assert 'demo-token-a' not in page and 'demo-token-b' not in page
    assert 'trackingKey' not in page and 'receiptKey' not in page
    assert 'registerForm' in page and 'accountDashboard' in page
    anonymous.call('GET', '/workshops')
    anonymous.call('GET', '/account', expected=401)
    anonymous.call('GET', '/account/requests', expected=401)
    anonymous.call('POST', '/customer/session', {'workshop':'pin'}, 401)
    passed('Public site and signed-out access', 'Browse workshops publicly; sign in to submit or view requests; no raw tracking-key screen', 'Directory: 200; account/list/intake: 401; account UI present, old key UI absent')
    alice.call('POST', '/account/register', {'name':'Alice','email':'not-email','password':PASSWORD}, 400)
    alice.call('POST', '/account/register', {'name':'Alice','email':'alice@example.test','password':'short'}, 400)
    profile = alice.register('Alice', 'Alice@Example.test')['account']
    assert profile['email'] == 'alice@example.test' and 'password_hash' not in profile
    assert 'HttpOnly' in alice.last_cookie and 'SameSite=Strict' in alice.last_cookie
    assert 'Max-Age=604800' in alice.last_cookie
    bob.call('POST', '/account/register', {'name':'Other','email':'ALICE@example.test','password':PASSWORD}, 409)
    wrong = anonymous.call('POST', '/account/login', {'email':'alice@example.test','password':secrets.token_urlsafe(24)}, 401)
    missing = anonymous.call('POST', '/account/login', {'email':'missing@example.test','password':PASSWORD}, 401)
    assert wrong == missing == {'error':'incorrect_email_or_password'}
    bob.register('Bob','bob@example.test'); carol.register('Carol','carol@example.test')
    passed('Registration and login', 'Validate input, normalise unique email, use private cookie session, reject incorrect login', 'Invalid input: 400; duplicate: 409; incorrect/unknown login: same 401; HttpOnly/Strict/7-day cookie verified')
    alice.call('POST', '/customer/session', {'workshop':'pin','tenant_id':'B'}, 400)
    alice.call('POST', '/tickets', sample['payload'](), 409)
    a, nonce_a = alice.submit('pin','Alice scooter')
    a2, _ = alice.submit('pin','Alice torch')
    peer, _ = bob.submit('pin','Bob clock')
    b, _ = carol.submit('kopatych','Carol watering can')
    ab, _ = alice.submit('kopatych','Alice radio')
    own = alice.call('GET','/account/requests')['tickets']
    assert {t['id'] for t in own} == {a['id'],a2['id'],ab['id']}
    assert all(t['next_statuses']==[] for t in own)
    ap = alice.call('POST',f"/tickets/{a['id']}/photos",sample['PHOTO'],201)
    bp = bob.call('POST',f"/tickets/{peer['id']}/photos",sample['PHOTO'],201)
    assert alice.call('GET',f"/tickets/{a['id']}/photos/{ap['id']}")['data_base64']==sample['PNG']
    assert any(t['id']==a['id'] for t in staff.call('GET','/tickets',token='demo-token-a')['tickets'])
    passed('Account dashboard and submission', 'One account can send multiple requests to different workshops, upload pictures and see its own history', 'Alice sees exactly her 3 requests across A and B; own photo: 200; staff receives customer submission')
    before = bob.call('GET','/account/requests')
    for other in (peer,b):
        alice.call('GET','/tickets/'+other['id'],expected=404)
        alice.call('POST',f"/tickets/{other['id']}/photos",sample['PHOTO'],404)
    alice.call('GET',f"/tickets/{peer['id']}/photos/{bp['id']}",expected=404)
    alice.call('GET',f"/tickets/{a['id']}/photos/{bp['id']}",expected=404)
    assert bob.call('GET','/account/requests')==before
    anonymous.call('GET','/tickets/'+a['id'],expected=401,token=nonce_a)
    bob.call('POST','/tickets',sample['payload']('Stolen nonce'),401,nonce_a)
    passed('Customer privacy', 'Same-workshop and cross-workshop records/pictures stay private; an intake nonce alone is not login', 'Foreign reads/uploads: 404; other account unchanged; no-cookie and wrong-account nonce: 401')
    for path in ('/tickets','/me','/visits'):
        alice.call('GET',path,expected=403)
    alice.call('PATCH','/tickets/'+a['id'],{'status':'accepted'},403)
    alice.call('POST','/visits',expected=403)
    alice.call('POST','/tickets',sample['payload']('Duplicate'),409,nonce_a)
    bob.call('POST','/account/claim',{'tracking_key':nonce_a},404)
    assert alice.call('GET','/tickets/'+a['id'])['status']=='submitted'
    passed('Staff permissions and ownership', 'Customer cannot list workshop queue, inspect plans/analytics, alter status, reuse a submission nonce or claim another owner’s request', 'Staff actions: 403; reused nonce: 409; attempted ownership transfer: 404; original state kept')
    for status in ('accepted','picked_up','repairing','ready','returned'):
        staff.call('PATCH','/tickets/'+a['id'],{'status':status,'note':'Customer-visible repair update'},token='demo-token-a')
        tracked = alice.call('GET','/tickets/'+a['id'])
        assert tracked['status']==status and tracked['next_statuses']==[]
    staff.call('PATCH','/tickets/'+b['id'],{'status':'rejected','note':'No suitable spare part'},token='demo-token-b')
    assert carol.call('GET','/tickets/'+b['id'])['history'][-1]['note']=='No suitable spare part'
    passed('Staff replies in account', 'Customer sees each staff-controlled repair stage or rejection reason in the account', 'All 6 A stages and B rejection reason visible; no customer update controls')
    assert staff.call('GET','/me',token='demo-token-a')['used']==2
    assert next(w for w in anonymous.call('GET','/workshops')['workshops'] if w['slug']=='pin')['accepting_requests'] is True
    assert alice.call('GET','/tickets/'+a['id'])['status']=='returned'
    alice.submit('pin', 'Replacement request')
    alice.call('POST','/customer/session',{'workshop':'pin'},409)
    assert staff.call('GET','/me',token='demo-token-a')['used']==3
    directory = anonymous.call('GET','/workshops')['workshops']
    assert next(w for w in directory if w['slug']=='pin')['accepting_requests'] is False
    alice.call('PATCH','/plan',{'plan':'plus'},403)
    passed('Account flow respects plans', 'Account submissions cannot bypass the configured workshop allowance', 'A remains at 3; further intake: 409; public directory marks A full')
    nonce = alice.start('kopatych')
    def attempt(n):
        return alice.call('POST','/tickets',sample['payload'](f'Concurrent account request {n}'),(201,409),nonce)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(attempt,range(2)))
    assert sum('id' in r for r in responses)==1
    assert sum(r.get('error')=='intake_already_submitted' for r in responses)==1
    passed('Concurrent account submission', 'Double submission of one form cannot create duplicate requests', 'One create: 201; second: 409')
    before = alice.call('GET','/account/requests')
    raw_cookie = '; '.join(f'{c.name}={c.value}' for c in alice.jar)
    alice.call('POST','/account/logout')
    assert 'Max-Age=0' in alice.last_cookie
    alice.call('GET','/account/requests',expected=401)
    anonymous.call('GET','/account/requests',expected=401,headers={'Cookie':raw_cookie})
    alice.call('POST','/account/login',{'email':'alice@example.test','password':PASSWORD})
    assert alice.call('GET','/account/requests')==before
    passed('Sign-out and return login', 'Sign-out revokes the cookie server-side; later login restores all owned requests', 'Signed out and replayed cookie: 401; subsequent sign-in restores the same list')
    alice.call('POST','/account/logout',expected=403,headers={'Origin':'https://unrelated.example'})
    alice.call('POST','/account/logout',expected=415,headers={'Content-Type':'text/plain'})
    assert alice.call('GET','/account')['account']['email']=='alice@example.test'
    passed('Browser request protection', 'Cross-origin or non-JSON writes must not mutate an authenticated account', 'Cross-origin: 403; text/plain: 415; session remains valid')


if __name__=='__main__':
    failure = None
    try:
        run()
    except BaseException as error:
        failure = str(error)
        raise
    finally:
        (ROOT/'evidence/customer-results.json').write_text(json.dumps({'run_at':datetime.now(timezone.utc).isoformat(),'results':RESULTS,'failure':failure},indent=2)+'\n')
        (ROOT/'evidence/customer-http-transcript.json').write_text(json.dumps(LOG,indent=2)+'\n')
    print(f'PASS: {len(RESULTS)} account and customer permission checks')
