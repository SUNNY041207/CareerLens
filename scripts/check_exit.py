"""Check desktop auto-stop with real Edge tabs and an isolated home and port."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

# Use the actual launcher event loop. Suppress only its visible UI and default
# browser call, so the test can drive the launched service from isolated Edge.
CHILD = """
import sys, os, tkinter, tkinter.messagebox
import launcher
from pathlib import Path
import traceback
log = Path(os.environ['CAREERLENS_HOME']) / 'events.txt'
def record(text):
    with log.open('a',encoding='utf8') as f:
        print(text,file=f)
sys.stderr = sys.stdout = open(os.devnull, 'w')
original=tkinter.Tk
def hidden():
    window=original()
    window.withdraw()
    window.after(125000, lambda: window.tk.call(window.protocol('WM_DELETE_WINDOW')))
    return window
tkinter.Tk=hidden
tkinter.messagebox.showerror=lambda title,detail,**kw:record(detail)
launcher.PORT=int(sys.argv[1])
launcher.URL=f'http://127.0.0.1:{launcher.PORT}/'
launcher.webbrowser.open=lambda url: record('opened') or True
try:
    launcher.main()
except BaseException:
    record(traceback.format_exc())
    raise
"""


def run():
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        events=Path(home)/'events.txt'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
        url=f'http://127.0.0.1:{port}/'
        python=Path(sys.executable).with_name('pythonw.exe')
        def start():
            return subprocess.Popen([str(python),'-c',CHILD,str(port)],cwd=ROOT,
                                    env={**os.environ,'CAREERLENS_HOME':home})
        def healthy():
            with urllib.request.urlopen(url+'api/health',timeout=3) as response:
                assert response.status==200
        browser=pw.chromium.launch(channel='msedge')
        ctx=browser.new_context()
        def tab():
            page=ctx.new_page()
            with page.expect_websocket(timeout=8000) as event:
                page.goto(url)
            assert event.value.url.endswith('/api/page')
            page.locator('.pick-main').first.wait_for(timeout=15000)
            return page
        proc=start()
        try:
            for _ in range(150):
                if events.exists() or proc.poll() is not None:
                    break
                time.sleep(.1)
            assert events.exists() and events.read_text(encoding='utf8').strip()=='opened'
            a=tab()
            b=tab()
            a.close()
            b.reload()
            b.locator('.pick-main').first.wait_for()
            blank=ctx.new_page()
            blank.bring_to_front()
            print('Two tabs, close one, refresh, leave remaining tab in background',flush=True)
            time.sleep(33)
            healthy()
            b.close()
            time.sleep(6)
            assert start().wait(timeout=12)==0
            assert events.read_text(encoding='utf8').count('opened')==2
            c=tab()
            print('Reopened during countdown. Checking full grace period.',flush=True)
            c.close()
            closed=time.monotonic()
            time.sleep(27)
            healthy()
            assert proc.wait(timeout=10)==0
            elapsed=time.monotonic()-closed
            assert 29<=elapsed<=36,elapsed
            with socket.socket() as probe:
                probe.settimeout(1)
                assert probe.connect_ex(('127.0.0.1',port))!=0
            print(f'Launcher exited in {elapsed:.1f}s, port closed.')
        finally:
            browser.close()
            if events.exists():
                print(events.read_text(encoding='utf8'))
            if proc.poll() is None:
                proc.wait(timeout=130)


if __name__=='__main__':
    run()
