# -*- coding: utf-8 -*-
"""
快速單元測試：金鑰格式檢查與店家排名攔截（不用啟動後端、不呼叫 AI）

執行方式（在 02_code/ 底下）：
    python -m unittest test_sensitive.py
"""

import unittest

from app import _clean_api_key, check_sensitive_keywords


class TestApiKey(unittest.TestCase):
    def test_new_key_with_dot_is_accepted(self):
        self.assertEqual(_clean_api_key("AQ.Ab8RN6abc_DEF-123"), "AQ.Ab8RN6abc_DEF-123")

    def test_old_key_is_accepted(self):
        self.assertEqual(_clean_api_key("AIzaSyA-1234567890_abc"), "AIzaSyA-1234567890_abc")

    def test_placeholder_and_bad_key_rejected(self):
        self.assertEqual(_clean_api_key("your_gemini_api_key_here"), "")
        self.assertEqual(_clean_api_key("請填入你的金鑰"), "")
        self.assertEqual(_clean_api_key("abc def ghi jkl"), "")


class TestStoreRanking(unittest.TestCase):
    BLOCKED = [
        "哪家粄條最好吃",
        "哪家粄條最好吃？",
        "苗栗哪一間薑絲炒大腸比較好吃？",
        "粄條推薦哪間店",
        "梅干扣肉推薦哪家？",
        "哪家最好吃",
        "最好吃的粄條是哪家",
    ]
    ALLOWED = [
        "粄條是什麼味道？",
        "梅干扣肉會很鹹嗎？",
        "公館有什麼特色美食？",
        "水晶餃好吃嗎？",
    ]

    def test_ranking_questions_blocked(self):
        for q in self.BLOCKED:
            with self.subTest(q=q):
                result = check_sensitive_keywords(q)
                self.assertIsNotNone(result)
                self.assertEqual(result[0], "store")

    def test_normal_questions_not_blocked(self):
        for q in self.ALLOWED:
            with self.subTest(q=q):
                self.assertIsNone(check_sensitive_keywords(q))


if __name__ == "__main__":
    unittest.main()
