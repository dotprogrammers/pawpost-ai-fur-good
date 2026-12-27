"""Local rehearsal only. No HTTP endpoint, payment credentials, or real receipts."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from threading import Lock

FUNDS = {
    'haven': 'Haven House · Food fund',
    'oaks': 'Little Oaks · Rescue fund',
    'kindred': 'Kindred Cats · Care fund',
}
AMOUNTS = (300, 500, 1000, 2000)
FIELDS = {'event_id', 'order_id', 'type', 'issued', 'cents', 'currency', 'fund'}

def encode(event):
    return json.dumps(event, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

class Sandbox:
    """One local verifier, simulated order IDs and an SQLite transaction per transition."""
    def __init__(self, key, database=':memory:', clock=time.time):
        self._key = key
        self.clock = clock
        self.lock = Lock()
        self.db = sqlite3.connect(database, check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS orders(
                id TEXT PRIMARY KEY, fund TEXT NOT NULL, cents INTEGER NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('open','paid','refunded')));
            CREATE TABLE IF NOT EXISTS events(
                id TEXT PRIMARY KEY, order_id TEXT NOT NULL, kind TEXT NOT NULL,
                UNIQUE(order_id, kind));
            CREATE TABLE IF NOT EXISTS attempts(session TEXT, ts INTEGER);
        """)

    def checkout(self, session, fund, cents):
        # In this test harness the caller represents a server-owned session.
        if type(session) is not str or not 1 <= len(session) <= 64:
            raise ValueError('session')
        now = int(self.clock())
        with self.lock, self.db:
            self.db.execute('DELETE FROM attempts WHERE ts <= ?', (now-60,))
            count = self.db.execute('SELECT count(*) FROM attempts WHERE session=?',(session,)).fetchone()[0]
            if count >= 5:
                raise ValueError('rate limited')
            self.db.execute('INSERT INTO attempts VALUES(?,?)',(session,now))
        if type(fund) is not str or fund not in FUNDS or type(cents) is not int or cents not in AMOUNTS:
            raise ValueError('unsupported order')
        order = secrets.token_hex(16)
        with self.lock, self.db:
            self.db.execute("INSERT INTO orders VALUES(?,?,?,'open')",(order,fund,cents))
        return order

    def receive(self, raw, signature):
        if type(raw) is not bytes or not 0 < len(raw) <= 2048 or type(signature) is not bytes:
            return 'malformed'
        if not hmac.compare_digest(hmac.digest(self._key, raw, hashlib.sha256), signature):
            return 'bad signature'
        try:
            e = json.loads(raw)
            if type(e) is not dict or set(e) != FIELDS or encode(e) != raw:
                return 'malformed'
        except (ValueError, RecursionError):
            return 'malformed'
        if any(type(e[k]) is not str or not 1 <= len(e[k]) <= 64 for k in FIELDS-{'issued','cents'}):
            return 'malformed'
        if type(e['issued']) is not int or type(e['cents']) is not int:
            return 'malformed'
        if abs(int(self.clock())-e['issued']) > 300:
            return 'stale'
        if e['currency'] != 'USD' or e['fund'] not in FUNDS or e['cents'] not in AMOUNTS:
            return 'unsupported'
        states = {'payment': ('open','paid'), 'refund': ('paid','refunded')}
        if e['type'] not in states:
            return 'unsupported'
        before, after = states[e['type']]
        with self.lock, self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.db.execute('SELECT 1 FROM events WHERE id=?',(e['event_id'],)).fetchone():
                return 'duplicate'
            row = self.db.execute('SELECT fund,cents,state FROM orders WHERE id=?',(e['order_id'],)).fetchone()
            if not row or row[:2] != (e['fund'],e['cents']):
                return 'order mismatch'
            if row[2] != before:
                return 'invalid transition'
            self.db.execute('INSERT INTO events VALUES(?,?,?)',(e['event_id'],e['order_id'],e['type']))
            self.db.execute('UPDATE orders SET state=? WHERE id=?',(after,e['order_id']))
            return after

    def totals(self):
        with self.lock:
            return dict(self.db.execute("SELECT fund,sum(cents) FROM orders WHERE state='paid' GROUP BY fund"))

    def close(self):
        self.db.close()

def mock_event(key, event):
    """Only for the synthetic provider side of local tests."""
    raw = encode(event)
    return raw, hmac.digest(key, raw, hashlib.sha256)

