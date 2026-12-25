# 課程與留言板

學生退選後保留留言和繳交紀錄，原課程頁及留言操作會拒絕存取
授課教師可用學生帳號加入成員，重複加入不會多一筆
課程成員能編輯或刪除自己的留言，授課教師可刪除其他人的留言，不能改寫內容

參考 Waterfall [課程](https://github.com/mini-moodle-team/mini-moodle-waterfall/pull/24)及[留言板](https://github.com/mini-moodle-team/mini-moodle-waterfall/pull/23)

## 測試結果

新增 7 項課程及留言測試，實作前有 6 項失敗，另 1 項原本就回傳 404
實作後 35 項全數通過

兩組都包含這 7 項，只有 35 項那組加入了共同撰寫的 test_assignment_changes.py
測量範圍為 assignment_management.py 的修改及刪除作業

| 測試總數 | 行覆蓋 | 分支覆蓋 | Mutation Score |
|---|---|---|---|
| 31 | 27/27 | 10/10 | 58/78（74.4%） |
| 35 | 27/27 | 10/10 | 65/78（83.3%） |

在專案根目錄執行 wsl.exe -e bash runs/14/check.sh 可重跑比較
runs/12 為更新前 24 與 28 項的歷史紀錄

## 退選後的留言權限

```mermaid
sequenceDiagram
    actor S as 學生
    participant C as 課程
    participant B as 留言板
    S->>C: 退選
    C->>C: 移除選課紀錄，保留留言與作業
    S->>B: 修改或刪除原留言
    B->>C: 檢查課程成員資格
    C-->>B: 已退選
    B-->>S: 403，保留原留言
```
