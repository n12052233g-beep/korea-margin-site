# 謝孟恭機器人（Gooaye 股癌 部位／加減碼／停損 準則助理）

唯一語料：Gooaye EP1–EP720 逐字稿（`corpus/`，EP192 排除、EP721 草稿未採用）。
**範圍只有部位控制、加減碼、停損（含槓桿、水位、避險）**；選股與基本面標準尚未系統性萃取。決策輔助，不是買賣建議。

## 架構（先抓資料 → 架構 → 機器人）
```
corpus/ 逐字稿 ──► data/rules.json（1,956 條，未做語義合併）
                      │
          ┌───────────┴────────────┐
          ▼                        ▼
   SYSTEM.md（整理好的交易系統） bot/（檢索＋Claude 整理；離線也能用）
          ▲                        
          │ 迴圈 A：新集數（learn/ingest.py）   新增／重複／改口／矛盾，引述必須逐字出現
          │ 迴圈 B：市場回測（learn/backtest.py） 事件研究＋前後期穩定性 → data/validation.json（只貼標籤）
```
| 檔案 | 用途 |
|---|---|
| `SYSTEM.md` | 交易系統本體（無逐句出處；隱藏 `<!--R-xxxx-->` 供核對） |
| `bot/gooaye_bot.py` | 互動／單次問答；`ANTHROPIC_API_KEY` 有就用 Claude 整理，沒有就離線輸出對應段落與命中準則 |
| `bot/build_prompt.py` → `dist/gooaye_robot_prompt.md` | 可直接貼進 Claude Project 的機器人提示（不需要 API） |
| `web/server.py` + `web/app.html` | **本機網頁服務**：`./run_web.sh`（Windows `run_web.bat`）→ http://localhost:8000；自動讀 `data/rules.json`，金鑰用環境變數。步驟見 `docs/LOCAL_SETUP.md`；`setup_data.py` 一行把 zip 放到正確位置 |
| `web/build_web.py` → `web/index.html` | 單檔網頁版，本機雙擊開啟；可載入自己的 `data/rules.json` 看命中準則與原文，可選填自己的 API 金鑰讓 Claude 整理（金鑰只留在分頁）。改了 SYSTEM.md 後重跑 build_web.py |
| `learn/trace.py` | 要核對時才用：`trace.py R-1446`、`--ep 720 停損`、`--check` |
| `learn/ingest.py` | 新集數更新（見檔頭與 `learn/EXTRACTION_SPEC.md`） |
| `learn/backtest.py` | 市場結果回測（需自備價格 CSV） |

## 日常
- 問問題：`python3 bot/gooaye_bot.py`（`/src R-1446` 看原文、`/ep 720 停損` 搜逐字稿、`/own` 切換是否只看他自己的話）
- 新一集：把逐字稿丟給 Claude → `ingest.py prepare` → Claude 萃取 → `ingest.py apply`（試跑）→ 看 `learn/queue/epNNN.review.md` → `--write`，再更新 `SYSTEM.md`
- 回測：`backtest.py run --prices 加權指數.csv --vix vix.csv --split 2020-01-01`

## 限制（務必知道）
- 準則庫沒做語義合併：同一意思會有多條；「多次重複」只指同分組內，不代表只講過一次。
- 「改口／矛盾」判定靠字面相似度＋「以前／現在」等字眼，只是提示，一律進人工 review。
- 回測只能測可機械化的訊號；本環境無法下載行情，`selftest` 用的是合成資料，只驗證程式。
- 逐字稿為節目方／來源站著作，僅供個人學習；**不要公開散布 `corpus/`、`data/rules.json`**（已列 `.gitignore`）。
- 機器人不是謝孟恭本人，不模仿口吻冒充；不宣稱勝率或複製績效。
