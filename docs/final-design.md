# Optional 期末設計

## 12/14 的功能範圍

| 功能 | 需求來源 | Optional 的處理 |
| --- | --- | --- |
| 登入、建立課程、輸入課碼加入 | 期中 R1–R3 | 既有帳號或註冊帳號都可登入。課碼先去前後空白並轉大寫，重複加入只保留一筆。 |
| 發布與編輯公告、留言 | 期中 R4–R5 | 教師管理自己課程的公告。成員可讀公告及發表留言。公告從新到舊，留言從舊到新。 |
| 註冊教師／學生、課程成員名單 | [Agile 註冊](https://github.com/mini-moodle-team/mini-moodle-agile/pull/9) 、[成員名單](https://github.com/mini-moodle-team/mini-moodle-agile/pull/10) | 後端驗證註冊身分與密碼，由課程成員查看名單。 |
| 教師建立作業 | [Agile 作業](https://github.com/mini-moodle-team/mini-moodle-agile/pull/6) | 教師為自己的課程建立作業。標題與截止時間必填，說明可留空。課程成員可查看作業。 |
| 課碼重複時重試 | 期中 R2、[Waterfall 課碼實作](https://github.com/mini-moodle-team/mini-moodle-waterfall/blob/33ea411704de6b8ef4c87d546e15dfe1d42725ff/src/courses/codes.py) | 課碼是兩碼系所代碼加七位數字。課碼生成可以傳入測試用的數字來源與查詢，以固定輸入驗證重試及補零。 |

本次依 Agile `5815cc2`、Waterfall `33ea411` 的 main。Agile 的檔案繳交與 Waterfall 的 STS 草稿另依後續合併進度處理。

## 程式與資料

Flask 接收網頁請求，Jinja2 顯示頁面，SQLite 保存資料。課程屬於一位教師。學生透過 Enrollment 加入。課碼有唯一限制，同一位學生和一門課程的組合也有唯一限制。

課程頁、成員名單與留言共用課程成員檢查。公告與建立作業另外限制為該課程的教師。作業輸入使用台灣時間，儲存為 UTC，畫面顯示台灣時間。

```mermaid
sequenceDiagram
    actor S as 學生
    participant V as 加入課程
    participant C as 課碼檢查
    participant D as SQLite
    S->>V: 送出課碼
    V->>V: 確認已登入且身分是學生
    V->>C: 去除前後空白、轉大寫、驗證格式
    V->>D: 查詢課程
    alt 課碼存在
        V->>D: 建立加入紀錄，重複時保留原紀錄
        V-->>S: 開啟課程頁
    else 課碼無效或找不到課程
        V-->>S: 顯示提示
    end
```

## 12/14 審查狀態

規格、流程圖及本次變更待使用者核對。期中 `requirements.md` 與 `uml/system.md` 的本機修訂保留。本頁新增的功能範圍依使用者本次要求對齊其他兩組進度。測試由 Agent 起草，尚未記入人工測試的對照數據。

## 12/19 作業

[來源與驗收條件](../runs/09-assignments.md)依 Agile 797f562 和 Waterfall 097c394 更新。每份作業和每位學生只保留一筆繳交紀錄。檔案存入 SQLite，下載時檢查課程成員及檔案所有人。只有授課教師能查看全班、評分、修改與刪除。檔案檢查副檔名及大小，上限 10 MiB。

```mermaid
sequenceDiagram
    actor S as 學生
    participant A as Optional
    participant D as SQLite
    actor T as 授課教師
    S->>A: 上傳作業
    A->>A: 檢查選課、截止時間、檔名與大小
    A->>D: 儲存最新檔案及版本，清除舊評分
    T->>A: 查看名單並下載檔案
    A->>A: 確認授課教師
    T->>A: 送出分數、回饋與檔案版本
    alt 學生已重交
        A-->>T: 提示重新下載
    else 版本相同
        A->>D: 儲存成績與回饋
        S->>A: 查看自己的成績
    end
```

## 課程與留言板更新

學生可退選，授課教師可新增學生。留言作者須仍是課程成員才能編輯或刪除留言，授課教師可刪除課內留言。詳見[功能與 35 項測試結果](../runs/14/README.md)。
