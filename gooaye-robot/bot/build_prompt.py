#!/usr/bin/env python3
"""產生可直接貼進 Claude（Project 的 Custom instructions 或對話開頭）的機器人提示：dist/gooaye_robot_prompt.md"""
import re, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gooaye_bot as g
out = pathlib.Path(g.ROOT / 'dist'); out.mkdir(exist_ok=True)
txt = g.PERSONA + '\n\n〈交易系統〉\n' + g.SYS_CLEAN + '\n\n（要核對出處／原文時，請使用者上傳 data/rules.json 或在本機跑 learn/trace.py；沒有原文時只能說「需要核對原文」，不要憑記憶引述。）\n'
(out / 'gooaye_robot_prompt.md').write_text(txt, encoding='utf-8'); print(out / 'gooaye_robot_prompt.md', len(txt), '字')
