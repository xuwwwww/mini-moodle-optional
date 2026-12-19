# 修改與刪除作業

使用者看過上一輪規格、設計與變更後回覆「看起來沒問題 繼續」。本輪由 Codex 執行，重構結果待人工審查。沒有提交或合併。

## 重構

作業頁的 assignment_pages 同時處理繳交、批改、修改與刪除（Long Function）。建立與修改作業重複解析截止時間（Duplicated Code）。檔案大小的上限用 LIMIT 設定，頁面和錯誤訊息卻各自寫死 10 MB（Magic Number）。

本次採用 Extract Function 與 Move Function。將 edit、delete 從巢狀函式移到 assignment_management.py，保留原網址、權限與資料處理。完整差異見 [diff](refactor.diff)。[重構前](before.txt)及[重構後](after.txt)同一批 20 項測試都通過。人工重構尚未進行。

## Agent 測試

比較範圍是 assignment_management.py，涵蓋修改與刪除作業。兩輪使用同一份程式。重構前的作業模組還包含繳交與批改，因此不直接拿來比較。

| 測試 | 行覆蓋 | 分支覆蓋 | Mutation Score |
| --- | --- | --- | --- |
| 原有 20 項 | 27/30 | 9/10 | 59/90（65.6%） |
| 新增 4 項後 | 30/30 | 10/10 | 69/90（76.7%） |

新增測試涵蓋空白標題、錯誤日期、保留已過的期限、確認刪除、未登入及檔案不存在。[24 項測試](final.txt)全數通過。仍有 21 個變異未被測試抓到。例如 edit 的第 11 個變異改掉 title 缺值時的預設值。測試送過空白標題，但沒有測完全省略 title 的情況。

before、after、final 的 JSON 是 coverage.py 原始結果。initial.json 和 improved.json 記錄 mutmut 的退出碼，1 表示測試抓到變異，0 表示沒有抓到。[未抓到的變異](survivors.txt)。人工測試未提供，不能據此比較人與 AI。

初次執行時 mutmut 讀不到 pytest 的 _nodeid，改用 pytest 8.3.5 後完成。第二輪暫存目錄在匯出前清空，另用相同程式與測試重跑保存結果。

## 重跑

在 WSL 的獨立目錄複製 optional_app、tests、setup.cfg。使用 Python 3.10，執行以下指令。第一輪使用新增 test_management_agent.py 前的測試集。兩輪分別使用乾淨目錄。

```sh
python3 -m venv env
. env/bin/activate
pip install Flask==3.1.3 coverage==7.16.2 mutmut==3.3.1 pytest==8.3.5
coverage run --branch -m unittest discover -s tests -v
coverage report -m optional_app/assignment_management.py
mutmut run --max-children 4
mutmut results
```
