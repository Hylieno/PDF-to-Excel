"""Stockage local : save/get/delete/purge. Aucun PDF stocké ici."""
import json
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path


class StoreFull(Exception):
    pass


class LocalStore:
    def __init__(self, folder, ttl=3600, quota=128 * 1024 * 1024):
        path = Path(folder)
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.db = path / 'results.sqlite3'
        self.ttl, self.quota = ttl, quota
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, expires INTEGER NOT NULL, body BLOB NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS expires_idx ON results(expires)')

    def connect(self):
        db = sqlite3.connect(self.db, timeout=5)
        db.execute('PRAGMA secure_delete=ON')
        return db

    def save(self, report):
        key = secrets.token_hex(24)
        now = int(time.time())
        expires = now + self.ttl
        data = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM results WHERE expires<=?', (now,))
            size = db.execute('SELECT coalesce(sum(length(body)),0) FROM results').fetchone()[0]
            if size + len(data) > self.quota:
                raise StoreFull()
            db.execute('INSERT INTO results VALUES (?,?,?)', (key, expires, data))
        return key, expires

    def get(self, key):
        with closing(self.connect()) as db:
            item = db.execute('SELECT body FROM results WHERE id=? AND expires>?', (key, int(time.time()))).fetchone()
        return json.loads(item[0]) if item else None

    def delete(self, key):
        with closing(self.connect()) as db, db:
            db.execute('DELETE FROM results WHERE id=?', (key,))

    def purge(self):
        with closing(self.connect()) as db, db:
            return db.execute('DELETE FROM results WHERE expires<=?', (int(time.time()),)).rowcount


if __name__ == '__main__':
    import os
    store = LocalStore(os.environ['DATA_DIR'])
    while True:
        store.purge()
        time.sleep(300)
