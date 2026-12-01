"""시연 때 연못에 끌어 넣을 Word 회의록을 '오늘' 날짜로 다시 만든다(발표 당일 아침에 한 번).

    python scripts/make_demo_files.py
→ ../발표/시연자료/끌어넣기/생성형AI 팀프로젝트 회의록.docx  (기한: 2일·5일·9일 뒤)
"""
import os
import sys
from datetime import date, timedelta

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from tests.helpers import make_docx  # noqa: E402

OUT = os.path.join(os.path.dirname(APP), "발표", "시연자료", "끌어넣기")


def main():
    t = date.today()

    def d(n):
        x = t + timedelta(days=n)
        return f"{x.month}월 {x.day}일"
    paras = ["생성형AI와 서비스개발 팀 프로젝트 3차 회의록",
             f"일시: {d(0)} 오후 4시, 장소: 2공학관 402 (참석 4명)",
             "1. 서비스 주제 확정: 대학생 자료를 AI가 정리해 주는 웹서비스",
             "2. 역할 분담: 기획·발표 민지, 백엔드 준호, 프론트 서연, AI 연동 재혁",
             "3. 다음 할 일",
             f"- 화면 설계서 {d(2)}까지 팀 드라이브에 올리기",
             f"- 중간 시연 영상 {d(5)}까지 촬영",
             f"- 최종 발표 자료 {d(9)}까지 제출",
             "4. 메모: 프롬프트 비용을 줄이려고 가장 저렴한 모델을 기본으로 쓰기로 함"]
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "생성형AI 팀프로젝트 회의록.docx")
    with open(p, "wb") as f:
        f.write(make_docx(paras))
    print("만들었어요 →", p)


if __name__ == "__main__":
    main()
