"""Fetch missing pinned inputs only. Never replace a local file of a different version."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import urllib.request
from audit_market import ROOT, checked

GITHUB='https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/data-latest/'
KAGGLE='https://www.kaggle.com/api/v1/datasets/download/jeanshendev/boss-zhipin-sample-data'
FILES={
    '3e917a77090ac484b9d0-jobs.db.gz':'3e917a77090ac484b9d070764485dd58dd5867a08b0dfb6360a43837381d0745',
    'bc590ba52a37c10ebd49-jd_text.rows.jsonl.xz':'bc590ba52a37c10ebd49527cc36c0ea7f6b5e4e03aefa84dee669513d9f6055b',
    'boss.zip':'89eef2fbd2c932465067c794604f7d6b0a3b65a33de8bf43285190cbdcff99e7',
}


def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    for name,digest in FILES.items():
        dest=ROOT/name
        if not dest.exists():
            url=KAGGLE if name=='boss.zip' else GITHUB+name
            print('Downloading',name,flush=True)
            with tempfile.TemporaryDirectory(dir=ROOT) as folder:
                tmp=Path(folder)/name
                req=urllib.request.Request(url,headers={'User-Agent':'CareerLens/1.0'})
                with urllib.request.urlopen(req,timeout=120) as response,tmp.open('wb') as out:
                    shutil.copyfileobj(response,out)
                with tmp.open('rb') as f:
                    if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                        raise ValueError('Unexpected download. See README for the original snapshot: '+name)
                tmp.rename(dest)
        checked(name,digest)
        print('Verified',name)


if __name__=='__main__':
    main()

