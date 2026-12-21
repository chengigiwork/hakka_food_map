# -*- coding: utf-8 -*-
"""
客庄食光地圖：後端 API 與 AI 美食問答模組
==========================================
負責人：B（AI 與程式開發）

使用的 LLM API：Google Gemini API（官方 SDK：google-genai）
    - 金鑰從 .env 的 GEMINI_API_KEY 讀取（python-dotenv），程式碼內不寫死任何金鑰。
    - 模型名稱從 .env 的 GEMINI_MODEL 讀取，預設為 "gemini-3.5-flash-lite"
      （新申請的金鑰可用的輕量 Flash 模型）。

API 一覽：
    GET  /api/health              服務狀態（目前是 AI 模式還是離線模式）
    GET  /api/dishes              已查證料理清單，可用 ?category= 、?region= 、?saltiness= 篩選
    GET  /api/dishes/<dish_id>    單一料理完整 21 欄位＋相似料理名稱，找不到回 404
    POST /api/ask                 AI 美食問答（嚴格依 5 步驟執行）

資料來源（UTF-8 with BOM，一律用 encoding="utf-8-sig" 讀取）：
    04_data_clean/客庄食光地圖_料理資料_v1.csv   29 筆、21 欄位
    04_data_clean/客庄食光地圖_FAQ_v1.csv        58 筆、10 欄位

專案範圍限制（本程式刻意不做）：
    不做趣味測驗；不提供價格、客語名稱、店家評比或具體店名；不做路線規劃與店家定位。
"""

import csv
import os
import random
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request
from flask_cors import CORS

# Gemini SDK 用「可失敗」的方式匯入：就算新環境沒裝好套件，網站仍可用離線模式展示
try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:  # pragma: no cover
    genai = None
    genai_types = None


# ---------------------------------------------------------------------------
# 基本設定
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent            # 02_code/
PROJECT_DIR = BASE_DIR.parent                         # 專案根目錄
DATA_DIR = PROJECT_DIR / "04_data_clean"              # 正式資料目錄
TEMPLATE_DIR = PROJECT_DIR / "templates"              # 前端 HTML（角色 C）
STATIC_DIR = PROJECT_DIR / "static"                   # 前端 CSS／JS／圖片（角色 C）

DISH_CSV = DATA_DIR / "客庄食光地圖_料理資料_v1.csv"
FAQ_CSV = DATA_DIR / "客庄食光地圖_FAQ_v1.csv"

# 讀取 .env（優先找 02_code/.env，找不到再找專案根目錄的 .env）
load_dotenv(BASE_DIR / ".env")
load_dotenv(PROJECT_DIR / ".env")

def _clean_api_key(raw):
    """
    檢查 .env 讀到的金鑰是否像一把真的金鑰；不像就當作「沒有金鑰」（直接走離線模式）。
    - 範本裡的佔位文字（例如「請填入你的金鑰」、your_gemini_api_key_here）不算金鑰。
    - 真正的 Gemini 金鑰只會有英文、數字、底線、減號與句點（新金鑰以「AQ.」開頭）；含中文或空白一定是填錯，
      若硬送出去會在 HTTP 標頭編碼時出錯（UnicodeEncodeError）。
    """
    key = (raw or "").strip().strip('"').strip("'")
    placeholders = {"your_gemini_api_key_here", "your_api_key", "請填入你的金鑰"}
    if not key or key.lower() in placeholders:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{10,}", key):
        return ""
    return key


GEMINI_API_KEY = _clean_api_key(os.getenv("GEMINI_API_KEY", ""))
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
# 呼叫 Gemini 的逾時秒數：設短一點，現場網路不穩時才能很快切到離線模式
GEMINI_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "10"))
# 強制離線模式（展示現場沒網路時，把 .env 改成 true 即可）
FORCE_OFFLINE = os.getenv("FORCE_OFFLINE", "false").strip().lower() == "true"
# AI 失敗後，接下來幾秒內直接走離線模式，不再浪費時間等待逾時
OFFLINE_COOLDOWN_SECONDS = int(os.getenv("OFFLINE_COOLDOWN_SECONDS", "60"))

# 料理資料的 21 個欄位（固定順序，詳情 API 照這個順序回傳）
DISH_FIELDS = [
    "id", "name", "alias", "category", "region", "taste", "saltiness", "texture",
    "seasoning", "ingredients", "how_to_eat", "where_to_eat", "story",
    "similar_dish", "difference", "image", "image_credit", "source", "source_url",
    "accessed_date", "status",
]
# 卡片牆只需要的欄位（清單 API 用，減少傳輸量）
CARD_FIELDS = ["id", "name", "alias", "category", "region", "taste",
               "saltiness", "texture", "image", "image_credit"]

DISH_ALLOWED_STATUS = ["已查證"]
FAQ_ALLOWED_STATUS = ["已查證", "待A確認"]   # v1 新版已全部「已查證」；保留待A確認以免日後新增題目時抓不到
PENDING_MARK = "待確認"                       # 資料尚未確認的欄位值
ALL_MIAOLI = "全苗栗"

