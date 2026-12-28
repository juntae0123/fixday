import json
import re
import subprocess
import unittest
from datetime import date
from django.test import Client

import app


class PublishTests(unittest.TestCase):
    def test_index(self):
        c = Client(HTTP_HOST="localhost")
        site = c.get("/sitemap.xml", secure=True).content.decode()
        titles = set()
        for url in app.pages():
            html = c.get(url, secure=True).content.decode()
            self.assertIn("https://localhost"+url, site)
            self.assertIn('property="og:image"', html)
            self.assertIn('name="description"', html)
            if url == "/demo/":
                self.assertIn("controls playsinline", html)
                self.assertIn("fixday.mp4", html)
                self.assertIn("GenRank.com", html)
                self.assertIn("계산기 열기", html)
                continue
            if url == "/":
                self.assertIn('href="/demo/"', html)
            self.assertIn('환급 계산 예시', html)
            self.assertIn('class="amount"', html)
            self.assertIn('GenRank.com', html)
            title = re.search("<title>(.+?)</title>", html)[1]
            self.assertNotIn(title, titles)
            titles.add(title)
            if url.startswith('/items/'):
                item = app.CATALOG[url.split("/")[2]][0]
                self.assertIn(item, title)
                if not app.snapshot()["items"].get(item,{}).get("counts",{}).get("전체"):
                    self.assertIn("전체 가전 집계", html)
        self.assertEqual(c.get("/items/invalid/").status_code,404)
        self.assertEqual(c.get("/items/fridge/invalid/").status_code,404)

    def test_js_parity(self):
        fixtures = []
        for name in app.PRODUCTS:
            for change in [{}, {"made": ""}, {"fault":"on"}, {"parts":"10"},
                           {"warranty":"6"}, {"status":"미확인"}, {"status":"수리 가능"},
                           {"made":"2020-02", "bought":"2020-02-29"}, {"made":"2018"},
                           {"delivered":"2023-01-31"}, {"price":"999999999999"}]:
                for today in ["2023-03-01", "2023-12-01", "2023-12-02",
                              "2026-12-28", "2029-11-30", "2029-12-01"]:
                    p = dict(app.SAMPLE, item=name) | change
                    r = app.calculate(p, date.fromisoformat(today))
                    fixtures.append([p,today,[r["amount"],r["days"],r["months"],r["parts_end"],r["warranty_end"]]])
        source = """
const {compute}=require('./calculate.js');
const [rules,cases]=JSON.parse(require('fs').readFileSync(0,'utf8'));
for(const [p,d,expected] of cases){
 const r=compute(p,rules,d);
 require('assert').deepStrictEqual([r.amount,r.days,r.months,r.end,r.warranty],expected);
}
console.log(cases.length);
"""
        result=subprocess.run(["node","-e",source],input=json.dumps([app.RULES,fixtures],default=str),
                              text=True,stdout=subprocess.PIPE,check=True,cwd=app.ROOT)
        self.assertEqual(int(result.stdout),len(fixtures))
