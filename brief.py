"""주간 원문에서 계산 품목에 쓸 통계와 소수의 인용만 추린다."""
import json
import re
from genrank import CACHE, ROOT, relevant, summarize
from report import breakdown
from survey import ITEMS


def snippet(answer):
    raw = answer["text"]
    chunks = []
    for line in raw.splitlines():
        # Preserve an actual contiguous substring, stopping at a citation or link.
        for phrase in re.split(r"(?<=[.!?])\s+|\[\d+\]|\]\(https?://[^)]+\)|[|*#\[\]]+", line):
            phrase = phrase.strip(" -\t")
            if len(phrase) < 5 or "http" in phrase:
                continue
            score = int(any(term in phrase for term in answer["hits"].values()))
            chunks.append((score, int(12 <= len(phrase) <= 90) + int(phrase.endswith((".", "!", "?"))), phrase))
    if not chunks:
        return raw[:70] + "…"
    text = max(chunks, key=lambda v: v[:2])[2]
    if len(text) > 98 or len(text.split()) > 18:
        pos = min((text.find(t) for t in answer["hits"].values() if t in text), default=0)
        start = text.rfind(" ", 0, max(0, pos - 28)) + 1
        end = min(start + 95, len(text))
        if end < len(text) and text.rfind(" ", start + 40, end) > start:
            end = text.rfind(" ", start + 40, end)
        return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")
    return text


def brief(questions):
    answer_list = [a for q in questions for a in q["answers"]]
    groups = []
    for q in questions:
        if not q["answers"]:
            continue
        examples = sorted(q["answers"], key=lambda a: (not relevant(a), not snippet(a).endswith("."), not a["brands"]))
        a = examples[0]
        groups.append({
            "question": q["text"], "url": q["url"], "model": a["model"],
            "products": list(dict.fromkeys(name for ans in q["answers"] for name in ans["brands"][:1]))[:3],
            "quote": snippet(a), "terms": list(a["hits"]) if relevant(a) else [],
            "counts": summarize(q["answers"]),
        })
    return {"counts": summarize(answer_list), "examples": groups}


BRANDS = {
    "lg": ("LG전자", ("LG", "LG전자")), "samsung": ("삼성전자", ("삼성", "삼성전자", "Samsung")),
    "roborock": ("로보락", ("로보락",)), "dyson": ("다이슨", ("다이슨",)),
    "coway": ("코웨이", ("코웨이",)), "skmagic": ("SK매직", ("SK매직",)),
    "novita": ("노비타", ("노비타",)), "blooming": ("블루밍", ("블루밍",)),
}


def brand_groups(questions):
    groups = {}
    for slug, (name, tokens) in BRANDS.items():
        selected = []
        for q in questions:
            answers = [a for a in q["answers"]
                       if any(b.strip() and b.split()[0] in tokens for b in a["brands"])]
            if answers:
                selected.append(q | {"answers": answers})
        answers = [a for q in selected for a in q["answers"]]
        if len(answers) >= 3:
            groups[slug] = dict(name=name, counts=summarize(answers),
                                questions=[dict(text=q["text"], url=q["url"]) for q in selected])
    return groups


def publish_local(week):
    data = json.loads((CACHE / f"{week}_survey.json").read_text("utf8"))
    scope = breakdown(data)
    for key in ("전체", "계산 품목 관련"):
        counts = brief(scope[key])["counts"]
        if not counts["전체"] or counts["언급"] * 2 > counts["전체"]:
            raise SystemExit(f"검토 필요 {key} {counts}")
    out = dict(week=week, source="GenRank.com", url="https://www.genrank.com/ko-kr",
               total=brief(scope["전체"])["counts"], questions=len(data),
               items={k: brief(scope[k]) | {"brands": brand_groups(scope[k])} for k in ITEMS})
    target = ROOT / "data" / "가전요약.json"
    target.with_suffix(".tmp").write_text(json.dumps(out, ensure_ascii=False, indent=2), "utf8")
    target.with_suffix(".tmp").replace(target)


if __name__ == "__main__":
    publish_local(sorted(CACHE.glob("*_survey.json"))[-1].name[:10])
