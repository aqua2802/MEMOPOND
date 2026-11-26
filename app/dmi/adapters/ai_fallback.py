"""AiAnalyzer 포트의 '대비책' 구현: 진짜 AI(Claude)가 실패하면 규칙 정리(FakeAi)로 대신한다.

시연 중 로그인이 풀리거나, 브리지가 꺼져 있거나, 응답이 늦어도 자료가 '실패'로 멈추지 않게 한다.
한 번 실패하면 cooldown 동안은 진짜 AI를 건너뛰어(매번 몇 분씩 기다리지 않게) 바로 규칙으로 정리한다."""
from __future__ import annotations

import time

from dmi.domain import AiError


class FallbackAi:
    def __init__(self, primary, fallback, cooldown: float = 120, now=time.monotonic):
        self.primary, self.fallback, self.cooldown, self.now = primary, fallback, cooldown, now
        self.name = getattr(primary, "name", "ai")
        self.last_error: str | None = None
        self._skip_until = 0.0

    def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
        kw = {"extra_categories": extra_categories} if extra_categories else {}
        if courses:
            kw["courses"] = courses
        if self.now() >= self._skip_until:
            try:
                r = self.primary.analyze(name, text, image, image_ext, **kw)
                self.last_error = None
                return r
            except AiError as e:
                self.last_error = str(e)
                self._skip_until = self.now() + self.cooldown
                print(f"! AI 실패 → 규칙 정리로 대신해요: {e}")
        kw.pop("courses", None)
        return self.fallback.analyze(name, text, image, image_ext, **kw)

    def compose(self, title, draft):
        """진짜 AI가 다듬기를 못 하면 None → 서비스가 규칙 초안을 그대로 쓴다."""
        fn = getattr(self.primary, "compose", None)
        if not fn or self.now() < self._skip_until:
            return None
        try:
            return fn(title, draft)
        except AiError as e:
            self.last_error = str(e)
            self._skip_until = self.now() + self.cooldown
            return None

    def health(self) -> bool:
        h = getattr(self.primary, "health", None)
        ok = h() if h else True
        return bool(ok) and self.last_error is None
