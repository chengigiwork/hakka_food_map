# 客庄食光地圖後端：PythonAnywhere 部署教學（免費帳號適用）

全程只用瀏覽器操作，**你的電腦不用安裝 Python**。下面的 `USERNAME` 請一律換成你的 PythonAnywhere 帳號名稱。
部署完成後，後端網址會是：`https://USERNAME.pythonanywhere.com`

> 免費帳號只能連到 PythonAnywhere 允許清單上的網站，Gemini 使用的 `generativelanguage.googleapis.com` 屬於清單上的 `.googleapis.com`，所以 AI 可以正常呼叫。萬一連不上，後端會自動改用離線模式，網站不會壞掉。

---

## 步驟 1：註冊帳號

到 https://www.pythonanywhere.com 按「Pricing & signup」，選免費的 **Beginner** 方案（Create a Beginner account）。帳號名稱會變成你的網址，建議用英文小寫。

## 步驟 2：上傳壓縮檔

1. 登入後點上方的 **Files**。
2. 確認目前位置是 `/home/USERNAME/`（預設就是這裡）。
3. 點右側 **Upload a file**，選 `hakka_food_map_B.zip` 上傳。

## 步驟 3：在 Bash 主控台解壓縮

1. 點上方的 **Consoles** → 在「Start a new console」下點 **Bash**。
2. 在黑色視窗輸入下面這行後按 Enter（用 Python 解壓縮，中文檔名才不會變亂碼）：

```bash
python3 -m zipfile -e hakka_food_map_B.zip .
```

3. 確認檔案都在：

```bash
ls hakka_food_map/02_code hakka_food_map/04_data_clean
```

應該看到 `app.py`、`requirements.txt` 等檔案，以及兩個中文檔名的 CSV。

## 步驟 4：安裝套件

繼續在 Bash 輸入（大約 1～2 分鐘）：

```bash
cd ~/hakka_food_map/02_code
pip3.13 install --user -r requirements.txt
```

最後出現 `Successfully installed ...` 就完成了。看到黃色的 WARNING 可以忽略。

> 這裡的 `3.13` 必須和步驟 7 選的 Python 版本一樣。google-genai 套件需要 Python 3.11 以上。

## 步驟 5：建立 .env 並填入金鑰

1. 先到 https://aistudio.google.com/apikey 申請 Gemini 金鑰，把金鑰複製起來。
2. 回到 Bash 輸入：

```bash
cp .env.example .env
nano .env
```

3. 用方向鍵移到 `GEMINI_API_KEY=your_gemini_api_key_here` 那行，刪掉 `your_gemini_api_key_here`，貼上你的金鑰（在 nano 裡貼上：按右鍵或 Ctrl+Shift+V）。等號後面不要加引號或空白。
4. 存檔離開：按 **Ctrl+O** → **Enter** → **Ctrl+X**。

> 沒有金鑰可以先跳過這步，網站會用離線模式運作。之後補上金鑰，記得到 Web 分頁按 Reload。
> `.env` 只放在 PythonAnywhere 上，不要傳到 GitHub、也不要貼在群組裡。

## 步驟 6：新增 Web App

1. 點上方的 **Web** → **Add a new web app** → **Next**。
2. 選 **Manual configuration**（手動設定）。
   ⚠️ 不要選「Flask」，那個選項會幫你產生另一個範例程式。
3. 選 **Python 3.13** → **Next**。

## 步驟 7：設定程式位置與 WSGI 檔

在 Web 分頁往下捲到 **Code** 區塊：

1. **Source code**：點一下，填入 `/home/USERNAME/hakka_food_map/02_code`，按勾勾。
2. **WSGI configuration file**：點那個連結（像 `/var/www/USERNAME_pythonanywhere_com_wsgi.py`），會打開編輯器。
3. 把編輯器裡原本的內容 **全部刪掉**（Ctrl+A 再按 Delete），貼上下面這段，把 `你的帳號` 改成你的帳號名稱：

