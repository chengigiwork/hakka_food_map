# 客庄食光地圖 API 串接說明（給角色 C：前端）

- 後端網址：上架後為 `https://USERNAME.pythonanywhere.com`（USERNAME 由 B 提供）；本機測試為 `http://127.0.0.1:5000`
- 下方範例都寫 `http://127.0.0.1:5000`，串接時建議在前端放一個變數 `const API_BASE = "https://USERNAME.pythonanywhere.com";` 統一替換
- 所有回應都是 JSON（UTF-8，中文不會被轉成 `\uXXXX`）
- 已開啟 CORS，前端用 Live Server（例如 `http://127.0.0.1:5500`）直接 `fetch` 即可
- 網站刻意不提供：價格、客語名稱、店家評比、具體店名、路線規劃、趣味測驗

| 方法 | 路徑 | 用途 | 前端位置 |
|---|---|---|---|
| GET | `/api/health` | 確認後端與 AI 模式 | 展示前自我檢查 |
| GET | `/api/dishes` | 料理清單（可篩選） | 料理圖鑑卡片牆、地圖點鄉鎮 |
| GET | `/api/dishes/<dish_id>` | 單一料理完整資料 | 點卡片後的詳情視窗 |
| POST | `/api/ask` | AI 美食問答 | 右下角浮動按鈕的聊天框 |

---

## 1. `GET /api/dishes`：料理清單

只回傳 `status == "已查證"` 的料理，欄位為卡片牆需要的 10 個欄位。

**查詢參數（都可省略，可同時使用）**

| 參數 | 範例 | 說明 |
|---|---|---|
| `category` | `小吃` | 完全相符。目前有：小吃、米食點心、湯品、在地特產料理、糕餅、甜點飲品、主食、菜餚 |
| `region` | `公館` | 完全相符。可用：苗栗市、公館、銅鑼、獅潭、全苗栗 |
| `include_all` | `true` | 搭配 `region`：一併列出「全苗栗」料理（地圖點鄉鎮時若想顯示更多可用） |
| `saltiness` | `清淡` | 前綴／包含比對，`清淡` 也會找到 `清淡（甜品）`。可用：清淡、適中、偏鹹 |

**Request**

```js
// 地圖點「公館」
const res = await fetch("http://127.0.0.1:5000/api/dishes?region=" + encodeURIComponent("公館"));
const data = await res.json();
```

**Response 200**

```json
{
  "count": 1,
  "filters": { "category": "", "region": "公館", "saltiness": "", "include_all": false },
  "dishes": [
    {
      "id": "D03",
      "name": "福菜肉片湯",
      "alias": "覆菜湯",
      "category": "湯品",
      "region": "公館",
      "taste": "微酸帶鹹，湯頭清爽",
      "saltiness": "適中",
      "texture": "福菜脆、肉片嫩",
      "image": "D03.jpg",
      "image_credit": "待補"
    }
  ]
}
```

> `image` 只是檔名，圖片路徑由前端自己組（例如 `images/D03.jpg`）。`count` 為 0 時請顯示「這個條件目前沒有料理」。

---

## 2. `GET /api/dishes/<dish_id>`：單一料理詳情

回傳完整 21 欄位（原始值），外加 `similar_dish_name`（沒有相似料理時是空字串）與 `sources`（拆好的出處清單）。`dish_id` 大小寫皆可（`d02` 也行）。

**Request**

```js
const res = await fetch("http://127.0.0.1:5000/api/dishes/D02");
if (res.status === 404) { /* 顯示找不到 */ }
const dish = await res.json();
```

**Response 200**

