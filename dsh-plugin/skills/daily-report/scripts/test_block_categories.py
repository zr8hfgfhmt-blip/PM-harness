# -*- coding: utf-8 -*-
"""Block问题细节状态中文化、合并、排序和换行测试。"""
from __future__ import annotations

import unittest

import render_report


class BlockCategoryTest(unittest.TestCase):
    def test_html_numbered_lines_and_chinese_description(self):
        cats = {"MMI Test": 1, "SS (Supplementary Service)": 1}
        self.assertEqual(
            "1. 工程测试问题：1个<br>2. 补充业务问题：1个",
            render_report.cat_text(cats),
        )

    def test_console_uses_newlines(self):
        cats = {"Key map": 2, "FM Radio-APP": 1}
        self.assertEqual(
            "1. 按键问题：2个\n2. 收音机问题：1个",
            render_report.cat_text(cats, html=False),
        )

    def test_same_chinese_category_is_merged(self):
        cats = {"VPN": 2, "VoWiFi-Telecom": 3}
        self.assertEqual(
            "1. 网络/连接问题：5个",
            render_report.cat_text(cats),
        )

    def test_unknown_english_is_hidden(self):
        self.assertEqual(
            "1. 其他软件问题：4个",
            render_report.cat_text({"Unknown Component": 4}),
        )

    def test_custom_mapping_overrides_rules(self):
        self.assertEqual(
            "1. 专项功能问题：1个",
            render_report.cat_text({"MMI Test": 1}, {"MMI Test": "专项功能问题"}),
        )


if __name__ == "__main__":
    unittest.main()
