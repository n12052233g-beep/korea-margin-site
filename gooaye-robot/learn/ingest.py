#!/usr/bin/env python3
"""迴圈 A：新集數進來 → 更新準則庫（新增／重複／改口／矛盾）。

流程（逐字稿由你丟給 Claude，Claude 萃取，本程式負責把關與入庫）：
  1) prepare  ：python3 learn/ingest.py prepare 722 /path/新逐字稿.md
       → 存進 corpus/whatmkreallysaid/ep722.md，挑出含部位／加減碼／停損／槓桿等關鍵詞的候選段落，
         並附上準則庫中最相近的既有準則，輸出 learn/queue/ep722.candidates.json 給 Claude 萃取。
  2) Claude 依 learn/EXTRACTION_SPEC.md 產生 learn/queue/ep722.extracted.json
  3) apply    ：python3 learn/ingest.py apply learn/queue/ep722.extracted.json          （預設試跑，不寫入）
                python3 learn/ingest.py apply learn/queue/ep722.extracted.json --write   （寫入）
       把關：引述必須逐字出現在該集逐字稿（否則拒收，防止補腦）；
       分類：重複／新增／改口／矛盾；改口與矛盾一律列入 review，不自動裁決。
語義合併未做；相似度只是字面（字元二連詞）輔助，最終判定看 review。
"""
import json, re, sys, shutil, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'bot'))
import engine

ROOT = engine.ROOT
RULES_P = ROOT / 'data/rules.json'
LEDGER = ROOT / 'data/ledger.jsonl'
Q = ROOT / 'learn/queue'
KW = ['部位', '加碼', '減碼', '停損', '停利', '槓桿', '融資', '質押', '維持率', '現金', '水位', '避險', '對沖', '攤平', '分批',
      '上限', '回檔', '抄底', '倉', '曝險', 'drawdown', 'Drawdown', '保證金', '斷頭', '期貨', '空手', '滿倉', 'all in', 'All in']
SHIFT = ['以前', '過去', '早期', '後來', '現在', '改成', '不再', '不像以前', '年輕時', '之前我', '現在比較']
OPP = {('加碼', '減碼'), ('減碼', '加碼'), ('加碼', '停損'), ('停損', '加碼'), ('持有', '停損'), ('停損', '持有'), ('加碼', '觀望'), ('觀望', '加碼')}

def norm(s): return re.sub(r'[\s，。、,.；;：:「」『』"\'（）()*#\-—]', '', s)
def nums(s): return set(re.findall(r'\d+(?:\.\d+)?', s or ''))

def load_rules(): return json.loads(RULES_P.read_text(encoding='utf-8'))

def index_of(rules):
    docs = [{'text': (r['trigger'] + ' ') * 3 + r['action'] + ' ' + r['numbers_raw'] + ' ' + r['representative_quote'], 'r': r} for r in rules]
    return engine.Index(docs)

