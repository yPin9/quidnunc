"""掃描 git 追蹤或暫存的檔案，找出疑似 API key / token。有發現就 exit 1。"""

import re
import subprocess
import sys

PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]"),
    re.compile(r"PK[A-Z0-9]{18}"),  # Alpaca key id 格式
    re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
]


def main() -> int:
    files = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    hits = []
    for f in files:
        if f.startswith((".beads/", ".norn/")) or f == "uv.lock" or f.endswith("check_secrets.py"):
            continue
        try:
            text = open(f, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if any(p.search(line) for p in PATTERNS):
                hits.append(f"{f}:{i}")
    if hits:
        print("疑似密鑰（請改放 .env）：", *hits, sep="\n  ")
        return 1
    print(f"no-secrets: {len(files)} 個檔案通過")
    return 0


if __name__ == "__main__":
    sys.exit(main())