# 空白輸入時給使用者的範例問題
EXAMPLE_QUESTIONS = ["水晶餃是什麼味道？", "梅干扣肉會很鹹嗎？", "公館有什麼特色美食？"]

# 規則式敏感字（步驟 2）：比對到就直接回傳標語，不呼叫 AI
HEALTH_KEYWORDS = ["過敏", "花生", "麩質", "素食", "全素", "糖尿病", "血糖", "高血壓",
                   "懷孕", "孕婦", "熱量", "減肥", "腸胃", "拉肚子", "藥"]
STORE_KEYWORDS = ["哪家最好吃", "推薦哪家", "營業時間", "還有開嗎", "地址", "電話",
                  "價格", "多少錢"]
HEALTH_MESSAGE = ("這個問題和健康有關，本網站無法提供建議。各店家的料理成分可能不同，"
                  "請直接詢問店家；如有過敏或健康狀況，請諮詢醫師或營養師。")
# 店家排名問法：「哪家／哪間」和「最好吃／比較好吃／推薦」中間夾了料理名稱也要攔下，
# 例如「哪家粄條最好吃」「哪一間薑絲炒大腸比較好吃」「粄條推薦哪間店」
STORE_PATTERNS = [
    r"哪(一)?(家|間)[^？?。！!，,]{0,12}(最|比較|較)?(好吃|推薦|道地|有名|厲害|划算)",
    r"推薦[^？?。！!，,]{0,6}哪(一)?(家|間)",
    r"(最|比較)?(好吃|有名|道地)[^？?。！!，,]{0,4}(是)?哪(一)?(家|間)",
]
STORE_MESSAGE = "本網站不評比店家，店家資訊也可能變動，請查詢店家的最新公告或直接聯絡店家。"

NO_DATA_MESSAGE = "目前資料庫沒有這個答案"

# 不提供給 AI 當背景資料的欄位（圖片、審核狀態等與回答無關）
CONTEXT_SKIP_FIELDS = {"image", "image_credit", "status", "accessed_date", "source_url"}

SYSTEM_INSTRUCTION = """你是「客庄食光地圖」網站的美食小幫手，對象是剛認識客家文化的大專學生。
請嚴格遵守：
1. 只能根據使用者訊息中【資料庫內容】回答，不可加入資料庫以外的知識、數字或推測。
2. 欄位值為「待確認」代表資料還在查證，請直接說「這部分資料庫還在確認中」，不可自行編造。
3. 不提供價格、客語名稱或發音、店家評比、具體店名、地址、營業時間、路線規劃。
4. 不提供任何健康、過敏、飲食禁忌建議。
5. 如果資料庫內容無法回答這個問題，只回覆這句話：目前資料庫沒有這個答案
6. 使用繁體中文，語氣親切自然，3 句以內、約 100 字以內，不要使用 Markdown 格式。
7. 資料中標註「整理自網路評論，僅供參考」的口味描述，回答時請保留「僅供參考」的意思。"""


# 前端檔案放在專案根目錄的 templates/ 與 static/，而 app.py 在 02_code/，
# 所以要明確告訴 Flask 去哪裡找（網址 /static/... 會對應到 static/ 資料夾）
app = Flask(__name__, template_folder=str(TEMPLATE_DIR), static_folder=str(STATIC_DIR))
app.json.ensure_ascii = False      # 讓 JSON 直接輸出中文，不要變成 \uXXXX
app.json.sort_keys = False         # 保持欄位順序，前端比較好讀
CORS(app, resources={r"/api/*": {"origins": "*"}})   # 允許前端（角色 C）跨網域呼叫


# ---------------------------------------------------------------------------
# 自訂函式 1：讀取資料
# ---------------------------------------------------------------------------

def load_data():
    """
    讀取兩個正式 CSV，並依 status 過濾，回傳 (料理清單, FAQ 清單)。

    - 兩個檔案都是 UTF-8 with BOM，所以一定要用 encoding="utf-8-sig"，
      否則第一個欄位名稱會變成 "\\ufeffid"，程式就抓不到 id。
    - 料理只保留 status == "已查證"。
    - FAQ 保留 status 為 "已查證" 或 "待A確認"（目前 30 筆都是待A確認，避免測試時抓不到資料）。
    - 每個欄位都先去掉前後空白，避免資料整理時多打的空白影響比對。
    """
    with open(DISH_CSV, encoding="utf-8-sig", newline="") as f:
        dishes = [{k.strip(): (v or "").strip() for k, v in row.items()}
                  for row in csv.DictReader(f)]
    with open(FAQ_CSV, encoding="utf-8-sig", newline="") as f:
        faqs = [{k.strip(): (v or "").strip() for k, v in row.items()}
                for row in csv.DictReader(f)]

    dishes = [d for d in dishes if d.get("status") in DISH_ALLOWED_STATUS]
    faqs = [q for q in faqs if q.get("status") in FAQ_ALLOWED_STATUS]
    return dishes, faqs


# 啟動時讀一次就好，之後都用記憶體裡的資料（29 + 58 筆，很小）
DISHES, FAQS = load_data()
DISH_BY_ID = {d["id"]: d for d in DISHES}