def prepare(ep, path):
    ep = int(ep); txt = pathlib.Path(path).read_text(encoding='utf-8')
    dest = ROOT / f'corpus/whatmkreallysaid/ep{ep:03d}.md'
    if dest.exists(): print('已存在，不覆蓋：', dest)
    else: dest.write_text(txt, encoding='utf-8'); print('已存入', dest)
    paras = [x.strip() for x in re.split(r'\n\s*\n', txt) if x.strip()]
    idx = index_of(load_rules()); cands = []
    for i, p in enumerate(paras):
        hit = [k for k in KW if k in p]
        if len(hit) >= 2 or (hit and re.search(r'\d', p)):
            near = [{'id': d['r']['id'], 'sim': round(s, 2), 'action': d['r']['action'], 'trigger': d['r']['trigger'][:60]}
                    for s, d in idx.search(p, k=3)]
            cands.append({'para': i, 'keywords': hit, 'text': p, 'nearest_rules': near})
    out = Q / f'ep{ep:03d}.candidates.json'
    out.write_text(json.dumps({'ep': ep, 'n_paragraphs': len(paras), 'candidates': cands}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'EP{ep}：{len(paras)} 段，候選 {len(cands)} 段 →', out)

def classify(item, rules, idx):
    q = (item['trigger'] + ' ') * 3 + item['action'] + ' ' + item.get('numbers_raw', '') + ' ' + item['quote']
    hits = [(s, d['r']) for s, d in idx.search(q, k=3)]
    if not hits: return '新增', None, 0
    s, r = hits[0]
    same_act = r['action'] == item['action']; same_num = nums(r['numbers_raw']) == nums(item.get('numbers_raw'))
    shift = any(k in item['quote'].replace('從以前到現在', '') for k in SHIFT)
    if s >= 0.8 and same_act: return '重複', r, s                      # 幾乎同一句
    if s >= 0.55 and same_act and same_num and not shift: return '重複', r, s
    if s >= 0.35 and shift and (not same_num or not same_act) and item['ep'] > r['last_ep']: return '改口', r, s
    if s >= 0.35 and (item['action'], r['action']) in OPP and not shift: return '矛盾', r, s
    if s >= 0.45 and same_act and not same_num and item['ep'] > r['last_ep']: return '改口', r, s
    return '新增', (r if s >= 0.35 else None), s

def apply(path, write):
    data = json.loads(pathlib.Path(path).read_text(encoding='utf-8')); ep = data['ep']; date = data.get('date', '')
    cand = [ROOT / f'corpus/{d}/ep{ep:03d}.md' for d in ('whatmkreallysaid', 'kevinsmemo-transcripts')]
    tp = next((c for c in cand if c.exists() and c.stat().st_size > 0), None)
    if not tp: sys.exit('找不到該集逐字稿，先 prepare')
    transcript = norm(tp.read_text(encoding='utf-8'))
    rules = load_rules(); idx = index_of(rules); nxt = max(int(r['id'][2:]) for r in rules) + 1
    log, review, rejected = [], [], []
    for it in data['rules']:
        q = norm(it['quote'].replace('…', ''))
        parts = [norm(x) for x in re.split(r'…', it['quote']) if x.strip()]
        if not all(p in transcript for p in parts) or not parts:
            rejected.append((it, '引述不在逐字稿內（拒收，不補腦）')); continue
        if it['type'] not in ('他說的', '他做的', 'QA回答他人', '轉述他人', '他事後檢討改的'):
            rejected.append((it, '類型不合法')); continue
        kind, ref, sim = classify({**it, 'ep': ep}, rules, idx)
        occ = {'temp_id': f'EP{ep}-{len(log)+1:03d}', 'ep': ep, 'date': date, 'timestamp': it.get('timestamp', '無時間戳'),
               'src': 'whatmk', 'source_file': str(tp.relative_to(ROOT)), 'quote': it['quote'], 'topic': it['topic'],
               'action': it['action'], 'trigger': it['trigger'], 'numbers_raw': it.get('numbers_raw', ''), 'type': it['type']}
        if kind == '重複':
            ref['occurrences'] += 1; ref['eps'] = sorted(set(ref['eps'] + [ep])); ref['last_ep'] = ep; ref['last_date'] = date
            ref['confidence'] = '多次重複'; ref['occurrences_detail'].append(occ); rid = ref['id']
            if it['type'] not in ref['types']: ref['types'].append(it['type'])
        else:
            rid = f'R-{nxt:04d}'; nxt += 1
            new = {'id': rid, 'topic': it['topic'], 'action': it['action'], 'trigger': it['trigger'], 'numbers_raw': it.get('numbers_raw', ''),
                   'representative_quote': it['quote'], 'representative_ep': ep, 'representative_date': date,
                   'representative_timestamp': occ['timestamp'], 'representative_source_file': str(tp.relative_to(ROOT)),
                   'first_ep': ep, 'first_date': date, 'last_ep': ep, 'last_date': date, 'occurrences': 1, 'eps': [ep],
                   'types': [it['type']], 'confidence': '單次提及', 'has_revision_type': it['type'] == '他事後檢討改的',
                   'has_qa_or_retold': it['type'] in ('QA回答他人', '轉述他人'), 'quality_flags': ['新集數入庫'], 'occurrences_detail': [occ]}
            if kind == '改口': new['supersedes'] = ref['id']; ref['superseded_by'] = rid; new['has_revision_type'] = True
            if kind == '矛盾': new['conflicts_with'] = ref['id']; ref['conflicts_with'] = rid
            rules.append(new)
        log.append({'ts': int(time.time()), 'ep': ep, 'kind': kind, 'rule': rid, 'ref': ref['id'] if ref else None, 'sim': round(sim, 2)})
        if kind in ('改口', '矛盾'): review.append((kind, rid, ref, it))
    c = {k: sum(1 for l in log if l['kind'] == k) for k in ('新增', '重複', '改口', '矛盾')}
    print(f'EP{ep}：接受 {len(log)}，拒收 {len(rejected)}｜{c}')
    for it, why in rejected: print('  ✗', why, '｜', it['trigger'][:40])
    md = [f'# EP{ep} 入庫審查\n', f'統計：{c}；拒收 {len(rejected)}\n']
    for kind, rid, ref, it in review:
        md += [f'## {kind}：{rid}（對照 {ref["id"]} EP{ref["first_ep"]}~EP{ref["last_ep"]}）',
               f'- 舊：{ref["action"]}｜{ref["trigger"]}｜{ref["numbers_raw"]}', f'- 新：{it["action"]}｜{it["trigger"]}｜{it.get("numbers_raw","")}',
               f'- 新原文：{it["quote"][:300]}', '- 判定（人工）：[ ] 確認  [ ] 實為重複  [ ] 實為新增\n']
    (Q / f'ep{ep:03d}.review.md').write_text('\n'.join(md), encoding='utf-8'); print('審查檔：', Q / f'ep{ep:03d}.review.md')
    if write:
        shutil.copy(RULES_P, RULES_P.with_suffix(f'.bak{int(time.time())}.json'))
        RULES_P.write_text(json.dumps(rules, ensure_ascii=False, indent=1), encoding='utf-8')
        with LEDGER.open('a', encoding='utf-8') as f:
            for l in log: f.write(json.dumps(l, ensure_ascii=False) + '\n')
        print('已寫入 rules.json 與 ledger.jsonl（舊檔已備份）。記得更新 SYSTEM.md 中受影響段落。')
    else: print('（試跑，未寫入；加 --write 才入庫）')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['prepare']: prepare(a[1], a[2])
    elif a[:1] == ['apply']: apply(a[1], '--write' in a)
    else: print(__doc__)
