"""Windows desktop entry point for CareerLens. One window owns one local server."""
import http.client
import json
import logging
import os
from pathlib import Path
import socket
import sys
import threading
import time
import traceback
import webbrowser
from lifetime import pages

ROOT = Path(__file__).resolve().parent
HOST = '127.0.0.1'
PORT = 8765
URL = f'http://{HOST}:{PORT}/'


def ready(reopen=False):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=1)
    try:
        conn.request('GET', '/api/health', headers={'X-CareerLens-Open':'1'} if reopen else {})
        response = conn.getresponse()
        if response.status != 200:
            return False
        data = json.loads(response.read(16384))
        return (isinstance(data, dict) and data.get('analytics') == 'DuckDB'
                and data.get('personal') == 'SQLite' and 'searchable' in data)
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        conn.close()


def acquire():
    # Reserve the port before importing the app, even on two rapid double-clicks.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((HOST, PORT))
        return sock
    except OSError as exc:
        sock.close()
        for _ in range(25):
            if ready(reopen=True):
                return None
            time.sleep(.2)
        raise RuntimeError(f'本机端口 {PORT} 已占用或暂时不可用。请稍后再试。') from exc


def open_site():
    if not webbrowser.open(URL):
        from tkinter import messagebox
        messagebox.showinfo('职镜 CareerLens', '请在浏览器中打开 ' + URL)


def control(sock):
    import tkinter as tk
    from tkinter import messagebox
    from tkinter import font

    window = tk.Tk()
    window.title('职镜 CareerLens')
    window.configure(bg='#f4f8f8')
    window.resizable(False, False)
    title = font.Font(family='Microsoft YaHei UI', size=15, weight='bold')
    regular = font.Font(family='Microsoft YaHei UI', size=10)
    panel = tk.Frame(window, bg='white', padx=26, pady=22)
    panel.pack(fill='both', expand=True, padx=12, pady=12)
    tk.Label(panel, text='职镜  CareerLens', bg='white', fg='#087f71', font=title).pack(anchor='w')
    status = tk.StringVar(value='正在启动本机服务，请稍候…')
    tk.Label(panel, textvariable=status, bg='white', fg='#183645', font=regular).pack(anchor='w', pady=(14, 6))
    tk.Label(panel, text='关闭最后一个职镜网页 30 秒后自动退出。可最小化此窗口。', bg='white',
             fg='#596c77', font=regular).pack(anchor='w')
    actions = tk.Frame(panel, bg='white')
    actions.pack(fill='x', pady=(20, 0))
    def reopen():
        if pages.opening():
            open_site()

    launch = tk.Button(actions, text='打开网站', command=reopen, state='disabled',
                       font=regular, bg='#087f71', fg='white', relief='flat', padx=16, pady=6)
    launch.pack(side='left')
    server = None
    stopping = threading.Event()
    errors = []

    def serve():
        nonlocal server
        try:
            import uvicorn
            import websockets  # Required for page lifetime notifications.
            server = uvicorn.Server(uvicorn.Config('api:app', host=HOST, port=PORT,
                                    access_log=False, log_config=None))
            if not stopping.is_set():
                server.run(sockets=[sock])
        except BaseException:
            errors.append(traceback.format_exc())
            logging.exception('CareerLens startup failed')

    def stop():
        stopping.set()
        if server:
            server.should_exit = True
        launch.configure(state='disabled')
        shutdown.configure(state='disabled')
        status.set('正在等待当前请求完成并停止服务…')

    shutdown = tk.Button(actions, text='停止服务并退出', command=stop, font=regular,
                         bg='#e8f3f2', fg='#145b55', relief='flat', padx=16, pady=6)
    shutdown.pack(side='right')
    window.protocol('WM_DELETE_WINDOW', stop)
    worker = threading.Thread(target=serve, name='CareerLens')
    worker.start()
    opened = False

    def monitor():
        nonlocal opened
        if not worker.is_alive():
            if not stopping.is_set():
                detail = errors[0].strip().splitlines()[-1] if errors else '服务意外结束'
                messagebox.showerror('职镜启动失败', detail + '\n可运行项目中的 start.cmd 查看详情。', parent=window)
            window.destroy()
            return
        if not opened and not stopping.is_set() and server and server.started and ready():
            opened = True
            pages.opening(60)  # Allow a slow default browser to start.
            launch.configure(state='normal')
            open_site()
        if opened and not stopping.is_set():
            count, remaining = pages.poll()
            if remaining == 0:
                stop()
            elif count:
                status.set(f'已打开 {count} 个职镜页面  ·  ' + URL)
            else:
                status.set(f'等待网页连接，{remaining} 秒后自动退出')
        window.after(300 if not opened or stopping.is_set() else 500, monitor)

    window.after(100, monitor)
    try:
        window.mainloop()
    finally:
        stop_signal = server
        stopping.set()
        if stop_signal:
            stop_signal.should_exit = True
        worker.join()


def main():
    os.chdir(ROOT)
    sock = acquire()
    if sock is None:
        open_site()
        return
    with sock:
        for rel in ['data/processed/career.duckdb', 'web/dist/index.html']:
            if not (ROOT / rel).is_file():
                raise FileNotFoundError('缺少 ' + rel + '，请检查项目目录或运行 setup.cmd。')
        control(sock)


if __name__ == '__main__':
    try:
        if sys.stderr is None:
            sys.stderr = sys.stdout = open(os.devnull, 'w')
        main()
    except Exception as exc:
        from tkinter import messagebox
        messagebox.showerror('职镜 CareerLens', str(exc))