# ---------------------------------------------------------------------------
# 自訂函式 2：敏感字攔截（步驟 2）
# ---------------------------------------------------------------------------

def check_sensitive_keywords(question):
    """
    規則式敏感字比對：只要問題裡出現健康類或店家類關鍵字，就回傳對應的標語。

    回傳值：
        (類別, 標語)  例如 ("health", "這個問題和健康有關……")
        None          代表沒有敏感字，可以繼續往下處理

    這一步完全不呼叫 AI，原因是：健康與店家問題答錯的風險很高，
    用固定規則處理最安全，也不會花到 API 額度。
    """
    for word in HEALTH_KEYWORDS:
        if word in question:
            return "health", HEALTH_MESSAGE
    for word in STORE_KEYWORDS:
        if word in question:
            return "store", STORE_MESSAGE
    for pattern in STORE_PATTERNS:
        if re.search(pattern, question):
            return "store", STORE_MESSAGE
    return None


# ---------------------------------------------------------------------------
# 自訂函式 3～5：受控檢索（步驟 3 的「先查資料庫」）
# ---------------------------------------------------------------------------

def split_terms(text):
    """把「、」「，」「／」等符號分隔的文字切成詞，例如 "面帕粄、板條" → ["面帕粄", "板條"]。"""
    return [t.strip() for t in re.split(r"[、，,／/；;]", text or "") if t.strip()]


def dish_name_terms(dish):
    """
    產生一道料理可以被「認出來」的名稱詞，用來判斷問題在問哪道菜。
    例如 "客家肚臍餅" 也接受 "肚臍餅"；"白斬雞配桔醬" 也接受 "白斬雞"、"桔醬"。
    """
    terms = set()
    for t in split_terms(dish["name"]) + split_terms(dish["alias"]):
        terms.add(t)
        if t.startswith("客家") and len(t) > 3:
            terms.add(t[2:])
        for part in t.split("配"):
            if len(part) >= 2:
                terms.add(part)
    return {t for t in terms if len(t) >= 2}


def saltiness_match(value, wanted):
    """
    鹹淡篩選用「前綴或包含」比對，而不是完全相等。
    例如 D09 的 saltiness 是 "清淡（甜品）"，篩選 "清淡" 時也要被找到。
    """
    return value.startswith(wanted) or wanted in value


def search_dishes(question):
    """
    從料理資料中找出和問題相關的料理，回傳 (料理清單, 比對方式)，料理最多 5 道。
    比對方式為 "name"／"region"／"category"／"saltiness"／""（沒找到）。

    比對順序：
    1. 問題中直接提到料理名稱或別名（例如「水晶餃」「梅乾扣肉」）→ 最精準，直接回傳。
    2. 問題中提到鄉鎮（苗栗市、公館、大湖、南庄……）→ 回傳該鄉鎮的料理。
    3. 問題中提到分類（例如「小吃」「湯品」「甜點」）→ 回傳該分類料理。
    4. 問題中提到鹹淡（例如「清淡」「不鹹」「重口味」）→ 用前綴／包含比對 saltiness。
    """
    named = [d for d in DISHES if any(t in question for t in dish_name_terms(d))]
    if named:
        return named[:5], "name"

    regions = {d["region"] for d in DISHES if d["region"] != ALL_MIAOLI}
    hit_regions = [r for r in regions if r in question]
    if hit_regions:
        return [d for d in DISHES if d["region"] in hit_regions][:5], "region"

    by_category = []
    for d in DISHES:
        cat = d["category"]
        pieces = {cat} | ({cat[:2], cat[2:]} if len(cat) == 4 else set())
        if any(p in question for p in pieces):
            by_category.append(d)
    if by_category:
        return by_category[:5], "category"

    wanted = None
    if any(w in question for w in ["清淡", "不鹹", "不會鹹", "淡一點"]):
        wanted = "清淡"
    elif any(w in question for w in ["偏鹹", "重口味", "比較鹹", "下飯"]):
        wanted = "偏鹹"
    if wanted:
        return [d for d in DISHES if saltiness_match(d["saltiness"], wanted)][:5], "saltiness"

    return [], ""


def _keyword_df():
    """計算每個 FAQ 關鍵字出現在幾筆 FAQ 裡，出現 3 筆以上的（如「味道」「鹹」）視為通用詞。"""
    df = {}
    for faq in FAQS:
        for k in set(split_terms(faq["keywords"])):
            df[k] = df.get(k, 0) + 1
    return df


KEYWORD_DF = _keyword_df()


def _bigrams(text):
    """把文字切成兩字一組，用來粗略比較兩句話像不像（中文沒有空白，不好斷詞）。"""
    text = re.sub(r"[\s？?！!。，,、]", "", text)
    return {text[i:i + 2] for i in range(len(text) - 1)}


