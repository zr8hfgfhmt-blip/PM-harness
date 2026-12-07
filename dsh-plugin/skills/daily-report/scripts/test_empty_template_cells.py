# -*- coding: utf-8 -*-
"""真实模板空单元格不得残留Word列表编号。"""
from __future__ import annotations

import unittest

import render_report


class EmptyTemplateCellTest(unittest.TestCase):
    LIST_CELL = (
        "<p class=MsoListParagraph style='mso-list:l0 level1 lfo1'>"
        "<![if !supportLists]><span style='font-family:Wingdings'>1.<span>&nbsp;</span>"
        "</span><![endif]><span style='font-size:10.5pt'>旧支持内容</span></p>"
    )

    def test_empty_cell_drops_list_markup_and_number(self):
        rendered = render_report.fill_cell(self.LIST_CELL, "")
        self.assertIn("&nbsp;", rendered)
        self.assertIn("font-size:10.5pt", rendered)
        for forbidden in ("mso-list", "supportLists", "Wingdings", "1.", "旧支持内容"):
            self.assertNotIn(forbidden, rendered)

    def test_nonempty_cell_keeps_font_size(self):
        rendered = render_report.fill_cell(self.LIST_CELL, "新的支持内容")
        self.assertIn("font-size:10.5pt", rendered)
        self.assertIn("新的支持内容", rendered)


if __name__ == "__main__":
    unittest.main()
