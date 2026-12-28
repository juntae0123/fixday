r"""Local Django application. Run with .venv\Scripts\python.exe app.py"""
import os
import json
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from django.conf import settings

ROOT = Path(__file__).resolve().parent
PUBLIC = os.getenv("FIXDAY_PRODUCTION") == "1"
SECRET = os.getenv("SECRET_KEY") or ("" if PUBLIC else secrets.token_urlsafe(48))
HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "" if PUBLIC else "localhost,127.0.0.1").split(",") if h.strip()]
if not SECRET or not HOSTS or "*" in HOSTS:
    raise RuntimeError("Set SECRET_KEY and explicit ALLOWED_HOSTS")
settings.configure(
    SECRET_KEY=SECRET, CSRF_COOKIE_SECURE=PUBLIC, ROOT_URLCONF=__name__,
    ALLOWED_HOSTS=HOSTS, LANGUAGE_CODE="ko", TIME_ZONE="Asia/Seoul",
    MIDDLEWARE=["django.middleware.security.SecurityMiddleware",
                "django.middleware.csrf.CsrfViewMiddleware",
                "django.middleware.clickjacking.XFrameOptionsMiddleware"],
    TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates",
                "DIRS": [ROOT / "templates"]}],
)
from django.core.wsgi import get_wsgi_application
from django.http import HttpResponse, Http404, FileResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.utils.timezone import localdate
from refund import PRODUCTS, RULES, estimate, shift

STATUS = {"부품 없음": "부품이 없대요", "수리 가능": "고칠 수 있대요", "미확인": "아직 안 물어봤어요"}
SAMPLE = {"item": "세탁기", "brand": "예시전자", "price": "840,000",
          "bought": "2022-12-01", "made": "2022-11", "status": "부품 없음"}
REASONS = {
    "부품보유기간 경과": "예상 기한이 지났어요. 보증서에 더 긴 부품보유기간이 있는지 확인해 보세요.",
    "구기준 확인": "고시 개정 전 구매한 제품이에요. 적용할 가산율은 1372에 확인하세요.",
    "제조일 확인": "제품 뒷면이나 문 안쪽 라벨에서 제조일을 찾아 주세요. 산 날만으로는 부품보유기간을 알 수 없어요.",
    "수리 가능": "수리비와 부품비, 수리 후 보증기간을 먼저 물어보세요.",
    "미확인": "서비스센터에 수리 가능 여부와 부품 재고를 먼저 확인해 보세요.",
    "고장 원인 확인": "소비자 과실이라면 보증기간 안에도 수리비 상당액을 내고 교환하는 기준이 있어요. 고장 원인을 확인하세요.",
}