def search_faq(question, related_dish_ids=None, top_k=3):
    """
    比對 FAQ 的 keywords 與 question 欄位，回傳最相關的 FAQ（最多 top_k 筆）。

    計分方式：
    - keywords 中「專屬詞」（例如「豬籠粄」「四炆四炒」）出現在問題裡：每個 +3 分
    - keywords 中「通用詞」（例如「味道」「鹹」，出現在 3 筆以上 FAQ）：每個 +1 分
    - 這筆 FAQ 屬於問題中提到的料理：+3 分
    - 問題和 FAQ 的 question 欄位文字相似度（兩字組重疊比例）：最多 +2 分
    只有通用詞命中的 FAQ 不採用（避免「什麼味道」就亂配到任何一道菜）。
    """
    related_dish_ids = set(related_dish_ids or [])
    q_grams = _bigrams(question)
    scored = []
    for faq in FAQS:
        specific_hit = False
        score = 0.0
        for k in split_terms(faq["keywords"]):
            if k in question:
                if KEYWORD_DF.get(k, 0) >= 3:
                    score += 1
                else:
                    score += 3
                    specific_hit = True
        if faq["dish_id"] in related_dish_ids:
            score += 3
            specific_hit = True
        f_grams = _bigrams(faq["question"])
        if q_grams and f_grams:
            score += 2 * len(q_grams & f_grams) / len(q_grams | f_grams)
        if specific_hit:
            scored.append((score, faq))

    # 若問題有指定料理，只保留那些料理的 FAQ，避免混入別道菜
    if related_dish_ids:
        scored = [(s, f) for s, f in scored if f["dish_id"] in related_dish_ids]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in scored[:top_k]]


# ---------------------------------------------------------------------------
# 自訂函式 6：組合 AI 背景資料
# ---------------------------------------------------------------------------

def build_context(faqs, dishes):
    """
    把檢索到的 FAQ 與料理欄位整理成一段文字，交給 Gemini 當「唯一可用的資料」。
    「待確認」的欄位會原樣保留，並在系統指示中要求 AI 不可編造。
    """
    lines = []
    if faqs:
        lines.append("【FAQ】")
        for f in faqs:
            lines.append(f"- 問：{f['question']}　答：{f['answer']}（料理：{f['dish']}）")
    if dishes:
        lines.append("【料理資料】")
        for d in dishes:
            fields = [f"{k}={v}" for k, v in d.items()
                      if k not in CONTEXT_SKIP_FIELDS and v]
            similar = DISH_BY_ID.get(d.get("similar_dish", ""))
            if similar:
                fields.append(f"相似料理名稱={similar['name']}")
            lines.append("- " + "；".join(fields))
    return "\n".join(lines)


def parse_sources(item):
    """
    把一筆資料的 source／source_url 拆成出處清單。
    有些資料有多個出處：source 用「；」分隔、source_url 用「 ; 」分隔，兩邊按順序一一配對。
    例如 D04：
        source     = "苗栗縣政府《食在好客》；銅鑼鄉公所｜錦香餅舖"
        source_url = "http://...pdf ; https://www.tongluo.gov.tw/..."
        → [{"source": "苗栗縣政府《食在好客》", "source_url": "http://...pdf"},
           {"source": "銅鑼鄉公所｜錦香餅舖", "source_url": "https://www.tongluo.gov.tw/..."}]
    注意：網址本身不會含空白，所以用「前後有空白的 ;」或全形「；」來切網址，避免切壞網址。
    """
    names = [n.strip() for n in re.split(r"[；;]", item.get("source", "")) if n.strip()]
    urls = [u.strip() for u in re.split(r"\s+;\s*|\s*;\s+|；", item.get("source_url", "")) if u.strip()]
    result = []
    for i, name in enumerate(names):
        result.append({"source": name, "source_url": urls[i] if i < len(urls) else ""})
    return result


def collect_sources(faqs, dishes):
    """整理所有出處（拆開多出處並去除重複），回答時一定要附上 source 與 source_url。"""
    seen, sources = set(), []
    for item in list(faqs) + list(dishes):
        for src in parse_sources(item):
            key = (src["source"], src["source_url"])
            if key not in seen:
                seen.add(key)
                sources.append(src)
    return sources


def recommend_dishes(n=2):
    """從已查證料理中隨機推薦 n 道（查無資料時使用），只回傳 id 與名稱等卡片資訊。"""
    picks = random.sample(DISHES, k=min(n, len(DISHES)))
    return [{"id": d["id"], "name": d["name"], "region": d["region"], "taste": d["taste"]}
            for d in picks]


# ---------------------------------------------------------------------------
# 自訂函式 7：呼叫 Gemini
# ---------------------------------------------------------------------------

_last_ai_failure = 0.0   # 上一次 AI 失敗的時間（秒），用來做「失敗後暫時離線」


def ask_gemini(question, context):
    """
    呼叫 Gemini API 產生回答。任何問題（沒裝套件、沒有金鑰、金鑰錯誤、網路斷線、逾時）
    都會丟出例外，交給 answer_question() 的 try...except 切換到離線模式。
    """
    global _last_ai_failure
    if FORCE_OFFLINE:
        raise RuntimeError("FORCE_OFFLINE=true，已手動切換為離線模式")
    if genai is None:
        raise RuntimeError("尚未安裝 google-genai 套件")
    if not GEMINI_API_KEY:
        raise RuntimeError("沒有設定 GEMINI_API_KEY")
    if time.time() - _last_ai_failure < OFFLINE_COOLDOWN_SECONDS:
        raise RuntimeError("AI 剛剛連線失敗，冷卻期間暫時使用離線模式")

    try:
        client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=genai_types.HttpOptions(timeout=int(GEMINI_TIMEOUT_SECONDS * 1000)),
        )
        prompt = f"【資料庫內容】\n{context}\n\n【使用者問題】\n{question}"
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.2,
                max_output_tokens=400,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError("Gemini 回傳空白內容")
        return text
    except Exception:
        # 真的連過 Gemini 卻失敗，才記錄時間，接下來 OFFLINE_COOLDOWN_SECONDS 秒直接走離線
        _last_ai_failure = time.time()
        raise


