---
description: 探探里山永續基地互動手冊與繪本展示專案規範與「更新手冊目錄並發佈」自動化指令定義
---

# 專案規則與自動化發佈指令

## 1. 檔案安全保護原則
- **嚴禁刪除原始圖片**：在任何情況下，皆**不得刪除、移除或清理** `books/` 資料夾內的任何圖片檔案（`.jpg`、`.jpeg`、`.png`、`.webp`）與 `meta.json` 設定檔。禁止執行 `git clean`、`git reset --hard` 或任何刪除檔案的腳本／終端機指令。

## 2. 「更新手冊目錄並發佈」專屬指令
當使用者對你說 **「更新手冊目錄並發佈」** 時，請讀取並遵循 [.agents/skills/publish-catalog/SKILL.md](./.agents/skills/publish-catalog/SKILL.md) 工作流，在專案根目錄終端機依序執行以下安全同步與發佈指令：

1. `git pull --rebase --autostash`（先同步網頁雲端管理後台寫回 GitHub 的最新 `meta.json` 與書冊變更）
2. `python build_catalog.py`
3. `git add .`
4. `git commit -m "自動更新里山翻頁手冊目錄"`
5. `git push`

執行過程中若任一步驟失敗（例如網路未連線或無變更可提交），請立即停在該步驟並清楚向使用者說明狀態，切勿執行上述安全指令以外的檔案更動或刪除動作。
