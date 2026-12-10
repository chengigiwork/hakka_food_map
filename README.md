# 客庄食光地圖：後端 API 與 AI 美食問答

讓大專院校的客家文化初學者，用「口味」認識苗栗 15 道客家料理。
本資料夾為角色 B（AI 與程式開發）負責的後端程式、API 與 AI 美食問答模組。

**線上網址：** https://hakkaway.pythonanywhere.com

- 後端：Python + Flask（含 GET、POST API），`flask-cors` 開放前端串接
- LLM：**Google Gemini API**（官方 SDK `google-genai`），金鑰由 `.env` 讀取
- 資料：`04_data_clean/` 兩個正式 CSV（UTF-8 with BOM，以 `encoding="utf-8-sig"` 讀取）

## 資料夾結構

```
hakka_food_map/
├─ README.md
├─ PythonAnywhere_部署教學.md   上架步驟（推薦先看這份）
├─ .gitignore
├─ 02_code/
│  ├─ app.py                 後端主程式（API＋AI 問答）
│  ├─ requirements.txt       套件清單
│  ├─ .env.example           環境變數範本（複製成 .env）
│  ├─ test_api.py            7 筆自動測試
│  ├─ wsgi_pythonanywhere.py PythonAnywhere 的 WSGI 設定（複製貼上用）
│  ├─ API_串接說明.md         給前端（角色 C）的 Request／Response 範例
│  └─ 測試指令_7筆.md         curl 測試指令
├─ templates/                 前端 HTML（角色 C，index.html 會顯示在網站首頁 /）
├─ static/                    前端 CSS／JS／圖片（角色 C，網址為 /static/...）
└─ 04_data_clean/
   ├─ 客庄食光地圖_料理資料_v1.csv   15 筆、21 欄位
   └─ 客庄食光地圖_FAQ_v1.csv        30 筆、10 欄位
```

## 上架到 PythonAnywhere（正式使用方式）

照 [`PythonAnywhere_部署教學.md`](PythonAnywhere_部署教學.md) 一步一步做，全程用瀏覽器，電腦不用安裝 Python。

## 在自己電腦上執行（選用，給想在本機測試的組員）

需要 Python 3.11 以上。

```bash
cd 02_code

# 1. 建立虛擬環境（建議）
python -m venv .venv
# Windows：.venv\Scripts\activate
# macOS：  source .venv/bin/activate

# 2. 安裝套件
pip install -r requirements.txt

# 3. 設定金鑰：複製範本後填入 GEMINI_API_KEY
# Windows：copy .env.example .env
# macOS：  cp .env.example .env

# 4. 啟動後端（http://127.0.0.1:5000）
python app.py

# 5. 另開一個終端機跑測試
python test_api.py
```

沒有金鑰也能啟動：程式會自動使用「離線模式」，直接回傳 FAQ 原文，7 筆測試一樣會通過。

