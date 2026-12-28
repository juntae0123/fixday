import unittest
from unittest.mock import patch
from datetime import date
from pathlib import Path
import app
from django.test import Client


@patch("app.localdate", return_value=date(2026, 12, 28))
class PageTests(unittest.TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")

    def post(self, **args):
        return self.client.post("/", app.SAMPLE | args)

    def test_initial(self, _):
        html = self.client.get("/").content.decode()
        self.assertIn("계산 예시", html)
        self.assertIn("444,000", html)
        self.assertNotIn("grk_", html)

    def test_letter(self, _):
        html = self.post(brand="<b>브랜드</b>").content.decode()
        self.assertIn("&lt;b&gt;브랜드&lt;/b&gt;", html)
        self.assertIn("444,000원입니다", html)
        self.assertIn("2029.11.30", html)
        self.assertIn("6개 중 1개", html)
        self.assertNotIn("grk_", html)

    def test_calendar(self, _):
        f = self.post(save="1")
        self.assertIn("text/calendar", f["Content-Type"])
        self.assertIn(b"DTSTART;VALUE=DATE:20291130\r\nDTEND;VALUE=DATE:20291201", f.content)
        self.assertIn(b"TRIGGER:-P30D", f.content)
        self.assertNotIn(b"840", f.content.split(b"SUMMARY:")[-1])

    def test_bad(self, _):
        for pair in [dict(bought="2027-01-01"),dict(made="2026-14"),dict(price="10,00"),dict(item="기타")]:
            self.assertEqual(self.post(**pair).status_code,400)

    def test_no_refund(self, _):
        for pair in [dict(made=""),dict(status="수리 가능"),dict(status="미확인"),dict(fault="on")]:
            self.assertNotIn("444,000",self.post(**pair).content.decode())

    def test_missing_ai(self, _):
        with patch.object(Path, "read_text", side_effect=OSError):
            html = self.post().content.decode()
            self.assertIn("불러오지",html)
            self.assertIn("444,000",html)

    def test_no_key_route(self, _):
        for target in ["/.env","/.cache/calls.json","/data/가전요약.json"]:
            self.assertEqual(self.client.get(target).status_code,404)
