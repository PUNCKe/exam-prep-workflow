import os
import sys
import time
import threading

from _deps import ensure
ensure(["requests"], "下载视频")
import requests  # noqa: E402

url = sys.argv[1]
out = sys.argv[2]
nthreads = int(sys.argv[3]) if len(sys.argv) > 3 else 8
chunk_mb = int(os.environ.get("CHUNK_MB", "16"))
chunk_size = chunk_mb * 1024 * 1024
retries = int(os.environ.get("RETRIES", "8"))

head = requests.get(url, headers={"Range": "bytes=0-0"}, stream=True, timeout=60)
head.raise_for_status()
total = int(head.headers["Content-Range"].split("/")[1])
head.close()

os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
with open(out, "wb") as f:
    f.truncate(total)

ranges = [(s, min(s + chunk_size - 1, total - 1)) for s in range(0, total, chunk_size)]
lock = threading.Lock()
done = [0]
start = time.time()


def log(msg):
    print(msg, flush=True)


def fetch_chunk(start_b, end_b):
    pos = start_b
    attempts = 0
    while pos <= end_b:
        try:
            r = requests.get(
                url,
                headers={"Range": f"bytes={pos}-{end_b}"},
                stream=True,
                timeout=(20, 60),
            )
            if r.status_code not in (200, 206):
                raise RuntimeError(f"HTTP {r.status_code}")
            with open(out, "r+b") as f:
                f.seek(pos)
                for block in r.iter_content(1024 * 256):
                    if not block:
                        continue
                    f.write(block)
                    pos += len(block)
            r.close()
            if pos <= end_b:
                raise RuntimeError("short response")
        except Exception:
            attempts += 1
            if attempts > retries:
                raise
            time.sleep(min(2 ** attempts, 10))
    with lock:
        done[0] += end_b - start_b + 1
        pct = done[0] / total * 100
        speed = done[0] / max(time.time() - start, 1) / 1024 / 1024
        if len(ranges) < 50 or done[0] % (8 * 1024 * 1024) < chunk_size:
            log(f"{pct:5.1f}%  {done[0]/total*1024:.0f}/{total/1024/1024:.0f} MB  {speed:.2f} MB/s")


q = list(ranges)
errors = []


def worker():
    while True:
        with lock:
            if not q:
                return
            s, e = q.pop(0)
        try:
            fetch_chunk(s, e)
        except Exception as ex:
            errors.append((s, e, repr(ex)))
            with lock:
                log(f"CHUNK_FAIL {s}-{e}: {ex!r}")
            return


threads = [threading.Thread(target=worker, daemon=True) for _ in range(nthreads)]
for t in threads:
    t.start()
for t in threads:
    t.join()

size = os.path.getsize(out)
if errors or size != total:
    log(f"INCOMPLETE size={size} expected={total} errors={len(errors)}")
    sys.exit(1)
log(f"DONE {out} {total/1024/1024:.1f} MB in {time.time()-start:.0f}s")
