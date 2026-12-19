# 修改與刪除作業

使用者回覆「由我跟AI一起做的」，並要求繼續驗證。[新增的 4 項測試](../../tests/test_assignment_changes.py)與[截止時間重構](../11/deadline.diff)記為共同完成。本輪將共同撰寫的測試併入 AI 組，沒有獨立人工組。

同一版程式使用相同的 78 個變異。兩次執行只差 test_assignment_changes.py。測量範圍是 optional_app/assignment_management.py，沒有包含移到 assignments.py 的時間轉換函式。

| 測試 | 行覆蓋 | 分支覆蓋 | Mutation Score | 未抓到 |
| --- | --- | --- | --- | --- |
| [24 項](24/tests.txt) | 27/27 | 10/10 | 58/78（74.4%） | 20 |
| [28 項](28/tests.txt) | 27/27 | 10/10 | 65/78（83.3%） | 13 |

兩組測試全部通過。新增的測試多抓到 7 個變異，分別是 edit 的 6、8、11、19、21、31、47。以第 31 個為例，程式把 due < now() 改成 due <= now()。當台灣時間剛好是 08:00:00，教師把新期限設為 08:00，修改後的程式會誤擋。原本的測試沒發現，新增的 test_deadline_at_current_minute 有抓到。

上一輪重構前有 90 個變異，本輪重新量測 24 項作為基準。兩輪分母不同。

## 重跑

在副本根目錄執行 `wsl.exe -- bash runs/12/check.sh`。版本見 packages.txt。兩組目錄各自保存測試、覆蓋率、變異結果及檔案雜湊。腳本會比對 mutmut 產生的程式，確認內容完全相同後寫入 mutants.sha256。
