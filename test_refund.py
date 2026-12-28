import unittest
from datetime import date as D
from refund import estimate, manufacture, shift, PRODUCTS


def calc(**changes):
    args = dict(item="세탁기", bought=D(2020, 4, 1), price=840000,
                status="부품 없음", as_of=D(2024, 4, 1), made="2020-03")
    return estimate(**(args | changes))


class RefundTests(unittest.TestCase):
    def test_monthly(self):
        self.assertEqual(calc()["amount"], 360000 + 84000)
        self.assertEqual(calc(as_of=D(2024, 3, 31))["amount"], 454000)

    def test_parts_boundary(self):
        last = calc(as_of=D(2027, 3, 31))
        self.assertEqual((last["days"], last["amount"]), (0, 94000))
        self.assertIsNone(calc(as_of=D(2027, 4, 1))["amount"])

    def test_warranty_boundary(self):
        self.assertEqual(calc(as_of=D(2021, 4, 1))["amount"], 840000)
        self.assertEqual(calc(as_of=D(2021, 4, 2))["amount"], 804000)

    def test_delivery(self):
        self.assertEqual(calc(delivered=D(2020, 5, 1), as_of=D(2021, 4, 2))["amount"], 840000)

    def test_label(self):
        self.assertEqual(manufacture("2020-02"), D(2020, 2, 29))
        self.assertEqual(manufacture("2020"), D(2020, 12, 31))
        self.assertEqual(calc(made="2020-04")["parts_end"], D(2027, 4, 30))
        self.assertEqual(shift(D(2020, 2, 29), 12), D(2021, 2, 28))

    def test_no_claim(self):
        for change in [dict(made=""), dict(status="미확인"), dict(status="수리 가능"), dict(normal=False)]:
            self.assertIsNone(calc(**change)["amount"])

    def test_contract(self):
        self.assertEqual(calc(parts=8)["amount"], 504000)
        self.assertEqual(calc(warranty=5)["amount"], 840000)
        self.assertEqual(calc(parts=1)["life"], 84)

    def test_old(self):
        self.assertEqual(calc(item="냉장고", bought=D(2018, 2, 27), made="2018-02-21")["reason"], "구기준 확인")
        self.assertEqual(calc(item="냉장고", bought=D(2018, 2, 28), made="2018-02-21")["life"], 108)

    def test_invalid(self):
        for change in [dict(made="2020-04-02"), dict(made="2020-13"), dict(price=0),
                       dict(as_of=D(2019, 1, 1)), dict(item="기타"), dict(price=1.5)]:
            with self.assertRaises(ValueError):
                calc(**change)

    def test_all_items(self):
        for item in PRODUCTS:
            self.assertEqual(calc(item=item, as_of=D(2020, 4, 1))["amount"], 840000)

    def test_round_once(self):
        self.assertEqual(calc(price=100001)["amount"], 52857)

    def test_end_of_month(self):
        self.assertEqual(calc(bought=D(2020, 4, 30), as_of=D(2021, 2, 28))["months"], 10)