```json
{
  "id": "D02",
  "name": "菜包",
  "alias": "豬籠粄",
  "category": "米食點心",
  "region": "苗栗市",
  "taste": "外皮軟Q、內餡蘿蔔絲鹹香",
  "saltiness": "適中",
  "texture": "軟Q",
  "seasoning": "油蔥、蝦米",
  "ingredients": "糯米、蘿蔔絲、豬肉、蝦米、香菇",
  "how_to_eat": "蒸熱後直接吃",
  "where_to_eat": "苗栗市",
  "story": "客家人逢年過節會做各種粄，清明節會做豬籠粄和艾草粄；苗栗市曾舉辦粄仔節，有豬籠粄比賽。",
  "similar_dish": "D10",
  "difference": "艾粄外皮加入艾草呈青綠色，菜包外皮多為白色",
  "image": "D02.jpg",
  "image_credit": "待補",
  "source": "遠見雜誌｜客家美食節吃遍粄仔，感受好客風情（2013）",
  "source_url": "https://www.gvm.com.tw/article/17573",
  "accessed_date": "2026-12-09",
  "status": "已查證",
  "similar_dish_name": "艾粄",
  "sources": [
    { "source": "遠見雜誌｜客家美食節吃遍粄仔，感受好客風情（2013）", "source_url": "https://www.gvm.com.tw/article/17573" }
  ]
}
```

> **多出處料理**（D04、D09、D12、D14、D15）的原始 `source`／`source_url` 是用「；」和「 ; 」串在一起的長字串，**請不要直接拿 `source_url` 當連結**，改用 `sources` 陣列逐筆顯示。例如 D04：
>
> ```json
> "sources": [
>   { "source": "苗栗縣政府《食在好客》", "source_url": "http://miaolitravel.net/Att/files/10003415.pdf" },
>   { "source": "銅鑼鄉公所｜錦香餅舖", "source_url": "https://www.tongluo.gov.tw/News_Content.aspx?n=7289&s=131041" }
> ]
> ```

**Response 404**

```json
{ "error": "not_found", "message": "找不到料理 D99" }
```

> 有相似料理的組合：D02 菜包 ↔ D10 艾粄、D03 福菜肉片湯 ↔ D13 梅干扣肉。詳情頁可顯示「容易搞混：艾粄」＋ `difference`。
> D05 客家肚臍餅的 `texture`、`seasoning`、`ingredients` 目前是「待確認」，建議前端遇到「待確認」顯示為「資料查證中」。

---

## 3. `POST /api/ask`：AI 美食問答

**Request**

```js
const res = await fetch("http://127.0.0.1:5000/api/ask", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ question: "水晶餃是什麼味道？" })
});
const data = await res.json();
```

```json
{ "question": "水晶餃是什麼味道？" }
```

HTTP 狀態碼一律是 200，**請用 `status` 欄位判斷要怎麼顯示**：

| `status` | 情況 | 會有的欄位 | 前端建議顯示 |
|---|---|---|---|
| `empty` | 空白輸入（步驟 1） | `answer`、`examples` | 顯示提示＋範例問題按鈕（點了直接送出） |
| `blocked` | 敏感字（步驟 2） | `answer`、`category`（`health`／`store`） | 顯示標語，可用提醒色 |
| `ok` | 有找到答案（步驟 3 或步驟 5） | `answer`、`mode`、`source`、`source_url`、`sources`、`ai_label` | 回答＋出處連結＋AI 使用標示 |
| `no_data` | 查無資料（步驟 4） | `answer`、`recommendations` | 顯示文字＋1～2 張推薦料理小卡 |

所有回應都有 `ai_used`（true／false）。`mode` 為 `ai` 表示由 Gemini 整理；`offline` 表示 AI 連不上，改為資料庫原文。

### 3-1. 正常回答（AI 模式）

