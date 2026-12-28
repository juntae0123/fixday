"""주별 집계표만 기록한다. 응답 원문은 .cache 밖으로 내보내지 않는다."""
import json
from genrank import CACHE, ROOT, SOURCE, summarize
from survey import CATEGORIES, ITEMS


def breakdown(questions):
    by_category = {c: [q for q in questions if q["category"] == c] for c in CATEGORIES}
    by_item = {i: [q for q in questions if i in q["items"]] for i in ITEMS}
    return {"전체": questions, **by_category, "계산 품목 관련": [q for q in questions if q["items"]], **by_item}


def line(label, qs):
    counts = summarize([a for q in qs for a in q["answers"]])
    pct = f'{counts["비율"]:.1f}%' if counts["전체"] else "—"
    related = f'{counts["관련"]} ({counts["관련률"]:.1f}%)' if counts["전체"] else "—"
    return (f'| {label} | {len(qs)} | {counts["전체"]} | {counts["언급"]} | {pct} | {related} | '
            f'{counts["수리"]} | {counts["AS"]} | {counts["부품"]} | {counts["보증"]} | {counts["보유기간"]} |')


def build(week):
    questions = json.loads((CACHE / f"{week}_survey.json").read_text("utf8"))
    cats = json.loads((CACHE / f"{week}_categories.json").read_text("utf8"))["categories"]
    names = {c["key"]: c["name_ko"] for c in cats}
    table = ["| 범위 | 질문 | 유효 답변 | 언급 | 비율 | 수리 관련 | 수리 | AS | 부품 | 보증 | 부품보유기간 |",
             "|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|"]
    result = [f"# 가전 추천 답변에서 수리 정보를 얼마나 볼 수 있을까", "",
              f"출처: [GenRank.com]({SOURCE}/ko-kr) · 한국 전국 · {week} 시작 주 · [조회 방식]({SOURCE}/data/api)",
              "", "주간 원문이 있는 정상 응답만 집계했다. 같은 질문의 같은 모델은 한 번 센다. "
              "수리, AS, 부품, 보증 중 하나 이상을 언급한 답을 ‘언급’으로 센다. 한 답이 여러 열에 해당할 수 있다. "
              "‘수리 관련’은 부품만 나온 답에서 교체·수급 등 맥락이 없는 경우를 뺀 값이다. 부품보유기간은 부품 보유·공급 등의 기간을 직접 거론했는지 따로 센다.",
              "", "가전 고르기와 관련된 7개 카테고리에서 활성 질문을 모두 포함했다. 수리업체·렌탈 전문 카테고리는 제외했다. "
              "‘계산 품목 관련’은 질문에 해당 품목명이 나온 경우로 좁혔다. "
              "김치냉장고, 세탁건조기, 이동식 TV와 모니터를 함께 묻는 질문도 포함하므로 각 질문의 범위를 확인해야 한다.",
              "", *table]
    for k, qs in breakdown(questions).items():
        label = f"[{names[k]}]({SOURCE}/ko-kr/c/{k})" if k in names else k
        result.append(line(label, qs))
    result.extend(["", "## 질문별 원문 링크", "", *table])
    for q in questions:
        result.append(line(f'[{q["text"]}]({q["url"]})', [q]))
    result.extend(["", "질문 링크는 최신 에디션으로 바뀔 수 있다. 이 표는 제목 아래의 측정 주를 기준으로 한다. "
                   "제품 성능이나 실제 사후서비스 품질을 평가하는 통계로 쓸 수 없다. 단어가 있어도 구체적인 수리 조건을 설명하지 않을 수 있다.", ""])
    return "\n".join(result)


if __name__ == "__main__":
    week = sorted(CACHE.glob("*_survey.json"))[-1].name[:10]
    path = ROOT / "docs" / f"가전답변-{week}.md"
    path.write_text(build(week), "utf8")
    print(path)
