# 연못 시안 → 실제 웹서비스 연결 패치

디자인 세션이 `design-lab/`의 시안을 바꾸면, 시안을 복사한 뒤 이 스크립트들을 순서대로 다시 적용한다(`app` 폴더에서 실행).

```powershell
copy ..\design-lab\pond-dot.html web\pond\ ; copy ..\design-lab\pond-underwater.html web\pond\
python tools\pond_patches\patch_dot.py web\pond\pond-dot.html
python tools\pond_patches\patch_under.py web\pond\pond-underwater.html
python tools\pond_patches\patch_study_ui.py
python tools\pond_patches\patch_more.py
python tools\pond_patches\patch_todo_ui.py
```
- 각 스크립트는 바꿀 글자를 못 찾으면 "없음: …"을 출력하고 멈춘다 → 시안이 그 부분을 바꾼 것이니 그 줄만 맞춰 고친다.
- `pond-api.js`는 시안에 없는 파일이라 다시 복사하지 않는다(`patch_todo_ui.py api`는 처음 한 번만).
