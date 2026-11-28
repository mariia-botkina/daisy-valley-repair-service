"""Run after checks.py on the same test service."""
import json
from pathlib import Path
from checks import call, payload, PHOTO

before_b = call('B', 'GET', '/me')
before = call('A', 'GET', '/tickets')
assert call('A', 'PATCH', '/plan', {'plan':'plus'})['allowance'] == 10
extra = call('A', 'POST', '/tickets', payload('Upgrade slot'), 201)
for _ in range(3):
    call('A','POST',f"/tickets/{extra['id']}/photos",PHOTO,201)
for _ in range(8):
    call('A','POST','/visits',expected=201)
blocked = call('A','PATCH','/plan',{'plan':'basic'},409)
assert blocked == {'error':'plan_downgrade_blocked','used':4,'limit':3}
assert call('A','GET','/me')['plan']=='plus'
call('A','PATCH','/plan',{'plan':'basic','tenant_id':'B'},400)
call('A','PATCH','/plan',{'plan':'unknown'},400)
call('A','PATCH',f"/tickets/{extra['id']}",{'status':'rejected','note':'Not repairable'})
assert call('A','GET','/me')['used']==3
call('A','PATCH','/plan',{'plan':'basic'})
assert call('A','GET','/visits')['total']==15
assert len(call('A','GET','/visits')['visits'])==5
saved = call('A','GET',f"/tickets/{extra['id']}")
assert len(saved['photos'])==3 and saved['history'][-1]['status']=='rejected'
assert all(ticket in call('A','GET','/tickets')['tickets'] for ticket in before['tickets'])
assert call('B','GET','/me')==before_b
call('A','PATCH','/plan',{'plan':'plus'})  # retained across restart by the persistence check
Path('evidence/plan-results.json').write_text(json.dumps({'result':'PASS','checks':['upgrade adds capacity','downgrade blocked above active limit','rejection frees slot','downgrade at limit succeeds','photos and request history preserved','visit retention trimmed and total preserved','invalid plan and forged tenant refused','other workshop unchanged'],'after_restart_expected_plan':'plus'},indent=2)+'\n')
print('PASS: plan changes, active capacity, retained data and tenant isolation')
