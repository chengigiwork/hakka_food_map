# -*- coding: utf-8 -*-
"""
PythonAnywhere 用的 WSGI 設定（複製貼上用）
============================================
用法：PythonAnywhere「Web」分頁 → Code 區塊 → 點 WSGI configuration file 的連結
     （檔名像 /var/www/你的帳號_pythonanywhere_com_wsgi.py），
     把裡面原本的內容「全部刪掉」，貼上下面這段，再把 USERNAME 改成你的帳號名稱，存檔後按 Reload。

說明：
- PythonAnywhere 不會執行 app.py 最下面的 app.run()，而是透過這個檔案找到 Flask 的 app。
- 這裡「直接指定 app.py 的完整路徑」來載入，不用 from app import app，
  就算伺服器上有其他也叫 app 的檔案或資料夾，也不會載錯（避免 ImportError: cannot import name 'app'）。
"""

import importlib.util
import sys

USERNAME = "你的帳號"   # ← 改成你的 PythonAnywhere 帳號名稱（網址 xxx.pythonanywhere.com 的 xxx）

project_path = f"/home/{USERNAME}/hakka_food_map/02_code"
if project_path not in sys.path:
    sys.path.insert(0, project_path)

spec = importlib.util.spec_from_file_location("hakka_backend", f"{project_path}/app.py")
hakka_backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hakka_backend)

application = hakka_backend.app   # PythonAnywhere 會找名叫 application 的變數
