"""시연용 샘플 자료를 실행 중인 서버에 넣는다(HTTP로, 실제 사용자 흐름 그대로).

    python scripts/seed_demo.py                 # http://127.0.0.1:8780
    python scripts/seed_demo.py http://127.0.0.1:8781

넣는 것: 수업·팀플·알바·디자인·생활·여행 자료, 링크, 단톡 공지(할 일 제안), 시간표(학업 모드), 어항 1개.
날짜는 오늘 기준으로 만들어서 언제 시연해도 '기한 임박'이 보인다.
"""
import json
import sys
import time
import urllib.request
from datetime import date, timedelta

BASE = (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith("http") else "http://127.0.0.1:8780").rstrip("/")
T = date.today()


def d(n):
    x = T + timedelta(days=n)
    return f"{x.month}월 {x.day}일"


TEXTS = [   # 학업 자료는 내 실제 2학기 시간표 과목(패턴인식·생성형AI와서비스개발·네트워크보안·방송학개론·게임의역사)
    "패턴인식 7주차 강의노트\n베이즈 결정 이론: 사후 확률이 가장 큰 클래스로 분류한다.\n우도와 사전 확률, 결정 경계\n최소 오류율 분류기. 기말 시험 범위.",
    "패턴인식 9주차 강의노트\nSVM: 마진을 최대로 하는 결정 경계\n서포트 벡터, 소프트 마진, 커널 트릭(RBF)",
    "네트워크보안 5주차 강의노트\n대칭키 암호 AES와 블록 암호 운용 모드(ECB, CBC, CTR)\nECB는 같은 평문 블록이 같은 암호문이 되어 위험하다",
    f"네트워크보안 과제 2 제출\n방화벽 규칙 설계와 패킷 필터링 실습 보고서\n제출 기한 {d(1)} 23:59",
    f"생성형AI와 서비스개발 팀 프로젝트 기획서\n주제: 내 자료를 AI가 정리해 주는 웹서비스\n기획서 초안 {d(3)}까지 팀 드라이브에 올리기",
    f"방송학개론 중간 레포트 안내\n주제: 유튜브 시대의 지상파 방송\n분량 A4 3장, 제출 {d(6)}까지",
    "게임의역사 3주차 강의노트\n아케이드 황금기: 퐁, 스페이스 인베이더, 팩맨\n1983년 북미 비디오 게임 시장 붕괴",
    f"캡스톤 최종 발표 리허설\n{d(3)}까지 리허설, 시연 순서: 넣기 → 찾기 → 줌인\n발표 10분, 질문 5분",
    "동아리 MT 회비 정리\n1인 35,000원, 총무 계좌로 입금\n문의 010-1234-5678",
    "카페 알바 12월 근무표\n월·수 18-22시, 토 10-16시\n급여일 매월 10일",
    "포트폴리오 폰트 레퍼런스 모음\n제목: Galmuri, 본문: IBM Plex Sans KR\n픽셀 폰트는 크기를 정수 배로",
    f"도서관 책 반납\n패턴인식 교재 {d(0)}까지 반납",
    f"자취방 관리비 고지서\n11월 관리비 52,000원, 수도·전기 31,800원\n납부 기한 {d(9)}",
    f"오사카 3박4일 숙소 예약 확인\n체크인 다음 달 8일, 난바역 도보 5분\n무료 취소 가능 기한 {d(19)}",
    "https://youtu.be/svm-kernel-trick",
    f"[캡스톤 단톡 공지]\n최종 보고서 {d(5)}까지 제출\n발표 자료는 {d(2)}까지 공유 폴더에\n회식 장소 투표 {d(1)}까지",
]
TIMETABLE = "화 10:00 패턴인식\n수 10:00 생성형AI와서비스개발\n화 13:00 네트워크보안\n화 15:00 방송학개론\n금 14:00 게임의역사"


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main():
    start = date(T.year if T.month >= 9 else T.year - 1, 9, 1)   # 2학기 개강일(9/1)
    if "--with-timetable" in sys.argv:   # 기본은 시간표 없이: 시연에서 '사진으로 채우기'로 직접 넣는 장면을 보여 줌
        call("PUT", "/api/study", {"semesterStart": start.isoformat(), "courses": TIMETABLE})
    jobs = []
    for text in TEXTS:
        title = text if text.startswith("http") else ""
        j = call("POST", "/api/items/text", {"title": title, "text": text})
        jobs.append(j["id"])
        print(("같은 자료 있음 " if j.get("dupe") else "넣음 ") + text.splitlines()[0][:30])
    for _ in range(600):   # AI 정리가 끝날 때까지(진짜 Claude면 몇 분 걸릴 수 있음)
        st = {j["id"]: j["state"] for j in call("GET", "/api/jobs")}
        if all(st.get(i) != "run" for i in jobs):
            break
        time.sleep(1)
    items = call("GET", "/api/bootstrap")["items"]
    for it in items:
        if it["title"].startswith("캡스톤 최종 발표") and not it["bowl"]:
            call("PATCH", f"/api/items/{it['id']}", {"bowl": True})
    print(f"샘플 {len(items)}개 준비 완료")
    if "--save-snapshot" in sys.argv:   # 다음부터는 이 연못을 꺼내 쓴다(AI 다시 안 부름)
        import os
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from dmi.snapshot import save
        dst = sys.argv[sys.argv.index("--save-snapshot") + 1]
        save(os.environ["DMI_DATA"], dst)
        print("샘플 연못을 저장했어요 → 다음부터는 바로 켜져요")


if __name__ == "__main__":
    main()