```python
import importlib.util
import sys

USERNAME = "你的帳號"   # ← 改成你的 PythonAnywhere 帳號名稱

project_path = f"/home/{USERNAME}/hakka_food_map/02_code"
if project_path not in sys.path:
    sys.path.insert(0, project_path)

spec = importlib.util.spec_from_file_location("hakka_backend", f"{project_path}/app.py")
hakka_backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hakka_backend)

application = hakka_backend.app
```

4. 按右上角 **Save**。

（這段也放在壓縮檔的 `02_code/wsgi_pythonanywhere.py`，可以從那裡複製。）

## 步驟 8：重新載入網站

回到 **Web** 分頁，按最上方綠色的 **Reload USERNAME.pythonanywhere.com**。

## 步驟 9：用瀏覽器確認

依序打開下面三個網址：

| 網址 | 應該看到 |
|---|---|
| `https://USERNAME.pythonanywhere.com/api/health` | `"dish_count": 15, "faq_count": 30`；有填金鑰時 `"mode": "ai"` |
| `https://USERNAME.pythonanywhere.com/api/dishes` | 15 道料理 |
| `https://USERNAME.pythonanywhere.com/api/dishes/D02` | 菜包，`"similar_dish_name": "艾粄"` |

## 步驟 10：跑 7 筆測試

`/api/ask` 是 POST，瀏覽器網址列沒辦法直接測，所以回到 Bash 主控台輸入：

```bash
cd ~/hakka_food_map/02_code
python3.13 test_api.py https://USERNAME.pythonanywhere.com
```

最後看到「結果：7/7 通過」就完成部署了。
有填金鑰的話，看 T2 的回應裡是不是 `"mode": "ai"`，就知道 Gemini 有沒有真的被呼叫。

## 步驟 11：把網址交給前端（角色 C）

把 `API_串接說明.md` 裡的 `http://127.0.0.1:5000` 全部換成 `https://USERNAME.pythonanywhere.com` 再交給 C。後端已開啟 CORS，前端放在 GitHub Pages 或其他地方都可以直接呼叫。

---

## 出問題時

| 狀況 | 怎麼辦 |
|---|---|
| 打開網址出現「Something went wrong」或 Hello World 範例 | Web 分頁 → **Log files** → 點 **Error log**，看最下面幾行。最常見的原因是 WSGI 檔裡的帳號名稱打錯，或是沒按 Reload |
| Error log 出現 `ModuleNotFoundError: No module named 'flask_cors'`（或 dotenv、google） | 步驟 4 的 `pip3.13` 和步驟 6 選的 Python 版本不一樣，用相同版本重新安裝 |
| Error log 出現 `FileNotFoundError` 和 CSV 檔名 | 檢查 `~/hakka_food_map/04_data_clean/` 裡兩個 CSV 的檔名有沒有變成亂碼，有的話用步驟 3 的指令重新解壓縮 |
| `/api/health` 顯示 `offline (no GEMINI_API_KEY)` | `.env` 沒有建立，或金鑰沒填。改完要按 Reload |
| `/api/health` 顯示 `offline (cooldown after AI failure)` | 剛剛呼叫 Gemini 失敗（金鑰錯誤或額度用完），60 秒後會自動再試。持續失敗就看 Error log 裡「Gemini 失敗，切換離線模式」後面的原因 |
| 改了 `app.py` 或 `.env` 卻沒有變化 | 每次改完都要到 Web 分頁按 **Reload** |

## 免費帳號注意事項

- 免費的網站會在一段時間後自動停用。Web 分頁有一顆 **Run until 3 months from today** 按鈕，期末展示前記得去按一下延長。
- 展示當天如果擔心網路，可以把 `.env` 的 `FORCE_OFFLINE` 改成 `true` 再按 Reload，整場改用離線模式。
