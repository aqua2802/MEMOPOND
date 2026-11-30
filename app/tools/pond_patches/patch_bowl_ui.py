"""물속: 어항을 누르면 어항으로 확대해 안에 넣어 둔 자료를 크게(이름표와 함께) · 기포로 이어진 관련 자료 물고기는 늘 또렷하고 누르면 그 자료로."""
import sys

base = "web/pond/"


def sub(p, pairs, all_=False):
    s = open(base + p, encoding='utf-8').read()
    for a, b in pairs:
        if a not in s:
            sys.exit(f"없음: {p}: {a[:70]!r}")
        s = s.replace(a, b) if all_ else s.replace(a, b, 1)
    open(base + p, 'w', encoding='utf-8').write(s)


sub('pond-underwater.html', [
    # 어항: 고개만 돌리던 것 → 어항 쪽으로 확대(시야를 좁힘). 끄면 원래 시야로
    ("closeDet();yawT=yaw+angDiff(Math.atan2(-BOWL.x,-BOWL.z),yaw);pitchT=-.2;}refreshList();}",
     "closeDet();yawT=yaw+angDiff(Math.atan2(-BOWL.x,-BOWL.z),yaw);pitchT=Math.atan2(BOWL.y+.35-CAMY,Math.hypot(BOWL.x,BOWL.z));fovT=24;}\n"
     "  else fovT=66;refreshList();} // 어항 안을 크게"),
    # 어항을 볼 때도 이름표(어떤 자료가 들어 있는지)
    ("const show=!detF&&!leaving&&!!(SQ||dueOn||bowlOn||selCat)&&!(bowlOn&&!SQ&&!dueOn),",
     "const show=!detF&&!leaving&&!!(SQ||dueOn||bowlOn||selCat),"),
    # 관련 자료 물고기: 목록이 열려 있어도 흐려지지 않게(흐리면 클릭이 안 됨)
    ("const dim=detF&&f!==detF&&!f.rel?.18:any&&!f.gather?.22:1,",
     "const dim=f===detF||f.rel?1:detF?.18:any&&!f.gather?.22:1,"),   # 고른 물고기·관련 물고기는 늘 또렷하게
    # 상세를 열면 확대를 풀어 물고기가 눈앞에 제 크기로
    ("function focusFish(f){ // 그 물고기를 눈앞에 크게 + 하단 상세\n",
     "function focusFish(f){ // 그 물고기를 눈앞에 크게 + 하단 상세\n  if(bowlOn)fovT=66;\n"),
])
# 다른 목록을 열면서 어항 보기가 꺼질 때도 시야를 되돌림
sub('pond-underwater.html', [("bowlOn=false;$('bowlBtn').classList.remove('cur');", "bowlOn=false;$('bowlBtn').classList.remove('cur');fovT=66;")], all_=True)
print('ok')
