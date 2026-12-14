# 在自己電腦跑「謝孟恭機器人」網頁版

需要：Python 3.9 以上、Git。**不需要安裝任何套件。**

## 1. 取得程式
```
git clone https://github.com/n12052233g-beep/korea-margin-site.git
cd korea-margin-site
git checkout claude/trusting-galileo-9jwyhs
cd gooaye-robot
```
## 2. 放入資料（只在你的電腦，不會被 commit）
```
python3 setup_data.py 你的路徑/gooaye-claude-package.zip
```
會把逐字稿放進 `corpus/`、準則庫放進 `data/rules.json`。（Windows 用 `python` 取代 `python3`）

## 3.（可選）讓 Claude 整理答案
沒有金鑰也能用，只是顯示「系統對應段落＋命中準則」，不是 AI 整理。
- Mac/Linux：`export ANTHROPIC_API_KEY=sk-ant-你的金鑰`
- Windows：`set ANTHROPIC_API_KEY=sk-ant-你的金鑰`

金鑰只放在你本機的環境變數，由本機程式直接送到 Anthropic，不經過任何其他伺服器。

## 4. 啟動
- Mac/Linux：`./run_web.sh`　　Windows：雙擊 `run_web.bat`
- 會自動開瀏覽器；沒開就手動輸入畫面上印出的網址（預設 **http://localhost:8765**，被占用會自動換下一個）

只綁 `127.0.0.1`，同一個網路的其他人連不到。換 port：`PORT=9000 ./run_web.sh；Windows：set PORT=9000 後再 run_web.bat`。

## 常見問題
- 頁面右上顯示「準則 0 條」→ 步驟 2 沒做，或 `data/rules.json` 不在 `gooaye-robot/data/`。
- 想看原文／出處 → 每條命中準則底下點「原文（核對用）」。
- 想更新交易系統 → 改 `SYSTEM.md` 後重啟即可（網頁版每次啟動重新讀取）。
- 不要把 `corpus/`、`data/rules.json` 推上公開 repo（逐字稿著作權屬節目方）。
