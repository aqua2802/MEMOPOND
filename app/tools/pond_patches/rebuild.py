"""design-lab 시안 두 개를 app/web/pond/로 복사하고 연결 패치를 순서대로 다시 적용한다.

    cd app
    python tools/pond_patches/rebuild.py

pond-api.js는 시안에 없는 파일이라 건드리지 않는다. 패치가 "없음: …"으로 멈추면 시안이 그 부분을 바꾼 것 → 그 줄만 맞춘다.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
LAB = os.path.join(os.path.dirname(APP), "design-lab")
POND = os.path.join(APP, "web", "pond")

STEPS = [("patch_dot.py", "web/pond/pond-dot.html"), ("patch_under.py", "web/pond/pond-underwater.html"),
         ("patch_study_ui.py", None), ("patch_more.py", None), ("patch_todo_ui.py", None), ("patch_vault_ui.py", None),
         ("patch_study_photo.py", None), ("patch_notion_ui.py", None), ("patch_fail_ui.py", None), ("patch_pend_near.py", None), ("patch_priv_preview.py", None), ("patch_newpond_ui.py", None), ("patch_bowl_ui.py", None), ("patch_dupe_ui.py", None), ("patch_notion_tag.py", None), ("patch_keys_ui.py", None), ("patch_compose_ui.py", None), ("patch_ttdrop_ui.py", None)]


def main():
    for f in ("pond-dot.html", "pond-underwater.html"):
        shutil.copyfile(os.path.join(LAB, f), os.path.join(POND, f))
    for script, arg in STEPS:
        cmd = [sys.executable, os.path.join(HERE, script)] + ([arg] if arg else [])
        r = subprocess.run(cmd, cwd=APP, capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(script, (r.stdout + r.stderr).strip()[-200:])
        if r.returncode != 0:
            sys.exit(f"멈춤: {script}")
    print("다시 만들기 완료")


if __name__ == "__main__":
    main()
