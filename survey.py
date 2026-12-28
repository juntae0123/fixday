"""재측정은 python survey.py. 완료된 주별로 결과를 분리한다."""
from genrank import CACHE, SOURCE, fetch, latest, rows, summarize
import json
import re

CATEGORIES = [
    "products-home-appliances-major",
    "products-home-appliances-small",
    "products-home-vacuums",
    "products-home-air",
    "products-home-water-purifiers",
    "products-electronics-tvs", "products-home-bidets"
]
ITEMS = {"냉장고": "냉장고", "세탁기": "세탁기", "전기청소기": "청소기",
         "정수기": "정수기", "TV": "TV", "비데": "비데"}


def collect(week):
    available = {c["key"] for c in fetch("/categories", week)["categories"]}
    seen = set()
    for category in CATEGORIES:
        if category not in available:
            raise ValueError(category)
        qs = fetch(f"/categories/{category}/questions", week, limit=200)["questions"]
        for q in qs:
            slug = q["slug"]
            if q["status"] != "active" or q.get("region_id") or slug in seen:
                continue
            seen.add(slug)
            if not re.fullmatch("[a-zA-Z0-9_-]+", slug):
                raise ValueError("질문 주소 확인 필요")
            data = fetch(f"/questions/{slug}/results", week)
            answers = list(rows(data, week))
            items = [k for k, term in ITEMS.items() if term in q["text"]]
            print(category, q["text"], len(answers), sum(bool(a["hits"]) for a in answers), flush=True)
            yield dict(category=category, items=items, text=q["text"], week=week,
                       url=SOURCE+"/ko-kr/q/"+slug, answers=answers, slug=slug)


def report(questions):
    for group in ["전체", *CATEGORIES, "대상", *ITEMS]:
        answers = [a for q in questions if group == "전체" or q["category"] == group
                   or (group == "대상" and q["items"]) or group in q["items"]
                   for a in q["answers"]]
        print(group, summarize(answers))


def refresh(week):
    print("출처: GenRank.com", week, flush=True)
    questions = list(collect(week))
    report(questions)
    if not questions or any(not q["answers"] for q in questions):
        raise ValueError("질문 또는 유효 응답 누락")
    target = CACHE / f"{week}_survey.json"
    target.with_suffix(".tmp").write_text(json.dumps(questions, ensure_ascii=False), "utf8")
    target.with_suffix(".tmp").replace(target)


if __name__ == "__main__":
    refresh(latest())
