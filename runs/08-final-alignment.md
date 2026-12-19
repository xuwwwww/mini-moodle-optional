# 12/14 Optional 功能對齊

使用者指示：「optional的部分就對齊agile以及waterfall組別的進度 做到一樣的功能」。

1. 查 Agile 與 Waterfall 的 main，並對照 Optional 本機需求。Agile 已合併註冊、課程成員和建立作業，Waterfall 已合併課碼產生。
2. 先寫測試。初次執行時還沒有 `optional_app`，測試因缺少程式而無法載入。
3. 實作瀏覽器流程和 SQLite 儲存。課碼利用固定數字測試重試。前後空白、大小寫和加入紀錄唯一性沿用 Optional 本機規格。
4. 對照來源調整作業的時間規則，保留本機既有的期中紀錄。執行 `python -m unittest discover -s tests -v`，12 項通過。測試程式放在 `tests/test_app.py`。

人工審查待完成。話題為課堂專案，耗時未另外計時。
