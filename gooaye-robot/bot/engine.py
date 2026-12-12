"""檢索引擎：準則庫＋逐字稿段落。純標準庫。"""
import json, math, re, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
OWN = ('他說的', '他做的', '他事後檢討改的')          # 他自己的話／操作
OTHER = ('QA回答他人', '轉述他人')                    # 不當作他自己的操作

def toks(s):
    s = re.sub(r'\s+', '', s.lower())
    out = re.findall(r'[a-z]+|\d+(?:\.\d+)?', s)
    cj = re.sub(r'[^一-鿿]', ' ', s)
    for seg in cj.split():
        out += [seg[i:i+2] for i in range(len(seg)-1)] or [seg]
    return out

class Index:
    def __init__(self, docs):
        self.docs = docs
        self.tf = [collections.Counter(toks(d['text'])) for d in docs]
        df = collections.Counter(t for tf in self.tf for t in tf)
        n = len(docs)
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}
        self.norm = [math.sqrt(sum((c * self.idf[t]) ** 2 for t, c in tf.items())) or 1 for tf in self.tf]
        self.inv = collections.defaultdict(list)
        for i, tf in enumerate(self.tf):
            for t in tf: self.inv[t].append(i)

    def search(self, q, k=8, pred=None):
        qt = collections.Counter(toks(q)); scores = collections.defaultdict(float)
        qn = math.sqrt(sum((c * self.idf.get(t, 0)) ** 2 for t, c in qt.items())) or 1
        for t, c in qt.items():
            if t not in self.idf: continue
            w = c * self.idf[t]
            for i in self.inv[t]: scores[i] += w * self.tf[i][t] * self.idf[t]
        res = [(s / (qn * self.norm[i]), i) for i, s in scores.items() if not pred or pred(self.docs[i])]
        res.sort(reverse=True)
        return [(s, self.docs[i]) for s, i in res[:k]]

def load_rules():
    rs = json.loads((ROOT / 'data/rules.json').read_text(encoding='utf-8'))
    for r in rs:
        r['text'] = (r['trigger'] + ' ') * 3 + ' '.join([r['topic'], r['action'], r['numbers_raw']]) + ' ' + r['representative_quote']
        r['own'] = any(t in OWN for t in r['types'])
    return rs

def load_paragraphs():
    docs = []
    files = {int(p.stem[2:]): p for p in (ROOT / 'corpus/kevinsmemo-transcripts').glob('ep*.md') if p.stat().st_size > 0}
    files.update({int(p.stem[2:]): p for p in (ROOT / 'corpus/whatmkreallysaid').glob('ep*.md')})   # 無時間戳全文優先；EP712+ 只有 kevinsmemo 版
    for ep, p in sorted(files.items()):
        txt = p.read_text(encoding='utf-8')
        paras = [x.strip() for x in re.split(r'\n\s*\n', txt) if len(x.strip()) > 30]
        buf = ''
        for x in paras:
            buf += x + '\n'
            if len(buf) > 350: docs.append({'ep': ep, 'text': buf.strip()}); buf = ''
        if buf: docs.append({'ep': ep, 'text': buf.strip()})
    return docs

def era(ep):
    return '早期(EP1–200)' if ep <= 200 else '中期(EP201–450)' if ep <= 450 else '近期(EP451–600)' if ep <= 600 else '最近(EP601+)'

def by_era(hits):
    g = collections.defaultdict(list)
    for s, r in hits: g[era(r['first_ep'])].append(r)
    return g

def brief(r):
    nums = f"｜數字：{r['numbers_raw']}" if r['numbers_raw'] else ''
    return f"{r['id']} EP{r['first_ep']} [{'/'.join(sorted({t[:3] for t in r['types']}))}] {r['action']}｜{r['trigger']}{nums}"
