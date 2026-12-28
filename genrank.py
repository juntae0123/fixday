"""GenRank API v2. Run locally on the server. No key or raw data goes to the client."""
import json
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).parent
CACHE = ROOT / ".cache"
SOURCE = "https://www.genrank.com"
TERMS = {
    "수리": r"(?<![정독])수리(?!남|학|적)|고쳐|고치[는기]|수선|리페어",
    "AS": r"(?<![a-zA-Z0-9])(?:AS|[aA]\s*[./／-]\s*[sS]|A\s+S)(?![a-zA-Z0-9])|에이에스|(?:사후|애프터|에프터)\s*(?:관리|서비스|지원)|서비스\s*센터",
    "부품": r"부품",
    "보증": r"보증(?!금)|워런티|무상\s*보장",
    "보유기간": r"부품.{0,12}(?:보유|보관|공급|수급|확보).{0,10}(?:[기연]간|기한|연수|년|개월)|부품\s*보유\s*기간",
}


def classify(text):
    text = re.sub(r'https?://[^\s)]+', '', text)
    return {k: m.group() for k, regex in TERMS.items() if (m := re.search(regex, text))}


def rows(data, week):
    if data["week_start"] != week:
        raise ValueError("측정 주 불일치")
    models = {m["model_id"]: m["name"] for m in data["models"]}
    seen = set()
    for entry in data["responses"]:
        raw = (entry.get("response_text") or "").strip()
        model = entry["model_id"]
        if entry["status"] != "ok" or not raw or entry.get("week_start", week) != week:
            continue
        if model in seen:
            raise ValueError("같은 주·질문의 모델 중복")
        seen.add(model)
        yield dict(model=models.get(model, model), text=raw, hits=classify(raw),
                   brands=[b["name"] for b in entry.get("entities", []) if b.get("role") == "answer"])


def relevant(answer):
    """부품을 언급했지만 단순한 구조·세척 설명뿐인 경우를 구별한다."""
    hits = answer["hits"]
    if not hits or set(hits) != {"부품"}:
        return bool(hits)
    return bool(re.search(r"부품.{0,18}(?:교체|조달|수급|단종|공급|재고|확보|보유|구매|구입|비용)"
                          r"|(?:교체|수급|예비|단종|여분|호환|구매|구입).{0,8}부품", answer["text"]))


def excerpt(answer, size=112):
    """기호를 바꾸지 않고 원문에서 첫 일치 전후의 짧은 구절을 가져온다."""
    raw = answer["text"]
    hits = answer["hits"]
    for key in ("보유기간", "수리", "AS", "보증", "부품"):
        if key not in hits:
            continue
        for line in raw.splitlines():
            if key in classify(line):
                pos = line.find(hits[key])
                start = max(0, pos - 36)
                return line[start:start + size].strip()
    return ""


def summarize(answers):
    n = len(answers)
    count = sum(bool(a["hits"]) for a in answers)
    meaningful = sum(relevant(a) for a in answers)
    details = Counter(k for a in answers for k in a["hits"])
    return {"전체": n, "언급": count, "비율": round(100 * count / n, 1) if n else None,
            "관련": meaningful, "관련률": round(100 * meaningful / n, 1) if n else None,
            **{k: details[k] for k in TERMS}}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(path, week=None, **params):
    CACHE.mkdir(exist_ok=True)
    if week:
        date.fromisoformat(week)
        if not re.fullmatch(r"[a-zA-Z0-9_/-]+", path):
            raise ValueError("지원하지 않는 경로")
        dest = CACHE / (week + path.replace("/", "_") + ".json")
        if dest.exists():
            return json.loads(dest.read_text("utf8"))
    stamp = CACHE / "calls.json"
    calls = json.loads(stamp.read_text()) if stamp.exists() else []
    calls = [t for t in calls if time.time() - t < 61]
    if len(calls) >= 10:
        time.sleep(max(0, 61 - (time.time() - calls[-10])))
    stamp.write_text(json.dumps(calls + [time.time()]))
    lines = (ROOT / ".env").read_text("utf-8-sig").splitlines()
    key = next((s.split("=", 1)[1].strip() for s in lines if s.startswith("GENRANK_API_KEY=")), "")
    if not re.fullmatch(r"grk_[0-9a-zA-Z_-]+", key):
        raise ValueError(".env 형식 확인 필요")
    if path.endswith(('/results', '/rankings')) and week:
        params['week'] = week
    url = SOURCE + "/api/v2" + path + "?" + urlencode(dict(language="ko", **params))
    request = Request(url, headers={"Authorization": "Bearer " + key})
    with build_opener(NoRedirect).open(request, timeout=25) as r:
        data = json.load(r)
    if week:
        if data.get("week_start", week) != week:
            raise ValueError("요청 주와 결과 주 불일치")
        dest.write_text(json.dumps(data, ensure_ascii=False), "utf8")
    return data


def latest():
    runs = fetch("/runs")["runs"]
    return max(r["week_start"] for r in runs if r["status"] == "completed"
               and r["scope"] == "national" and r["language"] == "ko")


if __name__ == "__main__":
    week = latest()
    print(week)
    categories = fetch("/categories", week)["categories"]
    for c in categories:
        if re.search("가전|청소기|정수기|TV|텔레비전|냉장고|세탁기", c["name_ko"]):
            print(c["key"], c["name_ko"], c["questions"])
