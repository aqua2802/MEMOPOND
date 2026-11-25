"""BlobStore 포트: 원본 파일을 내용 해시 경로에 저장(원본 불변, 사용자 파일 이름으로 경로를 만들지 않음)."""
import hashlib
import os
import re


class FileBlobStore:
    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)

    def put(self, data: bytes, ext: str) -> tuple[str, str]:
        sha = hashlib.sha256(data).hexdigest()
        ext = re.sub(r"[^a-z0-9]", "", (ext or "").rsplit(".", 1)[-1].lower())[:10] or "bin"
        rel = f"{sha[:2]}/{sha}.{ext}"
        path = self.abs_path(rel)
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        return rel, sha

    def abs_path(self, rel: str) -> str:
        path = os.path.abspath(os.path.join(self.root, rel))
        if os.path.commonpath([path, self.root]) != self.root:
            raise ValueError("잘못된 경로")
        return path

    def read(self, rel: str) -> bytes:
        with open(self.abs_path(rel), "rb") as f:
            return f.read()
