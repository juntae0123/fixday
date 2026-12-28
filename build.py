"""Render the public site into _site without copying any private input or credentials."""
import os
import secrets
import shutil
from pathlib import Path
from urllib.parse import urlsplit

site = urlsplit(os.getenv("SITE_URL", "https://juntae0123.github.io/fixday/"))
if site.scheme != "https" or not site.hostname or site.query or site.fragment:
    raise SystemExit("SITE_URL must be an HTTPS URL")
os.environ.update(FIXDAY_STATIC="1", FIXDAY_PRODUCTION="1", SITE_PREFIX=site.path.rstrip("/"))
os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))
os.environ.setdefault("ALLOWED_HOSTS", site.hostname)
import app
from django.test import Client


def main():
    if not app.snapshot():
        raise SystemExit("유효한 가전요약.json이 필요합니다.")
    dest = app.ROOT / "_site"
    dest.mkdir(exist_ok=True)
    client = Client(HTTP_HOST=site.netloc)
    urls = list(app.pages())
    for path in [*urls, "/sitemap.xml"]:
        response = client.get(path, secure=True)
        if response.status_code != 200 or b"csrfmiddlewaretoken" in response.content:
            raise RuntimeError(path)
        target = dest / path.lstrip("/")
        if path.endswith("/"):
            target = target / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(response.content)
    for old in (dest / "items").glob("**/index.html"):
        if "/" + old.parent.relative_to(dest).as_posix() + "/" not in urls:
            old.unlink()
    movie = app.ROOT / "video" / "고장난날_시연.mp4"
    published = dest / "demo" / "fixday.mp4"
    if movie.is_file():
        shutil.copyfile(movie, published)
    if not published.is_file():
        raise SystemExit("video/고장난날_시연.mp4 또는 _site에 gh-pages 체크아웃이 필요합니다.")
    shutil.copyfile(app.ROOT / "calculate.js", dest / "calculate.js")
    for slug in ["home", *app.CATALOG]:
        image = app.ROOT / "og" / (slug + ".png")
        (dest / "og").mkdir(exist_ok=True)
        shutil.copyfile(image, dest / "og" / image.name)
    (dest / ".nojekyll").touch()
    (dest / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " +
                                     site.geturl().rstrip("/") + "/sitemap.xml\n", "utf8")
    print(len(urls), "HTML pages", site.geturl())


if __name__ == "__main__":
    main()
