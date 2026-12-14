#!/usr/bin/env python3
"""產生 web/index.html（單檔、本機開啟）。內嵌 SYSTEM.md；準則庫 rules.json 由使用者在頁面自行載入，不內嵌、不上傳。
選填：貼入自己的 Anthropic API 金鑰，就用 Claude 整理答案（金鑰只存在這個分頁的記憶體，直接從瀏覽器送到 api.anthropic.com）。"""
import json, re, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'bot'))
import gooaye_bot as g
ROOT = g.ROOT
sysmd = g.SYS_CLEAN
tpl = r'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>謝孟恭機器人（部位／加減碼／停損 準則助理）</title>
<style>
:root{--bg:#fafaf8;--fg:#1d1d1b;--mut:#6b6b66;--ln:#dcdcd5;--ac:#1f5f4a;--card:#fff}
@media(prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecece6;--mut:#9a9a92;--ln:#33332f;--ac:#6fcfa8;--card:#1f1f1d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.65 -apple-system,"Noto Sans TC","PingFang TC",sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:20px 16px 80px}h1{font-size:1.25rem;margin:.2em 0}.sub{color:var(--mut);font-size:.88rem}
.box{background:var(--card);border:1px solid var(--ln);border-radius:10px;padding:14px;margin:14px 0}
input[type=text],input[type=password]{width:100%;padding:10px;border:1px solid var(--ln);border-radius:8px;background:var(--bg);color:var(--fg);font:inherit}
button{padding:9px 14px;border:1px solid var(--ac);background:var(--ac);color:#fff;border-radius:8px;font:inherit;cursor:pointer}button.g{background:none;color:var(--ac)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.row>input[type=text]{flex:1;min-width:200px}
.h{font-weight:600;margin-top:.8em}.q{border-left:3px solid var(--ln);padding-left:10px;color:var(--mut);font-size:.9rem;margin:.3em 0}
pre{white-space:pre-wrap;font:inherit;margin:0}.tag{font-size:.78rem;color:var(--mut)}table{border-collapse:collapse;width:100%;font-size:.88rem}td,th{border:1px solid var(--ln);padding:5px 7px;vertical-align:top}
.warn{font-size:.82rem;color:var(--mut)}label{font-size:.88rem;color:var(--mut)}
</style></head><body><div class="wrap">
<h1>謝孟恭機器人</h1><div class="sub">只依據 Gooaye 逐字稿萃取的「部位控制／加減碼／停損」準則。不是謝孟恭本人，不給買賣建議；逐字稿沒講的就說沒講。選股／基本面尚未系統性萃取。</div>
<div class="box"><div class="row"><input id="q" type="text" placeholder="問：槓桿開多少？財報前要不要減碼？融資維持率多少是買點？" autofocus><button id="go">問</button></div>
<div class="row" style="margin-top:10px"><label>載入準則庫（可選，才會有命中準則與原文）<input id="rf" type="file" accept=".json"></label>
<label><input id="own" type="checkbox" checked> 只看他自己的話／操作（排除 QA 回答他人、轉述）</label></div>
<div class="row" style="margin-top:10px"><label style="flex:1;min-width:240px">Anthropic API 金鑰（可選，用 Claude 整理答案；只留在此分頁）<input id="key" type="password" placeholder="sk-ant-…"></label></div>
<div class="warn" id="st">狀態：未載入準則庫（目前只能搜 SYSTEM.md）。</div></div>
<div id="out"></div>
<div class="box"><div class="h">交易系統全文</div><div id="toc" class="sub"></div></div>
</div>
<script>
const SYS=__SYS__;
const secs=SYS.split(/\n(?=#{2,3} )/).filter(s=>s.length>80);
let RULES=null,RI=null;
const toks=s=>{s=s.toLowerCase().replace(/\s+/g,'');const o=s.match(/[a-z]+|\d+(?:\.\d+)?/g)||[];for(const seg of s.replace(/[^一-鿿]/g,' ').split(' ')){if(!seg)continue;if(seg.length==1)o.push(seg);for(let i=0;i<seg.length-1;i++)o.push(seg.slice(i,i+2))}return o};
function build(docs){const tf=docs.map(d=>{const m=new Map();toks(d.text).forEach(t=>m.set(t,(m.get(t)||0)+1));return m});const df=new Map();tf.forEach(m=>m.forEach((_,t)=>df.set(t,(df.get(t)||0)+1)));const idf=new Map();df.forEach((c,t)=>idf.set(t,Math.log(1+docs.length/c)));const nm=tf.map(m=>{let s=0;m.forEach((c,t)=>s+=(c*idf.get(t))**2);return Math.sqrt(s)||1});return{docs,tf,idf,nm}}
function search(ix,q,k,pred){const qm=new Map();toks(q).forEach(t=>qm.set(t,(qm.get(t)||0)+1));let qn=0;qm.forEach((c,t)=>qn+=((ix.idf.get(t)||0)*c)**2);qn=Math.sqrt(qn)||1;const res=[];ix.docs.forEach((d,i)=>{if(pred&&!pred(d))return;let s=0;qm.forEach((c,t)=>{const w=ix.idf.get(t);if(w&&ix.tf[i].has(t))s+=c*w*ix.tf[i].get(t)*w});if(s>0)res.push([s/(qn*ix.nm[i]),d])});res.sort((a,b)=>b[0]-a[0]);return res.slice(0,k)}
const SI=build(secs.map(s=>({text:s,s})));
const esc=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const era=e=>e<=200?'早期 EP1–200':e<=450?'中期 EP201–450':e<=600?'近期 EP451–600':'最近 EP601+';
document.getElementById('toc').innerHTML=secs.filter(s=>s.startsWith('## ')).map(s=>{const t=s.split('\n')[0].slice(3);return `<details><summary>${esc(t)}</summary><pre>${esc(s)}</pre></details>`}).join('');
document.getElementById('rf').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{RULES=JSON.parse(await f.text());RULES.forEach(r=>{r.text=(r.trigger+' ').repeat(3)+r.topic+' '+r.action+' '+r.numbers_raw+' '+r.representative_quote;r.own=r.types.some(t=>['他說的','他做的','他事後檢討改的'].includes(t))});RI=build(RULES);document.getElementById('st').textContent=`狀態：已載入 ${RULES.length} 條準則（只在你的瀏覽器內，沒有上傳）。`}catch(x){document.getElementById('st').textContent='載入失敗：'+x.message}};
const PERSONA=`你是「謝孟恭機器人」：只依據 Gooaye 股癌逐字稿萃取資料回答的交易準則助理。你不是謝孟恭本人，不要用第一人稱冒充他，說「他在節目中說／做」。規則：1.只能用〈交易系統〉與〈命中準則〉，沒有的就明講「逐字稿沒講」，不補腦、不自創數字、原文沒寫%就不補。2.直接給整理好的準則，不要每句加出處；使用者要求時才給準則編號與引述。3.區分他說的／做的／事後檢討改的，與QA回答他人／轉述（後兩者不當作他自己的操作）。4.有早期vs現在差異要同時講並標明現行。5.範圍只有部位控制、加減碼、停損、避險；選股與基本面尚未系統性萃取，被問到要說明。6.不給直接買賣建議、不宣稱勝率；被問該不該買某股時，改列對照他準則的檢核項與缺少的資訊。7.若多條互相矛盾就列出差異，不自行裁決。`;
async function ask(){const q=document.getElementById('q').value.trim();if(!q)return;const out=document.getElementById('out');const own=document.getElementById('own').checked;
const hits=RI?search(RI,q,10,own?(d=>d.own):null):[];const ss=search(SI,q,2,null);
let h='';if(/選股|基本面|財報指標|本益比|估值|買哪/.test(q))h+='<div class="box warn">提醒：選股／基本面／觀察訊號尚未系統性萃取，以下只是準則庫碰巧提到的部位面內容，不是選股系統。</div>';
const key=document.getElementById('key').value.trim();
if(key){out.innerHTML='<div class="box">Claude 整理中…</div>';const ctx=hits.map(([s,r])=>`${r.id} EP${r.first_ep} [${r.types[0]}] ${r.action}｜${r.trigger}｜數字：${r.numbers_raw}\n原文：${r.representative_quote.slice(0,260)}`).join('\n');
try{const r=await fetch('https://api.anthropic.com/v1/messages',{method:'POST',headers:{'x-api-key':key,'anthropic-version':'2023-06-01','content-type':'application/json','anthropic-dangerous-direct-browser-access':'true'},body:JSON.stringify({model:'claude-sonnet-5-5',max_tokens:1800,system:PERSONA+'\n\n〈交易系統〉\n'+SYS+'\n\n〈命中準則（回答時不要逐句引出處）〉\n'+ctx,messages:[{role:'user',content:q}]})});const j=await r.json();if(!r.ok)throw new Error(j.error?.message||r.status);h+=`<div class="box"><pre>${esc(j.content.map(b=>b.text||'').join(''))}</pre></div>`}catch(x){h+=`<div class="box warn">Claude 呼叫失敗：${esc(x.message)}（改顯示檢索結果）</div>`}}
else h+='<div class="box warn">未填 API 金鑰：以下是檢索結果，不是 AI 整理。</div>';
h+=ss.map(([s,d])=>`<div class="box"><pre>${esc(d.s)}</pre></div>`).join('');
if(RI){const g={};hits.forEach(([s,r])=>(g[era(r.first_ep)]??=[]).push(r));h+='<div class="box"><div class="h">命中準則（依時期）</div>'+Object.keys(g).sort().map(k=>`<div class="h">${k}</div>`+g[k].sort((a,b)=>a.first_ep-b.first_ep).map(r=>`<div><span class="tag">${r.id} EP${r.first_ep} ｜ ${r.types[0]} ｜ ${r.action}</span><br>${esc(r.trigger)}${r.numbers_raw?'<span class="tag">｜數字：'+esc(r.numbers_raw)+'</span>':''}<details><summary class="tag">原文（核對用）</summary><div class="q">${esc(r.representative_quote)}</div></details></div>`).join('')).join('')+(hits.length?'':'逐字稿／準則庫沒有講到這個。')+'</div>'}
out.innerHTML=h}
document.getElementById('go').onclick=ask;document.getElementById('q').onkeydown=e=>{if(e.key==='Enter')ask()};
</script></body></html>'''
html = tpl.replace('__SYS__', json.dumps(sysmd, ensure_ascii=False))
out = ROOT / 'web/index.html'; out.write_text(html, encoding='utf-8'); print(out, len(html))
