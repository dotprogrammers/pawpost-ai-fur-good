"""Generate a report only after every synthetic check passes."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json, secrets
from sandbox import Sandbox, FUNDS, mock_event

def run():
    checks=[]
    def check(label, condition):
        if not condition:
            raise AssertionError(label)
        checks.append(label)
    def refuses(session, fund, amount, reason):
        try:
            db.checkout(session,fund,amount)
        except ValueError as exc:
            return str(exc)==reason
        return False
    key=secrets.token_bytes(32)
    now=[1800000000]
    with TemporaryDirectory() as directory:
        filename=Path(directory)/'sandbox.sqlite'
        db=Sandbox(key,filename,lambda:now[0])
        order=db.checkout('a','haven',500)
        base=dict(order_id=order,event_id='p1',currency='USD',cents=500,fund='haven',type='payment',issued=now[0])
        def send(**changes):
            return db.receive(*mock_event(key,dict(base,**changes)))
        raw,sig=mock_event(key,base)
        def rejected(label,result,reason):
            check(label,result==reason and db.totals()=={})
        check('Opening an order credits nothing',not db.totals())
        check('Unknown beneficiary blocked at checkout',refuses('b','other',500,'unsupported order'))
        check('Unsupported gift blocked at checkout',refuses('b','haven',1,'unsupported order'))
        rejected('Unsigned event',db.receive(raw,b''),'bad signature')
        rejected('Altered amount',db.receive(raw.replace(b'500',b'300'),sig),'bad signature')
        rejected('Altered beneficiary',db.receive(raw.replace(b'haven',b'oaks'),sig),'bad signature')
        rejected('Expired event',send(issued=now[0]-301),'stale')
        rejected('Future event',send(issued=now[0]+301),'stale')
        rejected('Unknown beneficiary in signed event',send(fund='other'),'unsupported')
        rejected('Wrong currency',send(currency='EUR'),'unsupported')
        rejected('Signed amount differs from order',send(cents=1000),'order mismatch')
        rejected('Signed beneficiary differs from order',send(fund='oaks'),'order mismatch')
        rejected('Unknown order',send(order_id='nonexistent'),'order mismatch')
        rejected('Unexpected extra field',send(extra='ignored'),'malformed')
        rejected('Non-integer cents',send(cents=500.0),'malformed')
        rejected('Refund before payment',send(type='refund'),'invalid transition')
        with ThreadPoolExecutor(8) as pool:
            responses=list(pool.map(lambda i:db.receive(raw,sig),range(20)))
        check('20 simultaneous deliveries produce one credit',responses.count('paid')==1 and responses.count('duplicate')==19 and db.totals()=={'haven':500})
        check('Same payment with new event ID blocked',send(event_id='p2')=='invalid transition' and db.totals()=={'haven':500})
        db.close()
        db=Sandbox(key,filename,lambda:now[0])
        check('Replay after reopening the ledger blocked',send()=='duplicate' and db.totals()=={'haven':500})
        check('Full refund reverses the credit',send(type='refund',event_id='r1')=='refunded' and not db.totals())
        check('Duplicate refund rejected',send(type='refund',event_id='r1')=='duplicate' and not db.totals())
        check('Second refund with different ID rejected',send(type='refund',event_id='r2')=='invalid transition' and not db.totals())
        check('Refunded order cannot be credited again',send(event_id='p3')=='invalid transition' and not db.totals())
        for _ in range(5):db.checkout('burst','kindred',1000)
        check('Sixth order in a minute blocked',refuses('burst','kindred',1000,'rate limited'))
        check('Separate session still works',bool(db.checkout('new','oaks',300)))
        now[0]+=60
        check('Session can resume after window',bool(db.checkout('burst','kindred',1000)) and not db.totals())
        db.close()
    html=Path('index.html').read_text(encoding='utf8')
    check('Demo and sandbox use the same three fund labels',all(f in html for f in FUNDS.values()))
    check('No test signing key or mock provider embedded in demo',key.hex() not in html and 'mock_event' not in html)
    return dict(mode='Synthetic local test only',passed=len(checks),checks=checks)

if __name__=='__main__':
    results=run()
    Path('sandbox-results.json').write_text(json.dumps(results,indent=2))
    print(results['passed'],'sandbox checks passed')
