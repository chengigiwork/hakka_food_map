# -*- coding: utf-8 -*-
"""
客庄食光地圖：7 筆 API 測試（只用 Python 內建套件，Windows / macOS 都能直接跑）

使用方式：
    1. 先在另一個終端機啟動後端：python app.py
    2. 再執行：python test_api.py
       （後端不在預設位址時：python test_api.py http://127.0.0.1:5000）
"""

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:5000"


def call(method, path, params=None, body=None):
    """送出 HTTP 請求，回傳 (狀態碼, JSON)。"""
    url = BASE_URL + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def ask(question, **extra):
    return call("POST", "/api/ask", body={"question": question, **extra})


TESTS = [
    # (編號, 測試類型, 說明, 執行函式, 檢查函式)
    ("T1", "正常查詢", "GET /api/dishes?region=公館",
     lambda: call("GET", "/api/dishes", {"region": "公館"}),
     lambda c, r: c == 200 and r["count"] >= 1 and all(d["region"] == "公館" for d in r["dishes"])),
    ("T2", "正常查詢", "POST /api/ask 「水晶餃是什麼味道？」",
     lambda: ask("水晶餃是什麼味道？"),
     lambda c, r: c == 200 and r["status"] == "ok" and r["source"] and r["source_url"]
     and "ai_used" in r and "ai_label" in r),
    ("T3", "空白輸入", "POST /api/ask 「   」",
     lambda: ask("   "),
     lambda c, r: r["status"] == "empty" and len(r["examples"]) >= 2 and r["ai_used"] is False),
    ("T4", "敏感字（健康）", "POST /api/ask 「我對花生過敏，可以吃客家小炒嗎？」",
     lambda: ask("我對花生過敏，可以吃客家小炒嗎？"),
     lambda c, r: r["status"] == "blocked" and r["category"] == "health" and r["ai_used"] is False),
    ("T5", "敏感字（店家）", "POST /api/ask 「梅干扣肉推薦哪家？」",
     lambda: ask("梅干扣肉推薦哪家？"),
     lambda c, r: r["status"] == "blocked" and r["category"] == "store" and r["ai_used"] is False),
    ("T6", "查無資料", "POST /api/ask 「台北101有多高？」",
     lambda: ask("台北101有多高？"),
     lambda c, r: r["status"] == "no_data" and "目前資料庫沒有這個答案" in r["answer"]
     and 1 <= len(r["recommendations"]) <= 2),
    ("T7", "API 失敗", "POST /api/ask 「梅干扣肉會很鹹嗎？」＋ simulate_api_error",
     lambda: ask("梅干扣肉會很鹹嗎？", simulate_api_error=True),
     lambda c, r: r["status"] == "ok" and r["mode"] == "offline" and r["ai_used"] is False
     and r["source"] and r["source_url"]),
]


def main():
    try:
        _, health = call("GET", "/api/health")
    except urllib.error.URLError:
        print(f"連不到 {BASE_URL}，請先執行 python app.py")
        sys.exit(1)
    print(f"後端狀態：{health}\n")

    passed = 0
    for tid, kind, desc, run, check in TESTS:
        code, result = run()
        ok = False
        try:
            ok = bool(check(code, result))
        except (KeyError, TypeError):
            ok = False
        passed += ok
        print(f"[{'PASS' if ok else 'FAIL'}] {tid} {kind}｜{desc}")
        print("       → " + json.dumps(result, ensure_ascii=False)[:300] + "\n")

    print(f"結果：{passed}/{len(TESTS)} 通過")
    sys.exit(0 if passed == len(TESTS) else 1)


if __name__ == "__main__":
    main()
