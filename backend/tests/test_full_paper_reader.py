import unittest
from unittest.mock import AsyncMock, patch

import app


class FullPaperReaderTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_all_paper_chunks(self):
        responses = [
            [{"status": "success", "paper_id": "123", "content": "Intro ", "next_start": 6, "is_truncated": True}],
            [{"status": "success", "paper_id": "123", "content": "body", "next_start": None, "is_truncated": False}],
        ]

        with patch("app.call_mcp_tool", new=AsyncMock(side_effect=responses)) as mock_call:
            text = await app.read_full_paper("123")

        self.assertEqual(text, "Intro body")
        self.assertEqual(mock_call.await_count, 2)

    def test_builds_structured_paper_preview(self):
        text = "# **Paper Title**\n\n## **Abstract**\n\nThis is the first paragraph.\n\nThis is the second paragraph.\n\n## **1. Introduction**\n\nThis intro paragraph."
        html = app.build_paper_preview_html(text)
        self.assertIn("<h1>", html)
        self.assertIn("Paper Title", html)
        self.assertIn("<h2>", html)
        self.assertIn("Abstract", html)
        self.assertIn("<p>", html)
        self.assertIn("This is the first paragraph.", html)


if __name__ == "__main__":
    unittest.main()
