"""HAEJIM 상품 조회수 집계.
쇼핑몰 상세페이지가 열리면 릴리스 'views'의 p상품번호.txt 를 한 번 내려받는다.
그 다운로드 수를 하루 한 번 저장하고, 최근 7일 동안 늘어난 수로 순위를 만든다."""
import datetime
import json
import os
import subprocess
import time

REPO = os.environ["GITHUB_REPOSITORY"]
LAST = 400  # 준비해 두는 마지막 상품번호 (릴리스 한 개에 1,000개까지)


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(r.stderr)
    return r


def load(path, default):
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)


if gh("release", "view", "views", "-R", REPO, check=False).returncode:
    gh("release", "create", "views", "-R", REPO, "-t", "views", "-n", "product view counters")

rel = json.loads(gh("api", f"repos/{REPO}/releases/tags/views").stdout)["id"]


def assets():
    out = gh("api", "--paginate", f"repos/{REPO}/releases/{rel}/assets?per_page=100",
             "--jq", ".[] | [.name, .download_count] | @tsv").stdout
    return {n: int(c) for n, c in (line.split("\t") for line in out.splitlines())}


have = assets()
missing = [f"p{i}.txt" for i in range(1, LAST + 1) if f"p{i}.txt" not in have]
os.makedirs("/tmp/a", exist_ok=True)
for k in range(0, len(missing), 40):
    part = [f"/tmp/a/{n}" for n in missing[k:k + 40]]
    for p in part:
        with open(p, "w") as f:
            f.write("1")
    gh("release", "upload", "views", *part, "-R", REPO, "--clobber")
    print("uploaded", k + len(part))
    time.sleep(35)

now = {n[1:-4]: c for n, c in assets().items() if c}
kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
today = kst.date()
snaps = load("snapshots.json", {})
old = [d for d in sorted(snaps) if d < today.isoformat()]
start = (today - datetime.timedelta(days=7)).isoformat()
before = [d for d in old if d <= start]
base_day = before[-1] if before else (old[0] if old else None)
base = snaps[base_day] if base_day else {}
diff = {p: c - base.get(p, 0) for p, c in now.items()}
rank = sorted(([int(p), v] for p, v in diff.items() if v > 0), key=lambda x: (-x[1], -x[0]))
snaps[today.isoformat()] = now
snaps = {d: snaps[d] for d in sorted(snaps)[-30:]}
with open("snapshots.json", "w") as f:
    json.dump(snaps, f, separators=(",", ":"))
with open("ranking.json", "w") as f:
    json.dump({"updated": kst.isoformat(timespec="minutes"), "since": base_day, "rank": rank[:40]}, f, separators=(",", ":"))
print(base_day, rank[:10])
