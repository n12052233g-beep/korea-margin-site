#!/usr/bin/env python3
"""謝孟恭機器人：本機網頁服務（只綁 127.0.0.1，資料與金鑰都留在你的電腦）。
  python3 web/server.py            → 開 http://localhost:8765
環境變數：ANTHROPIC_API_KEY（可選，有就用 Claude 整理；沒有就顯示檢索結果）
          GOOAYE_MODEL（可選，預設 claude-sonnet-5-5）　PORT（可選，預設 8765；被占用會自動往後找）
需要：data/rules.json（準則庫；沒有的話只能搜 SYSTEM.md）、corpus/（只有 /ep 搜逐字稿用得到）。
"""
import json, os, re, sys, pathlib, collections
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'bot'))
import engine, gooaye_bot as g

ROOT = engine.ROOT
HAS_RULES = (ROOT / 'data/rules.json').exists()
SECS = [s for s in re.split(r'\n(?=#{2,3} )', g.SYS_CLEAN) if len(s) > 80]
SIDX = engine.Index([{'text': s, 's': s} for s in SECS])
RULES = {r['id']: r for r in g.RULES} if HAS_RULES else {}
OUT_OF_SCOPE = re.compile(r'選股|基本面|財報指標|本益比|估值|PE|買哪')

def rule_json(r, full=False):
    d = {'id': r['id'], 'ep': r['first_ep'], 'last_ep': r['last_ep'], 'type': r['types'][0], 'action': r['action'],
         'trigger': r['trigger'], 'numbers': r['numbers_raw'], 'era': engine.era(r['first_ep'])}
    if full: d['quote'] = r['representative_quote']; d['occ'] = [{'ep': o['ep'], 'date': o['date'], 'type': o['type'], 'quote': o['quote']} for o in r['occurrences_detail']]
    return d

def ask(q, own_only, history):
    hits = g.retrieve(q, own_only) if HAS_RULES else []
    ctx = '\n'.join(engine.brief(r) + '\n  原文：' + r['representative_quote'][:260].replace('\n', ' ') for s, r in hits)
    secs = [d['s'] for s, d in SIDX.search(q, k=2)]
    res = {'secs': secs, 'rules': [rule_json(r) for s, r in hits], 'has_rules': HAS_RULES, 'ai': None, 'note': None}
    if OUT_OF_SCOPE.search(q): res['note'] = '選股／基本面／觀察訊號尚未系統性萃取，以下只是準則庫碰巧提到的部位面內容，不是選股系統。'
    if os.environ.get('ANTHROPIC_API_KEY'):
        try: res['ai'] = g.call_claude(q, ctx, history[-8:])
        except Exception as e: res['note'] = (res['note'] or '') + f' Claude 呼叫失敗：{e}（改顯示檢索結果）'
    return res

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype='application/json; charset=utf-8'):
        b = body if isinstance(body, bytes) else body.encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == '/': return self.send(200, (pathlib.Path(__file__).parent / 'app.html').read_text(encoding='utf-8'), 'text/html; charset=utf-8')
        if self.path == '/api/status': return self.send(200, json.dumps({'rules': len(RULES), 'ai': bool(os.environ.get('ANTHROPIC_API_KEY'))}))
        m = re.match(r'/api/rule/(R-\d{4})$', self.path)
        if m: r = RULES.get(m.group(1)); return self.send(200 if r else 404, json.dumps(rule_json(r, True) if r else {'error': '不存在'}, ensure_ascii=False))
        self.send(404, '{}')
    def do_POST(self):
        if self.path != '/api/ask': return self.send(404, '{}')
        try:
            d = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            q = str(d.get('q', '')).strip()[:1000]
            if not q: return self.send(400, json.dumps({'error': '空問題'}))
            self.send(200, json.dumps(ask(q, bool(d.get('own', True)), d.get('history', [])), ensure_ascii=False))
        except Exception as e: self.send(500, json.dumps({'error': str(e)}, ensure_ascii=False))

if __name__ == '__main__':
    import socket, webbrowser, threading
    port = int(os.environ.get('PORT', 8765))
    for p in range(port, port + 20):                      # 該位置被占用就往後找
        with socket.socket() as s:
            if s.connect_ex(('127.0.0.1', p)) != 0: port = p; break
    else: sys.exit(f'{port}–{port+19} 都被占用，請用 PORT=其他數字 重試')
    print(f'準則 {len(RULES)} 條｜Claude：{"已啟用" if os.environ.get("ANTHROPIC_API_KEY") else "未設定金鑰（離線檢索）"}')
    if not HAS_RULES: print('※ 找不到 data/rules.json：只能搜 SYSTEM.md。先執行 setup_data.py，再重啟。')
    url = f'http://localhost:{port}'; print('打開', url, '（Ctrl+C 結束）')
    if not os.environ.get('NO_BROWSER'): threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
