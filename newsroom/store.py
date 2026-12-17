"""The document database: one SQLite file, so a backup is one copy."""
import datetime, os, sqlite3
def _env():
    """Settings live in a .env file beside this folder. It is never committed."""
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    if os.path.exists(p):
        with open(p, encoding='utf-8-sig') as f:
            for l in f:
                k, eq, v = l.strip().partition('=')
                if eq and not k.startswith('#') and v.strip(): os.environ.setdefault(k.strip(), v.strip().strip('"'))
_env()
HOME = os.environ.get('REDACTED_HOME', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'newsroom_data'))
SCHEMA = """
CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, collection TEXT NOT NULL, title TEXT, type TEXT, doc_date TEXT, source_name TEXT, source_url TEXT, filename TEXT, sha256 TEXT NOT NULL, text_sha TEXT, family TEXT, pages INT DEFAULT 0, bytes INT,
  status TEXT NOT NULL DEFAULT 'queued', version INT DEFAULT 1, replaces TEXT, duplicate_of TEXT, attempts INT DEFAULT 0, error TEXT, added TEXT, reviewed_by TEXT, reviewed_at TEXT);
CREATE INDEX IF NOT EXISTS docs_sha ON docs(sha256); CREATE INDEX IF NOT EXISTS docs_status ON docs(status);
CREATE TABLE IF NOT EXISTS pages(doc TEXT NOT NULL REFERENCES docs(id), n INT NOT NULL, text TEXT, method TEXT, bars INT DEFAULT 0, hidden INT DEFAULT 0, codes TEXT, bates TEXT, photo INT DEFAULT 0, withheld INT DEFAULT 0, PRIMARY KEY(doc, n));
CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(text, content='pages', content_rowid='rowid', tokenize='porter unicode61');
CREATE TRIGGER IF NOT EXISTS p_ai AFTER INSERT ON pages BEGIN INSERT INTO pages_fts(rowid, text) VALUES (new.rowid, new.text); END;
CREATE TRIGGER IF NOT EXISTS p_ad AFTER DELETE ON pages BEGIN INSERT INTO pages_fts(pages_fts, rowid, text) VALUES ('delete', old.rowid, old.text); END;
CREATE TABLE IF NOT EXISTS findings(doc TEXT, page INT, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS flags(doc TEXT, page INT, kind TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS claims(id INTEGER PRIMARY KEY, collection TEXT, text TEXT NOT NULL, class TEXT NOT NULL, sensitive INT DEFAULT 0, response TEXT, status TEXT DEFAULT 'draft', problems TEXT, reviewed_by TEXT, reviewed_at TEXT, added TEXT);
CREATE TABLE IF NOT EXISTS claim_sources(claim INT REFERENCES claims(id), doc TEXT, page INT, passage TEXT);
CREATE TABLE IF NOT EXISTS log(at TEXT, who TEXT, what TEXT, item TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS words(doc TEXT NOT NULL, word TEXT NOT NULL, n INT NOT NULL, PRIMARY KEY(doc, word)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS bands(band INT NOT NULL, key INT NOT NULL, doc TEXT NOT NULL, PRIMARY KEY(band, key, doc)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, doc TEXT, page INT, passage TEXT, why TEXT, kind TEXT, weight INT, used TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS spend(at TEXT, model TEXT, job TEXT, tokens_in INT, tokens_out INT, usd REAL);
CREATE TABLE IF NOT EXISTS stories(id TEXT PRIMARY KEY, title TEXT, status TEXT, segment TEXT, problems TEXT, at TEXT, reviewed_by TEXT);
CREATE TABLE IF NOT EXISTS found(url TEXT PRIMARY KEY, title TEXT, type TEXT, date TEXT, source TEXT, status TEXT, doc TEXT, note TEXT, tries INT DEFAULT 0, again TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS tips(doc TEXT PRIMARY KEY, topic TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS sources(url TEXT PRIMARY KEY, name TEXT, fingerprint TEXT, checked TEXT, changed TEXT, note TEXT);
"""
now = lambda: datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def connect(home=None):
    home = home or HOME; os.makedirs(os.path.join(home, 'files'), exist_ok=True)
    db = sqlite3.connect(os.path.join(home, 'newsroom.db'), timeout=30, check_same_thread=False); db.row_factory = sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL'); db.execute('PRAGMA foreign_keys=ON'); db.executescript(SCHEMA)
    if 'ai_read' not in {r[1] for r in db.execute('PRAGMA table_info(docs)')}: db.execute('ALTER TABLE docs ADD COLUMN ai_read TEXT')
    db.commit(); return db
def get(db, k, d=''): r = db.execute('SELECT v FROM settings WHERE k=?', (k,)).fetchone(); return r[0] if r else d
def put(db, k, v):
    with db: db.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v', (k, str(v)))
def log(db, who, what, item='', note=''): db.execute('INSERT INTO log VALUES(?,?,?,?,?)', (now(), who, what, str(item), note))
def backup(db, path):
    with sqlite3.connect(path) as out: db.backup(out)
