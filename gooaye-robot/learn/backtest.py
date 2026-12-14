#!/usr/bin/env python3
"""迴圈 B：用市場結果回測學習。

誠實的邊界：
- 只回測「訊號可以被價格／VIX／融資資料機械化」的準則；多數準則是裁量（看不懂就減碼、熱度極高…），不測。
- 回測結果只是在準則旁邊貼「驗證標籤」（data/validation.json），不改他說過的話、不改 SYSTEM.md 的原意。
- 沒有價格資料就不會有結果。本環境不能下載行情；請自備 CSV（欄位：date,close[,high,low]），例如 加權指數、0050、NQ、VIX。
- 這是事件研究（訊號後 N 日報酬／最大不利波動，對照無條件基準＋前後期穩定性），不是績效宣稱。

用法：
  python3 learn/backtest.py run  --prices twii.csv [--vix vix.csv] [--split 2020-01-01]
  python3 learn/backtest.py lev  --prices twii.csv          槓桿×回撤（對照「大盤回 8%、2~2.5 倍要回 16% 以內」）
  python3 learn/backtest.py selftest                        用合成資料驗證程式本身（結果不代表市場）
"""
import csv, json, sys, math, statistics as st, pathlib, argparse, random, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parent.parent
HORIZ = (5, 20, 60, 120)

def load(p):
    rows = []
    for r in csv.DictReader(open(p, encoding='utf-8-sig')):
        k = {x.lower().strip(): v for x, v in r.items()}
        try: rows.append((k.get('date') or k.get('日期'), float(k.get('close') or k.get('收盤價') or k.get('adj close'))))
        except (TypeError, ValueError): pass
    rows.sort(); return [d for d, _ in rows], [c for _, c in rows]

def ma(x, n): return [None if i < n - 1 else sum(x[i-n+1:i+1]) / n for i in range(len(x))]

# ---------- 訊號（對應準則編號；一律只用當日以前資訊）----------
def sig_ma_break(c, n):          # 收盤由上往下跌破 n 日均線（EP615 破季線、EP680 破季線砍、EP715 大均線）
    m = ma(c, n); return [i for i in range(n, len(c)) if m[i-1] and c[i-1] >= m[i-1] and c[i] < m[i]]
def sig_ma_reclaim(c, n, hold=3): # 收復 n 日均線並站穩 hold 天（EP719 危險解除、EP712 反彈到季線）
    m = ma(c, n); return [i for i in range(n + hold, len(c)) if all(c[j] > m[j] for j in range(i-hold+1, i+1)) and c[i-hold] <= m[i-hold]]
def sig_dd(c, pct, look=250):    # 自近 look 日高點回檔達 pct 的第一天（EP706/716 回檔幅度、EP446 抄底）
    out, armed = [], True
    for i in range(look, len(c)):
        hi = max(c[i-look:i]); d = c[i] / hi - 1
        if d <= -pct and armed: out.append(i); armed = False
        if d > -pct / 2: armed = True
    return out
def sig_prior_low_break(c, look=120, below=(0.03, 0.05)):   # 跌破前低 3~5%（EP610、EP706）
    out, last = [], -99
    for i in range(look + 20, len(c)):
        lo = min(c[i-look:i-20])
        if lo * (1 - below[1]) <= c[i] <= lo * (1 - below[0]) and i - last > 20: out.append(i); last = i
    return out
def sig_no_new_low(c, k=5, look=60):   # EP609「過去三五天有新低價就不抄底」：回傳「近 k 日未創 look 日新低」的日子，與 sig_dd 取交集
    return {i for i in range(look, len(c)) if min(c[i-k+1:i+1]) > min(c[i-look:i-k+1])}
def sig_vix(v, th=40): return [i for i in range(1, len(v)) if v[i-1] < th <= v[i]]   # EP554/565 VIX 超過 40

def fwd(c, idx, h): return [c[i+h] / c[i] - 1 for i in idx if i + h < len(c)]
def mae(c, idx, h=60): return [min(c[i:i+h+1]) / c[i] - 1 for i in idx if i + h < len(c)]
def dedupe(idx, gap=20):
    out = []
    for i in idx:
        if not out or i - out[-1] >= gap: out.append(i)
    return out

def study(name, dates, c, idx, split):
    idx = dedupe(sorted(idx)); res = {'name': name, 'n': len(idx), 'events': [dates[i] for i in idx][:50]}
    base = {h: [c[i+h] / c[i] - 1 for i in range(len(c) - h)] for h in HORIZ}
    for h in HORIZ:
        f = fwd(c, idx, h); b = base[h]
        res[f'h{h}'] = {'n': len(f), 'mean': round(st.mean(f), 4) if f else None, 'median': round(st.median(f), 4) if f else None,
                        'win': round(sum(x > 0 for x in f) / len(f), 3) if f else None, 'base_mean': round(st.mean(b), 4), 'base_win': round(sum(x > 0 for x in b) / len(b), 3)}
    m = mae(c, idx); res['mae60_median'] = round(st.median(m), 4) if m else None; res['mae60_worst'] = round(min(m), 4) if m else None
    if split:
        a = [i for i in idx if dates[i] < split]; b2 = [i for i in idx if dates[i] >= split]
        res['split'] = {'before': {'n': len(a), 'h60_mean': round(st.mean(fwd(c, a, 60)), 4) if fwd(c, a, 60) else None},
                        'after': {'n': len(b2), 'h60_mean': round(st.mean(fwd(c, b2, 60)), 4) if fwd(c, b2, 60) else None}}
    res['verdict'] = verdict(res); return res

