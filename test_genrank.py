import unittest
from genrank import classify, rows, summarize, relevant, excerpt

WEEK = "2026-12-27"


def response(text="수리 가능", status="ok", week=WEEK, model="a"):
    return dict(model_id=model, status=status, week_start=week, response_text=text)


def collect(*responses):
    return list(rows(dict(week_start=WEEK, models=[], responses=responses), WEEK))


class SurveyTests(unittest.TestCase):
    def test_spelling(self):
        for word in ["A/S망", "AS는", "A.S.", "A／S", "사후 서비스", "서비스센터", "에이에스", "애프터서비스"]:
            with self.subTest(word=word):
                self.assertIn("AS", classify(word))

    def test_noise(self):
        for phrase in ["정수리", "독수리", "보증금", "ASUS", "BASS", "as well as", "수리적",
                       "냉장고 https://example.org/AS/보증"]:
            self.assertFalse(classify(phrase))

    def test_multiple_matches(self):
        answer = collect(response("수리 수리 / AS / 부품 보유 기간 9년, 무상 보증"),
                         response("가격", model="b"))
        self.assertEqual(summarize(answer),
                         {"전체": 2, "언급": 1, "비율": 50.0, "관련": 1, "관련률": 50.0, "수리": 1, "AS": 1,
                          "부품": 1, "보증": 1, "보유기간": 1})

    def test_context(self):
        for text in ["분리한 부품을 세척해요", "부품이 많아요"]:
            self.assertFalse(relevant(collect(response(text))[0]))
        for text in ["부품을 쉽게 구매해요", "교체용 부품은 단종됐어요", "부품 수급이 좋습니다"]:
            a = collect(response(text))[0]
            self.assertTrue(relevant(a))
            self.assertEqual(excerpt(a), text)

    def test_not_a_period(self):
        self.assertNotIn("보유기간", classify("핵심 부품 무상 보증 10년"))
        self.assertNotIn("보유기간", classify("부품 수급이 쉽다."))

    def test_skip(self):
        result = collect(response(status="failed"), response(status="empty"), response("  "),
                         response(week="2026-12-20"), response(None))
        self.assertEqual(result, [])
        self.assertIsNone(summarize(result)["비율"])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            collect(response(), response())

    def test_wrong_week(self):
        with self.assertRaises(ValueError):
            list(rows({"week_start": "2026-12-20"}, WEEK))
