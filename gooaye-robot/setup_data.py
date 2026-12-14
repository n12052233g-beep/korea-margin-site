#!/usr/bin/env python3
"""把你的資料包 zip（gooaye-claude-package.zip）放進正確位置：corpus/、data/rules.json、docs/。
  python3 setup_data.py 路徑/gooaye-claude-package.zip
資料只在你的電腦，不會上傳；corpus/、data/rules.json 已列 .gitignore，不會被 commit。"""
import sys, zipfile, pathlib, shutil
root = pathlib.Path(__file__).resolve().parent
dest = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else root
if len(sys.argv) < 2: sys.exit(__doc__)
n = 0
with zipfile.ZipFile(sys.argv[1]) as z:
    for name in z.namelist():
        if name.endswith('/'): continue
        if name.startswith('corpus/') and name.endswith('.md'): out = dest / name
        elif name == 'RULES.json': out = dest / 'data/rules.json'
        elif name == 'RULES.md': out = dest / 'docs/RULES_index.md'
        elif name == 'README_FOR_MUSE.md': out = dest / 'docs/README_FOR_MUSE.md'
        elif name == 'corpus/MANIFEST.csv': out = dest / name
        else: continue
        out.parent.mkdir(parents=True, exist_ok=True)
        with z.open(name) as s, open(out, 'wb') as d: shutil.copyfileobj(s, d)
        n += 1
print(f'完成：{n} 個檔案 → {dest}')