## API 一覽

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/` | 網站首頁（templates/index.html；沒有前端檔案時顯示 API 清單） |
| GET | `/foods`（?category= ?q=）、`/foods/<料理編號>`、`/map`（?region=）、`/about` | 前端頁面，模板變數依 C 的設計：`popular_foods`、`foods`、`food`、`categories`、`regions`、`map_locations`、`site_sources`、`nav_items` |
| GET／POST | `/assistant`（?food=料理編號） | 問答頁，表單送出後由後端跑同樣的 5 步驟，結果放在 `messages` |
| GET | `/<頁面>.html` | 其他前端頁面，例如 `/about.html` → templates/about.html |

> 依專題範圍限制「不做趣味測驗」，後端刻意不提供 `/quiz`、`/quiz_result`。
| GET | `/api/health` | 服務狀態與目前模式（ai／offline） |
| GET | `/api/dishes` | 已查證料理清單，支援 `?category=`、`?region=`（苗栗市、公館、銅鑼、獅潭、全苗栗）、`?saltiness=`、`?include_all=true` |
| GET | `/api/dishes/<dish_id>` | 完整 21 欄位＋`similar_dish_name`，找不到回 404 |
| POST | `/api/ask` | AI 美食問答，Body：`{"question": "..."}` |

完整 JSON 範例見 [`02_code/API_串接說明.md`](02_code/API_串接說明.md)。

## AI 美食問答的 5 個步驟（`answer_question()`）

1. **空白輸入**：不呼叫 AI，回傳提示與 3 個範例問題。
2. **規則式敏感字攔截**（`check_sensitive_keywords()`）：比對健康類、店家類關鍵字，命中就回傳固定標語，不呼叫 AI。
3. **受控檢索與回答**：
   - `search_dishes()`：從料理名稱／別名、鄉鎮、分類、鹹淡找相關料理（鹹淡用前綴或包含比對，所以「清淡」也找得到「清淡（甜品）」）。
   - `search_faq()`：用 FAQ 的 `keywords`（以「、」分隔）與 `question` 計分。「味道」「鹹」這種出現在很多題的通用詞只加 1 分，且只命中通用詞的 FAQ 不採用，避免答非所問。
   - `build_context()` 把 FAQ 與料理欄位整理成背景資料，`ask_gemini()` 交給 Gemini，系統指示要求只能根據資料回答、遇到「待確認」不可編造、不提供價格／店名／客語名稱／健康建議。
   - 回傳 `answer`、`source`、`source_url`、`sources` 與 AI 使用標示 `ai_label`。
4. **查無資料**：FAQ 和料理都沒命中（或 AI 判斷資料不足）時，回覆「目前資料庫沒有這個答案」，並從已查證料理隨機推薦 2 道。
5. **API 失敗與離線備案**：`try...except` 接住所有錯誤（沒金鑰、金鑰錯、斷網、逾時、額度用完），自動改用 `offline_answer()` 回傳 FAQ 原文與出處。
   - 逾時預設 10 秒（`GEMINI_TIMEOUT_SECONDS`）。
   - 失敗一次後 60 秒內直接走離線（`OFFLINE_COOLDOWN_SECONDS`），不用每題都等逾時。
   - 現場沒網路可設 `FORCE_OFFLINE=true`，整場離線。

## 自訂函式一覽（口頭報告用）

| 函式 | 作用 |
|---|---|
| `load_data()` | 用 `utf-8-sig` 讀兩個 CSV，料理只留「已查證」，FAQ 留「已查證／待A確認」 |
| `check_sensitive_keywords()` | 健康類、店家類敏感字攔截 |
| `search_dishes()` | 依名稱、鄉鎮、分類、鹹淡找料理 |
| `search_faq()` | 依 keywords 與 question 計分找 FAQ |
| `build_context()` | 組合給 AI 的背景資料 |
| `parse_sources()` | 把多出處的 source／source_url 拆成清單 |
| `ask_gemini()` | 呼叫 Gemini API |
| `offline_answer()` | 離線模式回答 |
| `answer_question()` | 問答主流程（5 步驟） |

## 資料規則

- 料理：只回傳 `status == "已查證"`。
- FAQ：允許 `status in ["已查證", "待A確認"]`（新版 30 筆已全部「已查證」）；若要嚴格只用已查證，把 `app.py` 的 `FAQ_ALLOWED_STATUS` 改成 `["已查證"]` 即可。
- 多出處：`source` 以「；」、`source_url` 以「 ; 」分隔（D04、D09、D12、D14、D15、F08），`parse_sources()` 會按順序配對拆成 `sources` 清單，問答與詳情 API 都回傳這個清單。
- `similar_dish`：D02 菜包 ↔ D10 艾粄、D03 福菜肉片湯 ↔ D13 梅干扣肉，詳情 API 會帶出 `similar_dish_name`。
- D05 客家肚臍餅的部分欄位為「待確認」：AI 被要求回答「資料庫還在確認中」，離線模式也會自動替換成這句話。

## 範圍限制（刻意不做）

不做趣味測驗；不顯示價格、客語名稱、店家評比或具體店名；不做路線規劃與店家定位。

## 資安

- 金鑰只放在 `02_code/.env`，`.gitignore` 已排除 `.env`，程式碼中沒有任何金鑰。
- 繳交或上傳 GitHub 前請確認 `.env` 沒有被加入。
