# -*- coding: utf-8 -*-
"""
PythonAnywhere 用的 WSGI 設定（複製貼上用）
============================================
用法：PythonAnywhere「Web」分頁 → Code 區塊 → 點 WSGI configuration file 的連結
     （檔名像 /var/www/你的帳號_pythonanywhere_com_wsgi.py），
     把裡面原本的內容「全部刪掉」，貼上下面這段，再把 USERNAME 改成你的帳號名稱，存檔後按 Reload。

說明：
- PythonAnywhere 不會執行 app.py 最下面的 app.run()，而是透過這個檔案找到 Flask 的 app。
- app.py 內的 CSV 路徑與 .env 路徑都是「相對於 app.py 所在位置」計算，所以不用另外改路徑。
"""

import sys

USERNAME = "你的帳號"   # ← 改成你的 PythonAnywhere 帳號名稱（網址 xxx.pythonanywhere.com 的 xxx）

project_path = f"/home/{USERNAME}/hakka_food_map/02_code"
if project_path not in sys.path:
    sys.path.insert(0, project_path)

from app import app as application  # noqa: E402  PythonAnywhere 會找名叫 application 的變數
