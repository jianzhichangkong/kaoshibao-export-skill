import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skills" / "kaoshibao-export" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import decode_to_md  # noqa: E402


MOCK_EXPORT = {
    "title": "示例测试题库",
    "paperId": "000000",
    "total": 3,
    "loaded": 3,
    "fonts": ["mock_font"],
    "types": {"1": "单选题", "2": "多选题", "3": "判断题"},
    "items": [
        {
            "idx": 1,
            "id": "101",
            "qtype": "1",
            "question": "以下哪一项是&quot;甲乙&quot;测试?",
            "options": '[{"Key":"A","Value":"选项一"},{"Key":"B","Value":"选项二"}]',
            "answer": "A",
            "analysis": "<p>这是一条<strong>公开</strong>解析。</p>",
            "special_font": "mock_font",
        },
        {
            "idx": 2,
            "id": "102",
            "qtype": "3",
            "question": "绝句通常由四句组成。",
            "options": '[{"Key":"A","Value":"正确"},{"Key":"B","Value":"错误"}]',
            "answer": "A",
            "analysis": "",
            "special_font": "mock_font",
        },
        {
            "idx": 3,
            "id": "103",
            "qtype": "2",
            "question": "多选示例题。",
            "options": '[{"Key":"A","Value":"甲"},{"Key":"B","Value":"乙"},{"Key":"C","Value":"丙"}]',
            "answer": "AC",
            "analysis": "",
            "special_font": "",
        },
    ],
}


class DecodeToMdTests(unittest.TestCase):
    def test_standard_markdown_and_font_decoding(self):
        font_maps = {"mock_font": {"甲": "格", "乙": "律"}}
        md, warnings = decode_to_md.generate_markdown(MOCK_EXPORT, font_maps=font_maps)
        self.assertEqual(warnings, [])
        self.assertIn('# 示例测试题库', md)
        self.assertIn('### 1. 【单选题】以下哪一项是"格律"测试?', md)
        self.assertIn("**解析**：这是一条公开解析。", md)
        self.assertIn("**答案**：正确", md)
        self.assertNotIn("<p>", md)
        self.assertNotIn("&quot;", md)

    def test_fold_answers_and_group_by_type(self):
        md, _ = decode_to_md.generate_markdown(
            MOCK_EXPORT, font_maps={}, group_by_type=True, fold_answers=True
        )
        self.assertIn("## 单选题（1 题）", md)
        self.assertIn("## 多选题（1 题）", md)
        self.assertIn("## 判断题（1 题）", md)
        self.assertIn("<details>", md)
        self.assertIn("<summary>查看答案</summary>", md)

    def test_find_default_base_font_fallback(self):
        existing = str(Path(__file__).resolve())
        found = decode_to_md.find_default_base_font(("/nonexistent/msyh.ttc", existing))
        self.assertEqual(found, Path(existing))
        missing = decode_to_md.find_default_base_font(("/nonexistent/a.ttc", "/nonexistent/b.ttc"))
        self.assertIsNone(missing)


if __name__ == "__main__":
    unittest.main()
