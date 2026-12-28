"""완료된 최신 주를 검증한 뒤에만 화면 데이터를 교체한다."""
import sys
from urllib.error import HTTPError
from genrank import ROOT, latest
from survey import refresh
from report import build
from brief import publish_local


def main():
    try:
        week = latest()
        refresh(week)
        report = build(week)
        path = ROOT / "docs" / f"가전답변-{week}.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(report, "utf8")
        publish_local(week)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        reason = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
        sys.exit(f"갱신 실패({reason}). 키, 통신, API 한도와 응답을 확인하세요. 이전 요약을 유지합니다.")
    print(f"{week} 갱신 완료")


if __name__ == "__main__":
    main()