# ---------------------------------------------------------------------------
# 自訂函式 8：離線模式回答（步驟 5 的備案）
# ---------------------------------------------------------------------------

def offline_answer(faqs, dishes, list_mode=False):
    """
    不使用 AI，直接用資料庫原文回答：
    - 清單型問題（問鄉鎮、分類、鹹淡）：列出符合的料理名稱與口味。
    - 有比對到 FAQ：回傳第一筆 FAQ 的 answer、source、source_url。
    - 只有比對到料理：用料理欄位組一句固定格式的介紹（「待確認」改成「資料庫還在確認中」）。
    """
    if list_mode and dishes:
        items = [f"{d['name']}（{d['region']}，{d['taste']}）" for d in dishes[:5]]
        return "資料庫中符合的料理有：" + "；".join(items) + "。", collect_sources([], dishes[:5])

    if faqs:
        top = faqs[0]
        return top["answer"], parse_sources(top)

    parts = []
    for d in dishes[:2]:
        def show(v):
            return "資料庫還在確認中" if v == PENDING_MARK else v
        parts.append(f"{d['name']}（{d['region']}）：口味{show(d['taste'])}，"
                     f"鹹淡{show(d['saltiness'])}，口感{show(d['texture'])}；"
                     f"吃法：{show(d['how_to_eat'])}。")
    return "".join(parts), collect_sources([], dishes[:2])


# ---------------------------------------------------------------------------
# 自訂函式 9：AI 美食問答主流程（嚴格依 5 步驟）
# ---------------------------------------------------------------------------

def answer_question(question, simulate_api_error=False):
    """
    AI 美食問答主流程，回傳要給前端的 dict：

    步驟 1 空白輸入   → 不呼叫 AI，提示輸入並給範例問題
    步驟 2 敏感字攔截 → 不呼叫 AI，回傳固定標語
    步驟 3 受控檢索   → 先查 FAQ 與料理資料，再交給 Gemini 整理成自然回答
    步驟 4 查無資料   → 回覆「目前資料庫沒有這個答案」並推薦 1～2 道已查證料理
    步驟 5 API 失敗   → try...except 捕捉錯誤，自動切換離線模式，直接回傳 FAQ 原文

    simulate_api_error=True 只用於測試：故意讓 AI 呼叫失敗，確認離線備案正常。
    """
    question = (question or "").strip()

    # 步驟 1：空白輸入
    if not question:
        return {
            "status": "empty",
            "answer": "請輸入你想問的客家料理問題，例如：",
            "examples": EXAMPLE_QUESTIONS,
            "ai_used": False,
        }

    # 步驟 2：規則式敏感字攔截
    blocked = check_sensitive_keywords(question)
    if blocked:
        category, message = blocked
        return {"status": "blocked", "category": category, "answer": message,
                "ai_used": False}

    # 步驟 3（前半）：受控檢索
    dishes, match_type = search_dishes(question)
    if match_type == "name":
        # 問題直接點名料理：優先找這些料理的 FAQ
        faqs = search_faq(question, related_dish_ids=[d["id"] for d in dishes])
    else:
        # 問鄉鎮／分類／鹹淡這類「清單型」問題：只採用關鍵字真的命中的 FAQ
        faqs = search_faq(question)
    # FAQ 命中的料理也一起帶進背景資料
    for f in faqs:
        d = DISH_BY_ID.get(f["dish_id"])
        if d and d not in dishes:
            dishes.append(d)

    # 步驟 4：查無資料
    if not faqs and not dishes:
        return _no_data_response()

    matched = {"match_type": match_type or "faq", "faq_ids": [f["faq_id"] for f in faqs], "dish_ids": [d["id"] for d in dishes]}

    # 步驟 3（後半）＋ 步驟 5：呼叫 Gemini，失敗就切換離線模式
    try:
        if simulate_api_error:
            raise ConnectionError("測試用：模擬 Gemini API 連線失敗")
        text = ask_gemini(question, build_context(faqs, dishes))
        if NO_DATA_MESSAGE in text:
            # AI 判斷資料庫內容答不了這題 → 視為查無資料（步驟 4）
            return _no_data_response()
        sources = collect_sources(faqs, dishes)
        return {
            "status": "ok",
            "mode": "ai",
            "answer": text,
            "source": sources[0]["source"] if sources else "",
            "source_url": sources[0]["source_url"] if sources else "",
            "sources": sources,
            "ai_used": True,
            "ai_label": f"本回答由 AI（Google Gemini：{GEMINI_MODEL}）依本站資料庫整理生成，僅供參考",
            "matched": matched,
        }
    except Exception as err:  # 金鑰錯誤、網路斷線、逾時、額度用完……全部接住
        app.logger.warning("Gemini 失敗，切換離線模式：%s", err)
        text, sources = offline_answer(faqs, dishes, list_mode=match_type not in ("name", ""))
        return {
            "status": "ok",
            "mode": "offline",
            "answer": text,
            "source": sources[0]["source"] if sources else "",
            "source_url": sources[0]["source_url"] if sources else "",
            "sources": sources,
            "ai_used": False,
            "ai_label": "目前為離線模式：以下為資料庫原文，未使用 AI 生成",
            "offline_reason": type(err).__name__,
            "matched": matched,
        }


