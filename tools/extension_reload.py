"""확장 파일이 바뀌면 주소 하나로 알려 준다. 확장이 그걸 보고 스스로 다시 켜진다."""
import hashlib
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'extension')
HOST = '127.0.0.1'
PORT = 8791


def rev():
    digest = hashlib.sha1()
    for dirpath, _, names in os.walk(ROOT):
        for name in sorted(names):
            path = os.path.join(dirpath, name)
            try:
                stat = os.stat(path)
            except OSError:
                continue
            digest.update(path.encode('utf-8', 'replace'))
            digest.update(str(stat.st_mtime_ns).encode())
            digest.update(str(stat.st_size).encode())
    return digest.hexdigest()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split('?', 1)[0] != '/rev':
            self.send_response(404)
            self.end_headers()
            return
        body = rev().encode('ascii')
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return


if __name__ == '__main__':
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
