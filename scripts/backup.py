"""Copy durable tables to a new local file. Session tokens are excluded."""
from datetime import datetime
import sqlite3
from pathlib import Path
import os

home=Path(os.getenv('CAREERLENS_HOME') or Path(os.getenv('LOCALAPPDATA') or Path.home()/'.local/share')/'CareerLens')
home=home.resolve()
source=home/'personal.sqlite3'
if not source.is_file():
    raise SystemExit('No local personal database')
folder=home/'backups'
folder.mkdir(mode=0o700,exist_ok=True)
dest=folder/datetime.now().strftime('personal-%Y%m%d-%H%M%S-%f.sqlite3')
dest.touch(mode=0o600,exist_ok=False)
src=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
out=sqlite3.connect(dest)
try:
    src.backup(out)
    with out:
        out.execute('DELETE FROM sessions')
    out.execute('VACUUM')
    if out.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or out.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Invalid backup')
finally:
    out.close()
    src.close()
print(dest)

