"""Static Folio server with a local Ollama text summary endpoint."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import URLError
import json
import base64
import binascii
import subprocess
from pathlib import Path


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path == '/api/ocr':
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if length < 1 or length > 6_000_000:
                    self.send_error(413)
                    return
                data = json.loads(self.rfile.read(length))
                image = base64.b64decode(data.get('image', ''), validate=True)
                if not image or len(image) > 4_000_000:
                    self.send_error(413)
                    return
                binary = Path(__file__).with_name('folio-ocr')
                result = subprocess.run([str(binary)], input=image,
                                        capture_output=True, timeout=45, check=True)
                body = result.stdout
                self.send_response(200)
            except (ValueError, binascii.Error, subprocess.SubprocessError, OSError, json.JSONDecodeError):
                body = json.dumps({'error': '手書き文字を認識できませんでした'},
                                  ensure_ascii=False).encode()
                self.send_response(503)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path != '/api/summarize':
            self.send_error(404)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length < 1 or length > 50000:
                self.send_error(413)
                return
            data = json.loads(self.rfile.read(length))
            source = data.get('text', '')
            if not isinstance(source, str) or not source.strip() or len(source) > 20000:
                self.send_error(400)
                return
            prompt = ('以下のノートの入力テキストを日本語で要約してください。'
                      '出力形式は「要点」見出しと箇条書き3〜5項目です。'
                      '入力にない事実を補わず、不明は「不明」としてください。'
                      '手書きや画像は入力に含まれていません。\n\n入力:\n' + source)
            payload = json.dumps({'model': 'qwen3:14b', 'prompt': prompt,
                                  'stream': False, 'think': False}).encode()
            req = Request('http://localhost:11434/api/generate', data=payload,
                          headers={'Content-Type': 'application/json'})
            with urlopen(req, timeout=120) as response:
                result = json.load(response)
            body = json.dumps({'summary': result.get('response', '').strip()},
                              ensure_ascii=False).encode()
            self.send_response(200)
        except (URLError, TimeoutError, ValueError, KeyError) as exc:
            body = json.dumps({'error': 'qwen3:14b を利用できません'},
                              ensure_ascii=False).encode()
            self.send_response(503)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8917), Handler).serve_forever()
