import os, json, hashlib
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
import legacy_import

def fingerprint(c):
    rows=[tuple(r) for r in c.execute('SELECT id,kind,data FROM records ORDER BY id')]
    return hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()

def initialize(c, key, path):
    c.execute('CREATE TABLE IF NOT EXISTS seed_metadata (id INTEGER PRIMARY KEY, pristine TEXT NOT NULL)')
    if c.execute('SELECT 1 FROM seed_metadata WHERE id=1').fetchone(): return None
    if not key: raise RuntimeError('Configure CADASTROS_SEED_KEY no Render antes de iniciar a V8.1.')
    try: doc=json.loads(Fernet(key.strip().encode()).decrypt(Path(path).read_bytes()))
    except (ValueError, InvalidToken, OSError): raise RuntimeError('Chave ou arquivo de cadastros iniciais inválido.') from None
    empty=not c.execute('SELECT 1 FROM records LIMIT 1').fetchone()
    result=legacy_import.apply(c,doc)
    c.execute('INSERT INTO seed_metadata VALUES(1,?)',(fingerprint(c) if empty else '',))
    return result

def pristine(c):
    row=c.execute('SELECT pristine FROM seed_metadata WHERE id=1').fetchone()
    return bool(row and row[0] and row[0]==fingerprint(c))

def clear_pristine(c):
    c.execute('DELETE FROM records')
    c.execute('DELETE FROM legacy_imports')
    c.execute("UPDATE seed_metadata SET pristine='' WHERE id=1")
