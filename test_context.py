"""Shared disposable home for API tests, including uploaded job revisions."""
import atexit
import os
import tempfile
import sys
if "api" in sys.modules or "updates" in sys.modules or "business" in sys.modules:
    raise RuntimeError("Run tests in a fresh Python process")

folder=tempfile.TemporaryDirectory()
previous=os.environ.get('CAREERLENS_HOME')
os.environ['CAREERLENS_HOME']=folder.name
import api
if previous is None:
    del os.environ['CAREERLENS_HOME']
else:
    os.environ['CAREERLENS_HOME']=previous


@atexit.register
def cleanup():
    api.DB.close()
    folder.cleanup()

