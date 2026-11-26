"""AiAnalyzer 포트의 가짜 구현: 테스트와 'AI 없이 써 보기'용. 규칙으로 제목·요약·카테고리·태그를 만든다."""
import re
from datetime import date

from dmi.domain import find_deadlines, related_keys, suggest_todos
from collections import Counter

_CAT_WORDS = [
    ("study", r"수업|강의|과제|시험|정규화|교수|주차|레포트|학습|공부"),
    ("team", r"팀플|동아리|회의|조원|스터디|발표"),
    ("work", r"알바|회사|업무|근무|급여|인턴"),
    ("design", r"디자인|레퍼런스|색상|폰트|브랜드|패키지"),
    ("travel", r"여행|항공|호텔|숙소|관광|출사"),
]
_STOP = {"그리고", "하지만", "그래서", "있다", "없다", "합니다", "입니다", "에서", "으로", "the", "and"}


class FakeAi:
    name = "fake"

    def __init__(self, today=None):
        self.today = today or (lambda: date.today().isoformat())

    def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
        lines = [re.sub(r"^[#>*\-\s]+", "", ln).strip() for ln in (text or "").splitlines()]
        lines = [ln for ln in lines if ln]
        title = (lines[0] if lines else name)[:40]
        cat = next((k for k, n in (extra_categories or []) if n and n in f"{name} {text}"), None) \
            or next((c for c, rx in _CAT_WORDS if re.search(rx, f"{name} {text}")), "life")
        words = [w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", text or "") if w.lower() not in _STOP and not w.isdigit()]
        tags = [w for w, _ in Counter(words).most_common(5)]
        dls = find_deadlines(text or "", self.today())
        return {"title": title, "summary": [ln[:80] for ln in lines[:3]] or [f"{name} (AI 없이 저장됨)"],
                "category": cat, "tags": tags, "entities": {}, "deadlines": dls, "todos": suggest_todos(name, text or "", dls), "keys": related_keys(f"{name} {text}"), "text": ""}