def calendar_file(item, end):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Fixday//KR//KO",
             "BEGIN:VEVENT", f"UID:{uuid4()}@fixday.local", "DTSTAMP:" + stamp,
             f"DTSTART;VALUE=DATE:{end:%Y%m%d}",
             f"DTEND;VALUE=DATE:{end + timedelta(days=1):%Y%m%d}",
             f"SUMMARY:{item} 부품보유 예상 만료일", "BEGIN:VALARM",
             "TRIGGER:-P30D", "ACTION:DISPLAY", "DESCRIPTION:부품 재고 확인",
             "END:VALARM", "END:VEVENT", "END:VCALENDAR", ""]
    return HttpResponse("\r\n".join(lines).encode(), content_type="text/calendar; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="parts.ics"'})


def calculate(params, today):
    item = params["item"]
    bought = date.fromisoformat(params["bought"])
    if not re.fullmatch(r"(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3}){1,3})", params["price"]):
        raise ValueError("가격은 원 단위 숫자로 적어 주세요.")
    price = int(params["price"].replace(",", ""))
    delivered = date.fromisoformat(params["delivered"]) if params.get("delivered") else bought
    years = [int(params.get(k) or 0) for k in ("warranty", "parts")]
    if max(years) > 99 or len(params.get("brand", "")) > 35:
        raise ValueError("보증 기간이나 브랜드를 확인해 주세요.")
    made = params.get("made", "").strip().replace(".", "-").replace("/", "-")
    r = estimate(item, bought, price, params["status"], today, made, delivered, *years,
                 normal=not params.get("fault"))
    r["advice"] = REASONS.get(r["reason"])
    r["price"] = f"{price:,}"
    r["warranty_years"] = max(years[0], PRODUCTS[item]["보증년"])
    r["parts_years"] = r["life"] // 12
    r["remaining"] = max(0, r["life"] - r["months"])
    r["can_save"] = r["days"] is not None and r["days"] >= 0
    r["amount_display"] = f'{r["amount"]:,}' if r["amount"] is not None else ""
    name = (params.get("brand", "").strip() + " " + item).strip()
    intro = f"안녕하세요. {bought}에 {price:,}원에 구입한 {name} 수리 건으로 문의드립니다."
    if r["amount"] is not None:
        action = ("제품 교환 또는 구입가 환급" if r["reason"].startswith("교환")
                  else "정액 감가상각 잔액에 구입가의 10%를 더한 환급")
        body = (f" 정상 사용 중 고장이 발생했고 부품이 없어 수리가 어렵다고 안내받았습니다. "
                f"제조 표시 {made} 기준으로 부품보유 예상 기한은 {r['parts_end']}입니다. "
                f"소비자분쟁해결기준 별표 Ⅱ 5. ① 5)에 따라 {action}을 검토해 주세요. "
                f"예상 환급액은 {r['amount_display']}원입니다. 적용 기준과 처리 절차를 서면으로 부탁드립니다.")
    elif params["status"] == "수리 가능":
        body = " 수리가 가능하다고 들었습니다. 부품비 포함 견적, 무상수리 대상 여부와 수리 후 보증기간을 알려 주세요."
    else:
        body = " 해당 모델의 제조일과 부품보유기간, 수리 가능 여부를 확인해 주세요. 부품이 없다면 그 사유와 교환·환급 기준을 서면으로 부탁드립니다."
    r["letter"] = intro + body
    return r


CATALOG = {
    "fridge": ("냉장고", 1620000), "washer": ("세탁기", 840000),
    "tv": ("TV", 1080000), "microwave": ("전자레인지", 168000),
    "vacuum": ("전기청소기", 420000), "humidifier": ("가습기", 126000),
    "water-purifier": ("정수기", 756000), "fan": ("선풍기", 90000),
    "electric-mat": ("전기장판", 120000), "oven": ("전기오븐", 360000),
    "bidet": ("비데", 288000),
}
SLUGS = {v[0]: k for k, v in CATALOG.items()}
BASE = os.getenv("SITE_PREFIX", "").rstrip("/")
STATIC = os.getenv("FIXDAY_STATIC") == "1"


def snapshot():
    try:
        data = json.loads((ROOT / "data/가전요약.json").read_text("utf8"))
        date.fromisoformat(data["week"])
        if data["total"]["전체"] <= 0 or not isinstance(data["items"], dict):
            return {}
        if not 0 <= data["total"]["보유기간"] <= data["total"]["전체"]:
            return {}
        return data
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def pages():
    yield "/"
    yield "/demo/"
    data = snapshot().get("items", {})
    for slug, (name, _) in CATALOG.items():
        yield f"/items/{slug}/"
        for brand in data.get(name, {}).get("brands", {}):
            yield f"/items/{slug}/{brand}/"


def absolute(request, path):
    return request.build_absolute_uri(BASE + path)


def sitemap(request):
    urls = "".join(f"<url><loc>{absolute(request, p)}</loc></url>" for p in pages())
    return HttpResponse(f'<?xml version="1.0" encoding="UTF-8"?>'
                        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        content_type="application/xml")


def card(request, slug):
    if slug not in (*CATALOG, "home") or not (ROOT / "og" / f"{slug}.png").exists():
        raise Http404
    return FileResponse((ROOT / "og" / f"{slug}.png").open("rb"), content_type="image/png")


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def home(request, slug=None, maker=None):
    if slug and slug not in CATALOG:
        raise Http404
    today = localdate()
    demo = request.method != "POST"
    product, price = CATALOG[slug or "washer"]
    data = snapshot()
    stats = data.get("items", {})
    group = stats.get(product, {}).get("brands", {}).get(maker)
    if maker and not group:
        raise Http404
    brand = group["name"] if group else ""
    label = (brand + " " + product).strip()
    rule = PRODUCTS[product]
    sample = dict(SAMPLE, item=product, brand=brand or "예시전자", price=f"{price:,}",
                  bought=shift(today.replace(day=1), -48).isoformat(),
                  made=shift(today, -49).strftime("%Y-%m"))
    p = sample if demo else request.POST
    title = (f'{label} 부품보유기간 {rule["부품년"]}년과 환급 계산기' if slug else "가전 부품이 없을 때 환급 계산기")
    description = (f'{label}의 완제품 보증은 {rule["보증년"]}년, 부품보유기간은 제조일부터 {rule["부품년"]}년입니다. '
                   if slug else "가전 11종의 부품보유기간과 예상 환급액을 확인하세요. ")
    ctx = dict(demo=demo, form={"item": product, "brand": brand, "status": "부품 없음"} if demo else p,
               today=today.isoformat(), items=PRODUCTS, options=STATUS, rules=RULES,
               sources=list(RULES["출처"].items())[:6], example=sample, total=data.get("total"),
               week=data.get("week"), missing=not data, question_count=data.get("questions"),
               prefix=BASE, static_site=STATIC, slugs=SLUGS, maker=group, page_item=product,
               slug=slug, label=label, rule=rule, title=title+" | 고장 난 날",
               description=description+"계산 예시, 제조사 문의 글과 AI 답변의 수리 언급을 확인하세요.",
               canonical=absolute(request, request.path),
               image=absolute(request, f"/og/{slug or 'home'}.png"))
    try:
        r = calculate(p, today)
    except (KeyError, ValueError, OverflowError) as exc:
        ctx["error"] = str(exc) if str(exc).endswith(("요.", "다.")) else "날짜와 금액, 품목을 다시 확인해 주세요."
        return render(request, "home.html", ctx, status=400)
    if p.get("save") and r["can_save"]:
        return calendar_file(p["item"], r["parts_end"])
    ctx.update(r=r, item=p["item"], values=p, brand=p.get("brand", ""), ai=stats.get(p["item"]),
               item_slug=SLUGS[p["item"]],
               question=f'이 {p["item"]} 모델은 제조일로부터 몇 년 동안 수리용 부품을 보유하나요? 보유기간 안에 부품이 없으면 교환이나 환급은 어떻게 되나요?')
    return render(request, "home.html", ctx)


def demo_page(request):
    media = BASE + "/demo/" if STATIC else "https://juntae0123.github.io/fixday/demo/"
    return render(request, "demo.html", {
        "prefix": BASE, "media": media,
        "canonical": absolute(request, "/demo/"), "image": absolute(request, "/og/washer.png"),
    })


urlpatterns = [path("", home), path("demo/", demo_page), path("items/<slug:slug>/", home),
               path("items/<slug:slug>/<slug:maker>/", home),
               path("sitemap.xml", sitemap), path("og/<slug:slug>.png", card)]
application = get_wsgi_application()
if __name__ == "__main__":
    from waitress import serve
    serve(application, host=os.getenv("BIND_HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8765")))
