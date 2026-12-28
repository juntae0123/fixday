"""가정용 신품의 부품 미보유 합의 기준. 네트워크나 웹 프레임워크에 의존하지 않는다."""
import json
import re
from calendar import monthrange
from datetime import date
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "data/기준.json").read_text("utf-8"))
PRODUCTS = RULES["품목"]


def manufacture(label):
    """제품에 실제 찍힌 정밀도 그대로 YYYY, YYYY-MM, YYYY-MM-DD를 받는다."""
    if re.fullmatch(r"[0-9]{4}", label):
        return date(int(label), 12, 31)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}", label):
        y, m = map(int, label.split("-"))
        return date(y, m, monthrange(y, m)[1])
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", label):
        raise ValueError("제조일 표시를 확인해 주세요.")
    return date.fromisoformat(label)


def shift(d, months):
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def estimate(item, bought, price, status, as_of, made="", delivered=None,
             warranty=0, parts=0, normal=True):
    """as_of는 오늘 접수하는 경우 오늘 날짜. warranty와 parts는 보증서에 표시된 연수."""
    start = delivered or bought
    if item not in PRODUCTS or status not in ("부품 없음", "수리 가능", "미확인"):
        raise ValueError("품목과 수리 상태를 확인해 주세요.")
    if type(price) is not int or price <= 0 or not bought <= start <= as_of:
        raise ValueError("구입가와 구입일, 인도일 순서를 확인해 주세요.")
    if any(type(n) is not int or n < 0 for n in (warranty, parts)):
        raise ValueError("보증서 기간은 0 이상의 정수로 입력해 주세요.")
    rule = PRODUCTS[item]
    life = max(rule["부품년"], parts) * 12
    end = shift(start, max(rule["보증년"], warranty) * 12)
    months = (as_of.year - start.year) * 12 + as_of.month - start.month
    months -= int(shift(start, months) > as_of)
    result = dict(warranty_end=end, parts_end=None, days=None, amount=None,
                  months=months, life=life, reason="", core=rule.get("핵심부품"),
                  core_end=shift(start, rule["핵심보증년"] * 12) if "핵심보증년" in rule else None)
    if made:
        origin = manufacture(made)
        # 연도·월까지만 표시되면 법정 간주일은 인도일 뒤일 수 있다.
        if made > start.isoformat()[:len(made)]:
            raise ValueError("제조 시점이 인도일보다 늦어요.")
        result["parts_end"] = shift(origin, life)
        result["days"] = (result["parts_end"] - as_of).days
    if status != "부품 없음":
        result["reason"] = status
    elif not made:
        result["reason"] = "제조일 확인"
    elif result["days"] < 0:
        result["reason"] = "부품보유기간 경과"
    elif bought < date.fromisoformat(RULES["과거기준검토일"]):
        result["reason"] = "구기준 확인"
    elif not normal:
        result["reason"] = "고장 원인 확인"
    elif as_of <= end:
        result.update(reason="교환 또는 구입가 환급", amount=price)
    else:
        # 정수 연산. 원 미만은 최종 결과에서만 버린다.
        numerator = 100 * max(0, life - months) + RULES["가산율퍼센트"] * life
        result.update(reason="월할 환급", amount=price * numerator // (100 * life))
    return result
