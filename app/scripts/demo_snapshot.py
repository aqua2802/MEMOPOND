"""시연용 샘플 연못 저장·복원 (start-demo.ps1이 부른다).

    python scripts/demo_snapshot.py save    [원본폴더] [저장폴더]    # 기본: demo-data → demo-snapshot
    python scripts/demo_snapshot.py restore [저장폴더] [꺼낼폴더]    # 기본: demo-snapshot → demo-data (날짜를 오늘로)
"""
import os
import sys

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)

from dmi.snapshot import restore, save  # noqa: E402


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    demo, snap = os.path.join(APP, "demo-data"), os.path.join(APP, "demo-snapshot")
    if cmd == "save":
        src, dst = (sys.argv[2:4] + [None, None])[:2]
        save(src or demo, dst or snap)
        print("샘플 연못을 저장했어요 →", dst or snap)
    elif cmd == "restore":
        src, dst = (sys.argv[2:4] + [None, None])[:2]
        days = restore(src or snap, dst or demo)
        print(f"저장해 둔 샘플 연못을 꺼냈어요(날짜 {days:+d}일 맞춤)")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
