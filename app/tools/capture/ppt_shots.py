"""발표 PPT용 화면 15장을 헤드리스 크롬으로 찍는다(사용자 화면을 건드리지 않음).

    python tools/capture/ppt_shots.py http://127.0.0.1:8792 "../발표/스크린샷"

서버는 시연 샘플(가짜 개인정보)이 든 연못이어야 한다(scripts/seed_demo.py)."""
import os
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp import Browser  # noqa: E402

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8792"
OUT = sys.argv[2] if len(sys.argv) > 2 else "shots"
ONLY = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
os.makedirs(OUT, exist_ok=True)
DOT, UW = BASE + "/pond/pond-dot.html", BASE + "/pond/pond-underwater.html"
QUIET = "document.getElementById('alert')&&document.getElementById('alert').classList.remove('show');"   # 기한 알림 닫기


def fish(word):   # 물속 화면에서 제목에 word가 든 물고기
    return f"__uw.fishes.find(f=>f.text.includes({word!r}))"


def kakao_html():
    T = date.today()
    d = lambda n: f"{(T + timedelta(days=n)).month}/{(T + timedelta(days=n)).day}"
    rows = [("left", "조장 민지", "[캡스톤 공지] 📢"), ("left", "조장 민지", f"최종 보고서 {d(5)}까지 제출해 주세요"),
            ("left", "조장 민지", f"발표 자료는 {d(2)}까지 공유 폴더에 올려 주세요"), ("left", "조장 민지", f"회식 장소 투표도 {d(1)}까지요!"),
            ("right", "", "넵 확인했습니다"), ("left", "준호", "저 발표 자료 맡을게요"), ("left", "조장 민지", "급한 일은 010-1234-5678로 연락 주세요")]
    bub = "".join(
        f'<div class="r {s}">' + (f'<div class="av">{n[-2:]}</div><div><div class="n">{n}</div><div class="b">{t}</div></div>' if s == "left"
                                  else f'<div class="b me">{t}</div>') + "</div>" for s, n, t in rows)
    return ("<!doctype html><meta charset=utf-8><style>body{margin:0;width:720px;height:1140px;background:#b8cadb;font-family:'Malgun Gothic',sans-serif}"
            ".top{height:96px;background:#a9bdcf;display:flex;align-items:center;padding:0 28px;font-size:30px;font-weight:700;color:#222}"
            ".top small{font-weight:400;color:#556;margin-left:12px;font-size:24px}.list{padding:28px 24px;display:flex;flex-direction:column;gap:22px}"
            ".r{display:flex;gap:14px;align-items:flex-start}.r.right{justify-content:flex-end}.av{width:64px;height:64px;border-radius:24px;background:#8fa3b6;"
            "color:#fff;display:flex;align-items:center;justify-content:center;font-size:22px;flex:none}.n{font-size:22px;color:#333;margin-bottom:6px}"
            ".b{background:#fff;border-radius:16px;padding:16px 20px;font-size:27px;line-height:1.4;max-width:520px;color:#111}.b.me{background:#fee36a}"
            ".bar{position:absolute;bottom:0;left:0;right:0;height:92px;background:#fff}</style>"
            f'<div class="top">캡스톤 3조<small>4</small></div><div class="list">{bub}</div><div class="bar"></div>')


SHOTS = [
    ("연못 메인 화면", DOT, "", 7),
    ("연못 전체 화면", UW, QUIET + "document.getElementById('catBtn').click();", 2.5),   # 연못 = 카테고리 목록(3D 연못 7개 보기는 디자인에서 뺌)
    ("종이 넣기 화면", DOT, "const i=document.getElementById('t');i.focus();i.value='캡스톤 회의록 역할 분담 정리';"
                       "i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));", 0.75),
    ("AI 정리 결과", UW, QUIET + f"__uw.focusFish({fish('패턴인식 9주차')});", 2.5),
    ("검색 결과", UW, QUIET + "const q=document.getElementById('q');q.value='결정 경계';__uw.search('결정 경계');"
                    f"setTimeout(()=>__uw.focusFish({fish('패턴인식 7주차')}),400);", 3),
    ("1단계 화면", UW, QUIET, 3),
    ("2단계 화면", DOT, "", 7),
    ("학업 모드 화면", UW, QUIET + "__uw.openCat('study');setTimeout(()=>{const w=document.querySelector('[data-view=week]');w&&w.click();"
                       f"__uw.focusFish({fish('패턴인식 7주차')});setTimeout(()=>{{const w2=document.querySelector('[data-view=week]');w2&&w2.click();}},300);}},300);", 3),
    ("할 일 제안 화면", UW, QUIET + f"__uw.focusFish({fish('모집')});setTimeout(()=>{{const b=document.querySelector('[data-todo]');b&&b.click();}},400);", 3),
    ("기한 레이더 화면", UW, "__uw.setDue(true);setTimeout(()=>__uw.dueAlert(),200);", 3),
    ("어항 화면", UW, QUIET + "__uw.setBowl(true);", 4),
    ("프라이버시 가드 화면", UW, QUIET + f"__uw.focusFish({fish('MT')});setTimeout(()=>{{const t=document.querySelector('[data-tab=src]');t&&t.click();}},300);", 3),
]


def main():
    b = Browser(1600, 900)
    try:
        for name, url, code, wait in SHOTS:
            if ONLY and name not in ONLY:
                continue
            b.go("about:blank", 0.3)
            b.go(url, 6 if "underwater" in url else 4)
            if code:
                b.js(code)
            time.sleep(wait)
            b.shot(os.path.join(OUT, name + ".png"))
            print("찍음", name)
        if not ONLY or "단톡 공지 캡처" in ONLY:
            p = os.path.join(OUT, "_kakao.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(kakao_html())
            b.size(720, 1140)
            b.go("file:///" + os.path.abspath(p).replace("\\", "/"), 1.5)
            b.shot(os.path.join(OUT, "단톡 공지 캡처.png"))
            os.remove(p)
            print("찍음 단톡 공지 캡처")
    finally:
        b.close()


if __name__ == "__main__":
    main()