def verdict(r):
    if r['n'] < 8: return '樣本不足（<8 次事件）'
    h = r['h60']
    if h['mean'] is None: return '資料不足'
    edge = h['mean'] - h['base_mean']; s = r.get('split')
    stable = True
    if s and s['before']['h60_mean'] is not None and s['after']['h60_mean'] is not None and s['before']['n'] >= 4 and s['after']['n'] >= 4:
        stable = (s['before']['h60_mean'] - h['base_mean']) * (s['after']['h60_mean'] - h['base_mean']) > 0
    if not stable: return '前後期方向不同：過去會這樣、現在不一定（需人工看）'
    return ('資料支持（訊號後 60 日平均高於基準）' if edge > 0.01 else '資料不支持（未優於基準）' if edge < -0.01 else '無明顯差異')

TESTS = [  # (準則編號, 說明, 產生訊號的函式)
    ('R-0863', '跌破季線(60日)後 60 日報酬', lambda d, c, v: sig_ma_break(c, 60)),
    ('R-0893', '跌破 240 日均線後 60 日報酬', lambda d, c, v: sig_ma_break(c, 240)),
    ('R-1953', '收復季線並站穩 3 日（危險解除）', lambda d, c, v: sig_ma_reclaim(c, 60)),
    ('R-1012', '跌破近 120 日前低 3~5%（抄底位置）', lambda d, c, v: sig_prior_low_break(c)),
    ('R-0843', '前低跌破＋近 5 日不創新低（不在新低時抄底）', lambda d, c, v: sorted(set(sig_prior_low_break(c)) & sig_no_new_low(c))),
    ('R-1936', '自高點回檔 20% 第一天', lambda d, c, v: sig_dd(c, 0.20)),
    ('R-1936b', '自高點回檔 30% 第一天', lambda d, c, v: sig_dd(c, 0.30)),
    ('R-0752', 'VIX 上穿 40（需 --vix，與指數日期對齊）', lambda d, c, v: sig_vix(v, 40) if v else []),
]

def run(a):
    d, c = load(a.prices); v = None
    if a.vix:
        vd, vc = load(a.vix); m = dict(zip(vd, vc)); v = [m.get(x, 0) for x in d]
    out = []
    for rid, desc, f in TESTS:
        idx = f(d, c, v)
        if not idx: print(f'{rid} {desc}：無事件/無資料，略過'); continue
        r = study(f'{rid} {desc}', d, c, idx, a.split); r['rule'] = rid.split('b')[0] if rid.endswith('b') else rid; out.append(r)
        print(f"{r['name']}\n  事件 {r['n']}｜60日 平均 {r['h60']['mean']} 勝率 {r['h60']['win']}（基準 {r['h60']['base_mean']}/{r['h60']['base_win']}）｜MAE60 中位 {r['mae60_median']} 最差 {r['mae60_worst']}\n  → {r['verdict']}")
    p = ROOT / 'data/validation.json'; p.write_text(json.dumps({'prices': a.prices, 'range': [d[0], d[-1]], 'split': a.split, 'results': out}, ensure_ascii=False, indent=1), encoding='utf-8')
    print('已寫入', p, '（只是驗證標籤，不改準則原意）')

def lev(a):
    d, c = load(a.prices)
    print('槓桿×最大回撤（簡化：不含融資利息、強制平倉僅以淨值<=0 近似；真正的維持率斷頭要用券商規則另算）')
    peak = c[0]; mdd = 0
    for x in c: peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    print(f'標的最大回撤 {mdd:.1%}')
    for L in (1.0, 1.1, 1.3, 1.6, 1.8, 2.0, 2.5, 5.0):
        eq, pk, dd, dead = 1.0, 1.0, 0, False
        for i in range(1, len(c)):
            eq *= max(0, 1 + L * (c[i] / c[i-1] - 1)); pk = max(pk, eq); dd = min(dd, eq / pk - 1)
            if eq <= 0.0001: dead = True; break
        print(f'  槓桿 {L:>3}：淨值最大回撤 {dd:.1%}{"（歸零）" if dead else ""}｜期末淨值 {eq:.2f}')

def selftest():
    random.seed(1); c = [100.0]; d0 = dt.date(2010, 1, 1); dates = []
    for i in range(3000): c.append(c[-1] * math.exp(random.gauss(0.0003, 0.012)))
    dates = [(d0 + dt.timedelta(days=i)).isoformat() for i in range(len(c))]
    tmp = ROOT / 'learn/queue/_synthetic.csv'
    tmp.write_text('date,close\n' + '\n'.join(f'{a},{b:.4f}' for a, b in zip(dates, c)), encoding='utf-8')
    ns = argparse.Namespace(prices=str(tmp), vix=None, split='2016-01-01'); print('【合成隨機資料，只驗證程式，結果不代表任何市場】'); run(ns); lev(ns); tmp.unlink()
    (ROOT / 'data/validation.json').unlink(missing_ok=True)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(add_help=False); ap.add_argument('cmd', nargs='?'); ap.add_argument('--prices'); ap.add_argument('--vix'); ap.add_argument('--split')
    a = ap.parse_args()
    if a.cmd == 'run': run(a)
    elif a.cmd == 'lev': lev(a)
    elif a.cmd == 'selftest': selftest()
    else: print(__doc__)
