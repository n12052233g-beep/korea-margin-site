#!/usr/bin/env python3
"""出處追溯：只在你要核對時才用。
  trace.py R-1446 [R-xxxx ...]   顯示準則的每次出現（集數、日期、類型、逐字引述）
  trace.py --check               核對 SYSTEM.md 的 <!--R-xxxx--> 註記：編號存在、行內數字能在被引準則中找到
  trace.py --ep 720 "停損"        在逐字稿裡直接搜字（顯示前後文）
"""
import json, re, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = {r['id']: r for r in json.loads((ROOT/'data/rules.json').read_text(encoding='utf-8'))}

def show(rid):
    r = RULES.get(rid)
    if not r: print(rid, '不存在'); return
    print(f"== {rid}｜{r['topic']}｜{r['action']}｜首次 EP{r['first_ep']}｜出現 {r['occurrences']} 次｜{'/'.join(r['types'])}")
    print('觸發：', r['trigger']); print('數字：', r['numbers_raw'] or '（空）')
    for o in r['occurrences_detail']:
        print(f"  - EP{o['ep']} {o['date']} [{o['type']}] {o['timestamp']} {o['source_file']}")
        print('    ', o['quote'])
    print()

def check():
    text = (ROOT/'SYSTEM.md').read_text(encoding='utf-8')
    bad = 0
    for n, line in enumerate(text.splitlines(), 1):
        ids = re.findall(r'R-\d{4}', ' '.join(re.findall(r'<!--(.*?)-->', line)))
        if not ids: continue
        for i in ids:
            if i not in RULES: print(f'L{n}: {i} 不存在'); bad += 1
        pool = ' '.join(RULES[i]['representative_quote'] + RULES[i]['trigger'] + RULES[i]['numbers_raw'] + ' '.join(o['quote'] for o in RULES[i]['occurrences_detail']) for i in ids if i in RULES)
        pool = pool.replace(',', '').replace('，', '')
        body = re.sub(r'<!--.*?-->', '', line)
        body = re.sub(r'EP\d+|§\d+(\.\d+)?', '', body)
        miss = [t for t in set(re.findall(r'\d+(?:\.\d+)?', body.replace(',', ''))) if t not in pool]
        if miss: print(f'L{n}: 數字 {miss} 不在所引準則內 → {body.strip()[:70]}'); bad += 1
    print('完成，待查行數：', bad)

def grep(ep, kw):
    for d in ('whatmkreallysaid', 'kevinsmemo-transcripts'):
        p = ROOT/'corpus'/d/f'ep{int(ep):03d}.md'
        if not p.exists(): continue
        t = p.read_text(encoding='utf-8')
        for m in re.finditer(re.escape(kw), t):
            print(f'[{d}] …{t[max(0,m.start()-120):m.end()+120]}…\n'.replace('\n', ' ')); 
            print()

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: print(__doc__)
    elif a[0] == '--check': check()
    elif a[0] == '--ep': grep(a[1], a[2])
    else:
        for x in a: show(x)
