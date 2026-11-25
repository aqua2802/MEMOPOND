"""Worker 포트 구현: 백그라운드 스레드 1개가 작업을 순서대로 처리한다(구독 AI 호출이 동시에 나가지 않게)."""
import queue
import threading


class ThreadWorker:
    def __init__(self):
        self.processor = None
        self._q = queue.Queue()
        self._t = None

    def submit(self, job_id: str):
        self._q.put(job_id)

    def start(self, processor, resume_ids=()):
        self.processor = processor
        for jid in resume_ids:   # 서버가 꺼졌을 때 처리 중이던 작업 이어서
            self._q.put(jid)
        self._t = threading.Thread(target=self._loop, name="dmi-worker", daemon=True)
        self._t.start()

    def _loop(self):
        while True:
            jid = self._q.get()
            if jid is None:
                return
            try:
                self.processor.run_job(jid)
            except Exception:  # run_job이 이미 실패로 기록한다. 루프는 절대 멈추지 않는다
                pass

    def stop(self):
        if self._t:
            self._q.put(None)
            self._t.join(timeout=5)