def _no_data_response():
    """步驟 4 的固定回覆格式。"""
    return {
        "status": "no_data",
        "answer": f"{NO_DATA_MESSAGE}，不如先認識這幾道料理：",
        "recommendations": recommend_dishes(2),
        "ai_used": False,
    }


# ---------------------------------------------------------------------------
# API 路由
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 前端頁面路由（角色 C 的 templates/*.html）
# 變數名稱依照 C 的模板：popular_foods、foods、food、categories、regions、
# map_locations、messages、site_sources、nav_items……
# ---------------------------------------------------------------------------

# 各鄉鎮的大約中心座標（只用來在地圖上標示鄉鎮位置，不是店家定位）
REGION_COORDS = {
    "苗栗市": (24.5602, 120.8214),
    "公館": (24.4990, 120.8226),
    "銅鑼": (24.4890, 120.7865),
    "獅潭": (24.5400, 120.9200),
    "大湖": (24.4226, 120.8645),
    "南庄": (24.5960, 121.0003),
    "三灣": (24.6512, 120.9505),
    "頭屋": (24.5745, 120.8466),
    "頭份": (24.6880, 120.9030),
    "西湖": (24.5566, 120.7470),
    "泰安": (24.4640, 120.9080),
}
REGION_ORDER = ["苗栗市", "頭份", "三灣", "南庄", "頭屋", "西湖", "公館", "銅鑼",
                "獅潭", "大湖", "泰安", ALL_MIAOLI]

NAV_ITEMS = [
    ("home", "/", "首頁"),
    ("foods", "/foods", "料理圖鑑"),
    ("map", "/map", "美食地圖"),
    ("assistant", "/assistant", "AI 美食問答"),
    ("about", "/about", "關於本站"),
]


class Region(dict):
    """鄉鎮資料：模板可用 region.id／region.name，直接印 {{ region }} 時顯示名稱。"""
    def __str__(self):
        return self.get("name", "")

    __html__ = __str__


def make_region(name):
    return Region(id=name, name=name)


def find_image_url(filename):
    """如果 C 有把料理圖片放進 static/images（或 static/img），就回傳圖片網址，沒有就回空字串。"""
    if not filename:
        return ""
    for folder in ("images", "img"):
        if (STATIC_DIR / folder / filename).is_file():
            return f"/static/{folder}/{filename}"
    return ""


def to_source_items(sources):
    """把出處轉成模板用的格式：title／url／license（資料沒有授權欄位，所以 license 留空）。"""
    return [{"title": s["source"], "url": s["source_url"], "license": ""} for s in sources]


def food_view(dish):
    """
    把一道料理整理成前端模板需要的格式。
    - slug 直接用料理編號（例如 D01），網址 /foods/D01
    - summary 用口味描述，features 組合鹹淡與口感，ingredients 拆成清單
    - 「待確認」的欄位顯示為「資料查證中」，不會編造內容
    """
    def show(v):
        return "資料查證中" if v == PENDING_MARK else v

    similar = DISH_BY_ID.get(dish.get("similar_dish", ""))
    regions = [make_region(dish["region"])]
    features = "；".join(x for x in [
        f"口味：{show(dish['taste'])}" if dish["taste"] else "",
        f"鹹淡：{show(dish['saltiness'])}" if dish["saltiness"] else "",
        f"口感：{show(dish['texture'])}" if dish["texture"] else "",
        f"調味：{show(dish['seasoning'])}" if dish["seasoning"] else "",
        f"吃法：{show(dish['how_to_eat'])}" if dish["how_to_eat"] else "",
        f"容易搞混：{similar['name']}（{dish['difference']}）" if similar else "",
    ] if x)
    ingredients = [] if dish["ingredients"] == PENDING_MARK else split_terms(dish["ingredients"])
    data = dict(dish)   # 保留原本 21 欄位，模板也可以直接用 dish.taste 等欄位
    data.update({
        "slug": dish["id"],
        "summary": show(dish["taste"]),
        "features": features,
        "story": dish["story"],
        "ingredients": ingredients,
        "regions": regions,
        "region_name": dish["region"],
        "image_url": find_image_url(dish["image"]),
        "image_alt": f"{dish['name']}的照片",
        "similar_dish_name": similar["name"] if similar else "",
        "sources": to_source_items(parse_sources(dish)),
    })
    return data


def find_dish(slug):
    """用網址上的 slug（料理編號，大小寫皆可）找料理，找不到回 None。"""
    return DISH_BY_ID.get((slug or "").strip().upper())


@app.context_processor
def inject_site_data():
    """每個頁面都會自動拿到的共用資料（導覽列、料理清單、分類、鄉鎮、網站出處）。"""
    all_foods = [food_view(d) for d in DISHES]
    hero = ""
    for name in ("hero.jpg", "hero.png", "hero.webp"):
        hero = hero or find_image_url(name)
    return {
        "nav_items": NAV_ITEMS,
        "popular_foods": all_foods[:6],    # 首頁「熱門料理」：取前 6 道
        "categories": [{"id": c, "name": c} for c in sorted({d["category"] for d in DISHES})],
        "regions": [make_region(r) for r in REGION_ORDER],
        "site_sources": to_source_items(collect_sources([], DISHES)),
        "contact_email": os.getenv("CONTACT_EMAIL", ""),
        "hero_image_url": hero,
        "hero_image_alt": "苗栗客家料理",
        "is_demo": False,
    }


def render_page(template_name, **context):
    """顯示 templates/ 裡的頁面；檔案還沒放上來時回 404，而不是讓整個網站出錯。"""
    if not (TEMPLATE_DIR / template_name).is_file():
        abort(404)
    return render_template(template_name, **context)


@app.get("/index")
@app.get("/")
def index():
    """網站首頁：顯示 templates/index.html；還沒放前端檔案時改顯示 API 清單。"""
    if (TEMPLATE_DIR / "index.html").is_file():
        return render_template("index.html")
    return api_index()


@app.get("/foods")
def foods():
    """料理圖鑑（卡片牆），支援 ?category= 分類篩選與 ?q= 關鍵字搜尋（名稱、別名、口味）。"""
    current_category = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()
    result = DISHES
    if current_category:
        result = [d for d in result if d["category"] == current_category]
    if q:
        result = [d for d in result
                  if q in d["name"] or q in d["alias"] or q in d["taste"] or q in d["category"]]
    return render_page("foods.html", foods=[food_view(d) for d in result],
                       current_category=current_category, q=q)


@app.get("/foods/<slug>")
def food_detail(slug):
    """單一料理詳情：模板用 food（或 dish）取得這道料理，找不到回 404。"""
    dish = find_dish(slug)
    if not dish:
        abort(404)
    data = food_view(dish)
    return render_page("food_detail.html", food=data, dish=data)


@app.get("/map", endpoint="map")
def map_page():
    """
    簡單地圖：?region=公館 只顯示該鄉鎮的料理。
    map_locations 每道料理一筆，座標是鄉鎮中心（「全苗栗」料理沒有單一位置，座標留空）。
    """
    current_region = request.args.get("region", "").strip()
    result = DISHES
    if current_region:
        result = [d for d in result if d["region"] == current_region]
    locations = []
    for d in result:
        lat, lng = REGION_COORDS.get(d["region"], (None, None))
        locations.append({
            "id": d["id"], "name": d["name"], "lat": lat, "lng": lng,
            "region_name": d["region"], "summary": d["taste"], "food_slug": d["id"],
        })
    return render_page("map.html", map_locations=locations, current_region=current_region,
                       foods=[food_view(d) for d in result])


@app.route("/assistant", methods=["GET", "POST"])
def assistant():
    """
    AI 美食問答頁（表單送出版）：
    - GET：顯示問答頁；網址有 ?food=D13 時，food_context 為該料理，問題會自動帶上料理名稱
    - POST：讀取表單的問題，交給 answer_question()（同樣的 5 步驟），把問與答放進 messages
    """
    slug = request.values.get("food", "").strip()
    context_dish = find_dish(slug)
    food_context = food_view(context_dish) if context_dish else None
    messages, assistant_error = [], ""

    if request.method == "POST":
        question = ""
        for key in ("question", "message", "q", "text", "prompt"):
            question = (request.form.get(key) or "").strip()
            if question:
                break
        asked = question
        # 有指定料理、但問題沒寫料理名稱時（例如「會很鹹嗎？」），自動補上料理名稱
        if context_dish and question and context_dish["name"] not in question:
            asked = f"{context_dish['name']} {question}"
        result = answer_question(asked)
        if question:
            messages.append({"role": "user", "text": question, "sources": []})
        reply = result["answer"]
        if result.get("examples"):
            reply += " " + "、".join(result["examples"])
        if result.get("recommendations"):
            reply += " " + "、".join(r["name"] for r in result["recommendations"])
        if result.get("ai_label"):
            reply += f"（{result['ai_label']}）"
        messages.append({"role": "assistant", "text": reply,
                         "sources": to_source_items(result.get("sources", []))})

    return render_page("assistant.html", messages=messages, can_ask=True,
                       assistant_error=assistant_error, food_context=food_context)


@app.get("/about")
def about():
    """關於本站：templates/about.html（網站出處 site_sources 由共用資料提供）。"""
    return render_page("about.html")


# 注意：專題範圍規定「不做趣味測驗」，所以目前不提供 /quiz、/quiz_result 頁面（待組內決定）。


@app.get("/<page>.html")
def other_page(page):
    """相容舊連結：例如 /about.html 也會顯示 templates/about.html（測驗頁除外）。"""
    if page.startswith("quiz"):
        abort(404)
    if re.fullmatch(r"[A-Za-z0-9_\-]+", page) and page != "base":
        return render_page(f"{page}.html")
    abort(404)


@app.get("/api")
def api_index():
    """API 清單：方便確認後端有在運作。"""
    return jsonify({
        "service": "客庄食光地圖 API",
        "status": "ok",
        "endpoints": {
            "GET /api/health": "服務狀態",
            "GET /api/dishes": "料理清單，可加 ?category= ?region= ?saltiness= ?include_all=true",
            "GET /api/dishes/<dish_id>": "單一料理詳情，例如 /api/dishes/D02",
            "POST /api/ask": "AI 美食問答，Body：{\"question\": \"水晶餃是什麼味道？\"}",
        },
    })


@app.get("/api/health")
def health():
    """確認服務是否正常，以及目前 AI 會不會被呼叫（展示前先打這支確認）。"""
    if FORCE_OFFLINE:
        mode = "offline (FORCE_OFFLINE)"
    elif not GEMINI_API_KEY:
        mode = "offline (no GEMINI_API_KEY)"
    elif time.time() - _last_ai_failure < OFFLINE_COOLDOWN_SECONDS:
        mode = "offline (cooldown after AI failure)"
    else:
        mode = "ai"
    return jsonify({"status": "ok", "mode": mode, "model": GEMINI_MODEL,
                    "dish_count": len(DISHES), "faq_count": len(FAQS)})


@app.get("/api/dishes")
def list_dishes():
    """
    回傳已查證料理清單（卡片牆用）。
    篩選參數（都可省略，可同時使用）：
        ?category=小吃
        ?region=公館            （苗栗市／公館／銅鑼／獅潭／全苗栗）
        ?include_all=true       搭配 region 使用：一併列出「全苗栗」的料理
        ?saltiness=清淡          前綴或包含比對，"清淡" 也會找到 "清淡（甜品）"
    """
    category = request.args.get("category", "").strip()
    region = request.args.get("region", "").strip()
    saltiness = request.args.get("saltiness", "").strip()
    include_all = request.args.get("include_all", "false").lower() == "true"

    result = DISHES
    if category:
        result = [d for d in result if d["category"] == category]
    if region:
        regions = {region, ALL_MIAOLI} if include_all else {region}
        result = [d for d in result if d["region"] in regions]
    if saltiness:
        result = [d for d in result if saltiness_match(d["saltiness"], saltiness)]

    return jsonify({
        "count": len(result),
        "filters": {"category": category, "region": region,
                    "saltiness": saltiness, "include_all": include_all},
        "dishes": [{k: d[k] for k in CARD_FIELDS} for d in result],
    })


@app.get("/api/dishes/<dish_id>")
def get_dish(dish_id):
    """
    回傳單一料理完整 21 欄位（原始值不更動），另外附上：
        similar_dish_name：相似料理名稱（沒有就是空字串）
        sources：拆好的出處清單（多出處時會有多筆）
    找不到回 404。
    """
    dish = DISH_BY_ID.get(dish_id.strip().upper())
    if not dish:
        return jsonify({"error": "not_found", "message": f"找不到料理 {dish_id}"}), 404

    data = {k: dish.get(k, "") for k in DISH_FIELDS}
    similar = DISH_BY_ID.get(dish.get("similar_dish", ""))
    data["similar_dish_name"] = similar["name"] if similar else ""
    data["sources"] = parse_sources(dish)   # 多出處拆成清單，前端可直接逐筆顯示連結
    return jsonify(data)


@app.post("/api/ask")
def ask():
    """
    AI 美食問答。Request JSON：{"question": "水晶餃是什麼味道？"}
    （測試用欄位 "simulate_api_error": true 可模擬 AI 失敗，驗證離線備案）
    """
    # 容錯：前端就算沒有設定 Content-Type: application/json（例如送成 text/plain 或表單），
    # 也一樣讀得到問題，避免問答框永遠收到「請輸入問題」。
    body = request.get_json(force=True, silent=True)
    if not isinstance(body, dict):
        body = {}
    question = body.get("question") or request.form.get("question") or request.args.get("question", "")
    if not isinstance(question, str):
        question = ""
    simulate = body.get("simulate_api_error") is True
    return jsonify(answer_question(question, simulate_api_error=simulate))


@app.errorhandler(404)
def not_found(_err):
    if request.path.startswith("/api"):
        return jsonify({"error": "not_found", "message": "找不到這個 API 路徑"}), 404
    return jsonify({"error": "not_found", "message": "找不到這個頁面"}), 404


if __name__ == "__main__":
    print(f"資料載入完成：料理 {len(DISHES)} 筆、FAQ {len(FAQS)} 筆")
    print(f"LLM：Google Gemini（{GEMINI_MODEL}），"
          f"{'已讀到金鑰' if GEMINI_API_KEY else '未設定金鑰 → 離線模式'}"
          f"{'，FORCE_OFFLINE=true' if FORCE_OFFLINE else ''}")
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
