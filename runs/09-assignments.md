# 作業功能

使用者要求（2026-12-19）

> 那就開始做吧 先把optional的功能補齊 跟agile和waterfall對齊 記得先建立副本 需要我審查的部分再跟我說

來源：[Agile stories](https://github.com/mini-moodle-team/mini-moodle-agile/blob/797f56251bd65440d123bb12bc62ba821797fa4d/docs/user_stories.md)、[Waterfall 作業頁](https://github.com/mini-moodle-team/mini-moodle-waterfall/blob/097c394882be13a3fa3b2016e1f1f87e2574506f/src/assignments/views.py)。Waterfall 目前只有作業頁的說明，操作規則沿用 Agile。Agile 的批改規則仍待該組 PO 確認。

原始 12 項測試通過。計畫先寫獨立的 Agent 測試，再實作並重跑全部測試。只操作副本的 agent/assignment-flow 分支。

| 情境 | 預期結果 |
| --- | --- |
| 已選課學生在截止前繳交 | PDF、DOCX、ZIP、TXT 不超過 10 MB，可下載自己的檔案 |
| 未選課、逾期或檔案不符 | 拒絕繳交，保留原有檔案與成績 |
| 教師查看繳交狀況 | 顯示名單與時間，可下載及批改，未繳交者無法評分 |
| 教師評分 | 0 到 100 整數，回饋可留空，學生只能看自己的結果 |
| 重交 | 只保留最新檔，原成績及回饋清除，回到待批改 |
| 修改 | 只限授課教師。保留繳交與成績，延長期限後可繼續繳交 |
| 刪除 | 只限授課教師。確認後一併刪除作業、檔案、成績及回饋 |

## 審查與結果

收到規格及開發計畫後，使用者回覆「做啊」，同意繼續實作。程式變更、合併和發布尚未核准。

原有 12 項測試通過。新增 7 項測試，實作前因 404、413 等原因失敗，見 [Red](09-red.txt)。實作後原測試內容保持不變，19 項通過。之後加入註冊、選課、重交與批改的整合測試，共 20 項通過，見 [Green](09-green.txt)。測試由 Agent 撰寫。未新增依賴，未計時。

檔案與成績存入同一筆 SQLite 資料，避免重交時只更新其中一項。授課教師開啟批改頁後若學生又重交，舊表單會提示教師重新下載。