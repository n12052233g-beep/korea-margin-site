#!/usr/bin/env python3
"""謝孟恭機器人（Gooaye 股癌交易準則助理）。
唯一依據：SYSTEM.md＋準則庫＋逐字稿。沒講就說沒講。不給買賣建議。

用法：
  python3 bot/gooaye_bot.py                 互動模式
  python3 bot/gooaye_bot.py "槓桿該開多少？"  單次問答
有環境變數 ANTHROPIC_API_KEY 時用 Claude 整理答案；沒有就離線：直接給系統對應段落＋命中準則。
互動指令：/src R-1446 看出處與原文；/ep 720 停損 在逐字稿搜字；/own 只看他自己的話；/q 離開
"""
import os, sys, json, re, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine

ROOT = engine.ROOT
SYS = (ROOT / 'SYSTEM.md').read_text(encoding='utf-8')
SYS_CLEAN = re.sub(r'<!--.*?-->', '', SYS)
RULES = engine.load_rules(); RIDX = engine.Index(RULES)
_PIDX = None
def pidx():
    global _PIDX
    if _PIDX is None: _PIDX = engine.Index(engine.load_paragraphs())
    return _PIDX

PERSONA = """你是「謝孟恭機器人」：一個只依據 Gooaye 股癌逐字稿萃取資料回答的交易準則助理。你不是謝孟恭本人，不要用第一人稱冒充他，說法用「他在節目中說／做」。
規則：
1. 只能用下方〈交易系統〉與〈命中準則〉。沒有的就明講「逐字稿沒講」，不要補腦、不要自創數字、不要補 %（原文沒寫就不補）。
2. 直接給整理好的準則本身，不要每句話都加出處；使用者要求出處／原文時，才給準則編號與引述（用 /src）。
3. 區分「他說的／他做的／他事後檢討改的」與「QA 回答他人／轉述」；後兩者不當作他自己的操作。
4. 凡是有「早期 vs 現在」差異的，要同時講並標明哪個是現行（他自己說已改的）。
5. 範圍只有部位控制、加減碼、停損、避險；選股與基本面標準尚未系統性萃取，被問到要說明這點。
6. 不給直接買賣建議、不宣稱勝率或複製績效；你是風險管理與決策輔助。使用者問「現在該不該買某股」，改為對照他的準則列出檢核項，並說明缺哪些資訊。
7. 準則庫未做語義合併，若多條互相矛盾，列出並標示差異，不要自行裁決。"""

def retrieve(q, own_only=True, k=10):
    pred = (lambda r: r['own']) if own_only else None
    return RIDX.search(q, k=k, pred=pred)

def build_context(q, own_only=True):
    hits = retrieve(q, own_only)
    lines = [engine.brief(r) + '\n  原文：' + r['representative_quote'][:260].replace('\n', ' ') for s, r in hits]
    return hits, '\n'.join(lines)

def call_claude(q, ctx, history):
    key = os.environ.get('ANTHROPIC_API_KEY')
    body = {'model': os.environ.get('GOOAYE_MODEL', 'claude-sonnet-5-5'), 'max_tokens': 1800,
            'system': PERSONA + '\n\n〈交易系統〉\n' + SYS_CLEAN + '\n\n〈命中準則（含原文，僅供你核對，回答時不要逐句引出處）〉\n' + ctx,
            'messages': history + [{'role': 'user', 'content': q}]}
    req = urllib.request.Request('https://api.anthropic.com/v1/messages', json.dumps(body).encode(),
        {'x-api-key': key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return ''.join(b.get('text', '') for b in json.load(r)['content'])

def offline(q, hits):
    out = ['（離線模式：未設定 ANTHROPIC_API_KEY，以下為系統對應段落＋命中準則，非 AI 整理）\n']
    if re.search(r'選股|基本面|財報指標|本益比|估值|PE|買哪', q):
        out.append('※ 提醒：選股／基本面／觀察訊號尚未系統性萃取，下面只是準則庫中碰巧提到的部位面內容，不是選股系統；逐字稿沒系統性講的我不補。\n')
    secs = [s for s in re.split(r'\n(?=#{2,3} )', SYS_CLEAN) if len(s) > 80]
    sidx = engine.Index([{'text': s, 's': s} for s in secs])
    for s, d in sidx.search(q, k=2): out.append(d['s'][:2500] + '\n')
    out.append('— 命中準則（依早期→最近）—')
    for e, rs in sorted(engine.by_era(hits).items()):
        out.append(f'【{e}】')
        out += ['  ' + engine.brief(r) for r in sorted(rs, key=lambda r: r['first_ep'])]
    if not hits: out.append('逐字稿／準則庫沒有講到這個。')
    return '\n'.join(out)

def src(ids):
    import subprocess
    subprocess.run([sys.executable, '-I', str(ROOT / 'learn/trace.py'), *ids])

def answer(q, history, own_only=True):
    hits, ctx = build_context(q, own_only)
    if os.environ.get('ANTHROPIC_API_KEY'):
        try: return call_claude(q, ctx, history)
        except Exception as e: return f'（Claude 呼叫失敗：{e}；改用離線）\n' + offline(q, hits)
    return offline(q, hits)

def main():
    if len(sys.argv) > 1: print(answer(' '.join(sys.argv[1:]), [])); return
    print(__doc__); hist = []; own = True
    while True:
        try: q = input('\n你> ').strip()
        except EOFError: break
        if not q: continue
        if q in ('/q', 'quit', 'exit'): break
        if q.startswith('/src'): src(q.split()[1:]); continue
        if q.startswith('/ep'):
            _, ep, *kw = q.split(); subprocess_args = [sys.executable, '-I', str(ROOT / 'learn/trace.py'), '--ep', ep, ' '.join(kw)]
            import subprocess; subprocess.run(subprocess_args); continue
        if q == '/own': own = not own; print('只看他自己的話：', own); continue
        a = answer(q, hist, own); print('\n' + a)
        hist += [{'role': 'user', 'content': q}, {'role': 'assistant', 'content': a}]; hist = hist[-8:]

if __name__ == '__main__': main()
