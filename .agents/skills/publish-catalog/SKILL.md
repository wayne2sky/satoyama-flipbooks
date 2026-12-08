---
name: publish-catalog
description: >-
  當使用者說「更新手冊目錄並發佈」（或要求更新里山翻頁手冊目錄並推送至 GitHub）時啟用此工作流技能。
  依序安全執行 git pull、build_catalog.py、git add、git commit 與 git push，雙向同步網頁雲端後台設定且嚴禁刪除 books/ 內的任何原始圖片。
---

# 更新手冊目錄並發佈（雙向雲端同步發佈工作流）

當使用者發出指令 **「更新手冊目錄並發佈」** 時，請嚴格依照下列步驟與安全規範執行。

## 安全守則（最高優先）

1. **嚴禁刪除任何圖片或資料**：絕對不可對 `books/` 資料夾及其子資料夾執行任何刪除、清空或重設指令（例如 `rm`、`del`、`Remove-Item`、`git clean`、`git reset --hard`）。使用者原本放在 `books/` 內的 JPG、PNG、WebP 圖片與 `meta.json` 必須完整保留。
2. **僅限執行指定安全指令**：除下列標準步驟外，不得擅自修改程式碼或執行其他破壞性操作。

## 執行步驟

請在專案根目錄的終端機中，**依序**執行以下指令（在 Windows PowerShell 5.1 環境下請分步執行，勿使用 `&&`）：

1. **先拉取網頁雲端管理後台的最新變更**（確保網頁後台修改的 `meta.json` 或新上傳作品先同步回本機）：
   ```powershell
   git pull --rebase --autostash
   ```
   *(註：此步驟需要網路存取 GitHub，若於沙盒受阻請以 `BypassSandbox: true` 執行。)*

2. **建置與壓縮轉檔並更新 `books.json`**：
   ```powershell
   python build_catalog.py
   ```

3. **將更新後的檔案加入 Git 暫存區**：
   ```powershell
   git add .
   ```

4. **建立版本提交紀錄**：
   ```powershell
   git commit -m "自動更新里山翻頁手冊目錄"
   ```
   *(註：若終端機回報 `nothing to commit, working tree clean` 表示目前無新增或異動內容，請直接告知使用者目錄已是最新狀態。)*

5. **推送至遠端 GitHub 儲存庫**：
   ```powershell
   git push
   ```
   *(註：若於沙盒環境受阻，請以 `BypassSandbox: true` 執行此步驟。)*

## 完成回報

執行完畢後，向使用者簡要回報：
- `build_catalog.py` 掃描收錄的書冊數量與新轉檔／跳過張數。
- Git 提交與推送至遠端儲存庫的結果。
