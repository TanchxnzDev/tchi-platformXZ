"""worker ของ TCHI บนเครื่อง AI ในคลินิก — หยิบงานจากเว็บบน VPS แล้วให้ Ollama ในเครื่องตอบ

รัน:  python worker/tchi_ai_worker.py            (ทำงานไปเรื่อย ๆ)
      python worker/tchi_ai_worker.py --check    (ตรวจการตั้งค่าแล้วจบ)

- ใช้ Python มาตรฐานล้วน ไม่ต้องติดตั้งอะไรเพิ่ม
- เป็นฝ่ายต่อออกไปหา VPS เอง ไม่เปิดพอร์ต และไม่ต่อฐานข้อมูล
- ไม่เขียนข้อความคนไข้ลง log
- prompt ทั้งหมดมาจาก VPS (app/ai/prompts.py) worker ไม่ตัดสินใจอะไรเอง

ตั้งค่าใน worker/.env (ดู worker/worker.env.example)
"""

import argparse
import http.client
import json
import os
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
OLLAMA_CHECK_SECONDS = 30
RESULT_TRIES = 4


def log(message: str) -> None:
    print(time.strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


class Config:
    def __init__(self) -> None:
        env = os.environ.get
        self.tchi_url = env("TCHI_URL", "").rstrip("/")
        self.token = env("AI_WORKER_TOKEN", "")
        self.ollama_url = env("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        self.model = env("OLLAMA_MODEL", "medgemma2:e4b")
        # ตั้งเท่ากับ worker ของ EMR (TSPIN) → Ollama ไม่ต้องโหลดโมเดลใหม่ทุกครั้งที่สลับงาน
        self.num_ctx = int(env("OLLAMA_NUM_CTX", "8192"))
        # ค้างโมเดลไว้ในการ์ดจอ → ข้อความแรกไม่ต้องรอโหลด ~20 วินาที (โมเดลอื่นต้องการที่ Ollama จะเอาออกให้เอง)
        self.keep_alive = env("OLLAMA_KEEP_ALIVE", "30m")
        self.poll_seconds = float(env("POLL_SECONDS", "2"))
        self.timeout = float(env("OLLAMA_TIMEOUT", "150"))
        self.worker_id = env("WORKER_ID", socket.gethostname())[:64]

    def problems(self) -> list[str]:
        out = []
        url = urlparse(self.tchi_url)
        if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"):
            out.append("TCHI_URL ต้องเป็น https:// (ยกเว้นทดสอบบนเครื่องตัวเอง)")
        if urlparse(self.ollama_url).hostname not in ("localhost", "127.0.0.1"):
            out.append("OLLAMA_URL ต้องเป็นเครื่องนี้ (127.0.0.1) เพื่อไม่ให้ข้อความคนไข้ออกไปที่อื่น")
        if len(self.token) < 32:
            out.append("AI_WORKER_TOKEN ต้องยาวอย่างน้อย 32 ตัวอักษร และตรงกับบน VPS")
        return out


def http_json(url: str, body: dict | None, timeout: float, token: str | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", "User-Agent": "tchi-ai-worker"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=timeout) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        return exc.code, {}


class Worker:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._ollama_ok = False
        self._ollama_checked = 0.0

    def ollama_ready(self) -> bool:
        """Ollama ไม่พร้อม → ไม่หยิบงาน VPS จะเห็นว่าออฟไลน์และส่งข้อความสำรองให้คนไข้"""
        now = time.monotonic()
        if not self._ollama_ok or now - self._ollama_checked > OLLAMA_CHECK_SECONDS:
            self._ollama_checked = now
            try:
                _, data = http_json(f"{self.cfg.ollama_url}/api/tags", None, 5)
                self._ollama_ok = any(m.get("name") == self.cfg.model for m in data.get("models", []))
            except (OSError, ValueError):
                self._ollama_ok = False
        return self._ollama_ok

    def ask(self, job: dict) -> dict:
        body = {
            "model": self.cfg.model,
            "messages": job["messages"],
            "stream": False,
            "think": False,
            "keep_alive": self.cfg.keep_alive,
            "options": {
                "temperature": job["temperature"],
                "num_predict": job["max_tokens"],
                "num_ctx": self.cfg.num_ctx,
            },
        }
        if job.get("format"):
            body["format"] = job["format"]
        started = time.monotonic()
        try:
            status, data = http_json(f"{self.cfg.ollama_url}/api/chat", body, self.cfg.timeout)
        except (OSError, ValueError, http.client.HTTPException) as exc:
            return {"error": f"ollama: {type(exc).__name__}"}
        if status != 200:
            return {"error": f"ollama: HTTP {status}"}
        return {
            "content": data.get("message", {}).get("content", ""),
            "model": self.cfg.model,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "input_tokens": data.get("prompt_eval_count"),
            "output_tokens": data.get("eval_count"),
        }

    def post(self, path: str, body: dict) -> tuple[int, dict]:
        body = {"worker_id": self.cfg.worker_id, **body}
        return http_json(f"{self.cfg.tchi_url}/ai-worker{path}", body, 30, self.cfg.token)

    def deliver(self, job_id: int, result: dict) -> int:
        """เน็ตสะดุดตอนส่งคำตอบ → ส่งซ้ำ (VPS รับแค่ครั้งแรก ครั้งต่อไปได้ 409 คนไข้จึงไม่ได้ข้อความซ้ำ)"""
        for attempt in range(1, RESULT_TRIES + 1):
            try:
                status, _ = self.post(f"/jobs/{job_id}/result", result)
                if status < 500:
                    return status
            except (OSError, ValueError, http.client.HTTPException):
                if attempt == RESULT_TRIES:
                    raise
                status = 0
            if attempt < RESULT_TRIES:
                time.sleep(attempt)
        return status

    def run_once(self) -> bool:
        """คืน True ถ้าได้ทำงาน (จะได้ถามหางานถัดไปทันที)"""
        status, job = self.post("/claim", {})
        if status == 204:
            return False
        if status != 200:
            raise RuntimeError(f"claim: HTTP {status}")
        result = self.ask(job)
        status = self.deliver(job["job_id"], result)
        log(f"งาน {job['job_id']}: {result.get('error') or str(result['latency_ms']) + ' ms'} → HTTP {status}")
        return True

    def run_forever(self) -> None:
        log(f"เริ่มทำงาน: {self.cfg.worker_id} → {self.cfg.tchi_url} ({self.cfg.model})")
        backoff, was_ready = self.cfg.poll_seconds, True
        while True:
            ready = self.ollama_ready()
            if ready != was_ready:
                log("Ollama พร้อมแล้ว" if ready else "Ollama หรือโมเดลไม่พร้อม — หยุดรับงานชั่วคราว")
                was_ready = ready
            try:
                worked = ready and self.run_once()
                backoff = self.cfg.poll_seconds
                if not worked:
                    time.sleep(self.cfg.poll_seconds)
            except (OSError, ValueError, RuntimeError, http.client.HTTPException) as exc:
                backoff = min(backoff * 2, 60)
                log(f"ติดต่อ TCHI ไม่ได้: {exc} — ลองใหม่ใน {backoff:.0f} วินาที")
                time.sleep(backoff)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="ตรวจการตั้งค่าแล้วจบ ไม่หยิบงาน")
    args = parser.parse_args()
    load_env(HERE / ".env")
    cfg = Config()
    problems = cfg.problems()
    worker = Worker(cfg)
    if not worker.ollama_ready():
        problems.append(f"ไม่พบโมเดล {cfg.model} ใน Ollama ที่ {cfg.ollama_url}")
    for p in problems:
        log("ตั้งค่าไม่ครบ: " + p)
    if args.check:
        if not problems:
            log("การตั้งค่าครบ")
        return 1 if problems else 0
    if cfg.problems():
        return 1
    try:
        worker.run_forever()
    except KeyboardInterrupt:
        log("หยุดทำงาน")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