```json
{
  "status": "ok",
  "mode": "ai",
  "answer": "水晶餃外皮Q彈，內餡是鹹香的豬肉，還帶有油蔥香氣；口味描述整理自網路評論，僅供參考。",
  "source": "客家文化資產數位網｜巷弄飄香，苗栗市客家美食GO!",
  "source_url": "https://hch.hakka.gov.tw/reportdetail.asp?MenuID=8&SubID=26&ArID=1446&pageNums=2",
  "sources": [
    {
      "source": "客家文化資產數位網｜巷弄飄香，苗栗市客家美食GO!",
      "source_url": "https://hch.hakka.gov.tw/reportdetail.asp?MenuID=8&SubID=26&ArID=1446&pageNums=2"
    }
  ],
  "ai_used": true,
  "ai_label": "本回答由 AI（Google Gemini：gemini-3.5-flash-lite）依本站資料庫整理生成，僅供參考",
  "matched": { "match_type": "name", "faq_ids": ["F01", "F02"], "dish_ids": ["D01"] }
}
```

> `answer` 文字由 AI 生成，每次措辭可能略有不同。`sources` 可能有多筆（已拆好多出處），建議全部列出；`source`／`source_url` 只是 `sources` 的第一筆。

### 3-2. 正常回答（離線模式：AI 失敗自動切換）

```json
{
  "status": "ok",
  "mode": "offline",
  "answer": "口味偏鹹、帶點甘味，肉質軟爛，適合配白飯。（口味描述整理自網路評論，僅供參考）",
  "source": "元氣網（聯合報）｜梅乾三弄 香醇下飯",
  "source_url": "https://health.udn.com/health/story/6036/9076958",
  "sources": [
    { "source": "元氣網（聯合報）｜梅乾三弄 香醇下飯", "source_url": "https://health.udn.com/health/story/6036/9076958" }
  ],
  "ai_used": false,
  "ai_label": "目前為離線模式：以下為資料庫原文，未使用 AI 生成",
  "offline_reason": "ConnectionError",
  "matched": { "match_type": "name", "faq_ids": ["F25", "F26"], "dish_ids": ["D13"] }
}
```

> 前端不需要為離線模式另外寫程式：格式和 AI 模式一樣，只要把 `ai_label` 顯示出來即可。

### 3-3. 空白輸入

```json
{
  "status": "empty",
  "answer": "請輸入你想問的客家料理問題，例如：",
  "examples": ["水晶餃是什麼味道？", "梅干扣肉會很鹹嗎？", "公館有什麼特色美食？"],
  "ai_used": false
}
```

### 3-4. 敏感字攔截

```json
{
  "status": "blocked",
  "category": "health",
  "answer": "這個問題和健康有關，本網站無法提供建議。各店家的料理成分可能不同，請直接詢問店家；如有過敏或健康狀況，請諮詢醫師或營養師。",
  "ai_used": false
}
```

```json
{
  "status": "blocked",
  "category": "store",
  "answer": "本網站不評比店家，店家資訊也可能變動，請查詢店家的最新公告或直接聯絡店家。",
  "ai_used": false
}
```

### 3-5. 查無資料

```json
{
  "status": "no_data",
  "answer": "目前資料庫沒有這個答案，不如先認識這幾道料理：",
  "recommendations": [
    { "id": "D09", "name": "熝湯粢", "region": "全苗栗", "taste": "甜，帶薑與黑糖香氣" },
    { "id": "D06", "name": "仙草", "region": "獅潭", "taste": "微甘、帶草本香氣" }
  ],
  "ai_used": false
}
```

> 推薦是隨機挑選，每次可能不同。點推薦小卡可直接打開 `GET /api/dishes/<id>` 詳情。

### 前端顯示範例（參考）

```js
function renderAnswer(data) {
  switch (data.status) {
    case "empty":   return showTip(data.answer, data.examples);
    case "blocked": return showWarning(data.answer);
    case "no_data": return showNoData(data.answer, data.recommendations);
    case "ok":      return showReply(data.answer, data.sources, data.ai_label);
  }
}
```

---

## 4. `GET /api/health`：服務狀態

```json
{ "status": "ok", "mode": "ai", "model": "gemini-3.5-flash-lite", "dish_count": 15, "faq_count": 30 }
```

`mode` 可能是 `ai`、`offline (no GEMINI_API_KEY)`、`offline (FORCE_OFFLINE)`、`offline (cooldown after AI failure)`。
