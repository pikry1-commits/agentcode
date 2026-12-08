"""notes/baseline/ 기준값 잠금.

    python notes/baseline_lock.py check   # 해시가 하나라도 다르면 종료코드 1
    python notes/baseline_lock.py lock    # 해시 목록을 새로 만든다 — 사람만 실행한다

    python notes/baseline_lock.py hook    # Claude Code PreToolUse hook 용(stdin JSON)
      명령에 'manage.py test' 가 있으면 check 를 돌리고, 실패하면 그 명령을 막는다.

해시 목록은 baseline 폴더 밖(notes/baseline.sha256)에 둔다.
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "notes", "baseline")
SUMS = os.path.join(ROOT, "notes", "baseline.sha256")


def current():
    out = {}
    for d, _, files in os.walk(BASE):
        if "__pycache__" in d:
            continue
        for f in files:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, BASE).replace(os.sep, "/")
            with open(p, "rb") as fh:
                out[rel] = hashlib.sha256(fh.read()).hexdigest()
    return out


def load():
    out = {}
    with open(SUMS, encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                h, rel = line.rstrip("\n").split("  ", 1)
                out[rel] = h
    return out


def check():
    if not os.path.exists(SUMS):
        return ["해시 목록이 없다: notes/baseline.sha256"]
    want, have = load(), current()
    problems = []
    for rel in sorted(set(want) | set(have)):
        if rel not in have:
            problems.append("사라짐: " + rel)
        elif rel not in want:
            problems.append("새로 생김: " + rel)
        elif want[rel] != have[rel]:
            problems.append("바뀜: " + rel)
    return problems


def main():
    # Windows 기본 출력 인코딩(cp949)이면 hook 메시지의 한글이 깨진다.
    sys.stdout.reconfigure(encoding="utf-8")
    cmd =sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "lock":
        sums = current()
        with open(SUMS, "w", encoding="utf-8", newline="\n") as f:
            for rel in sorted(sums):
                f.write("%s  %s\n" % (sums[rel], rel))
        print("locked %d files -> %s" % (len(sums), SUMS))
    elif cmd == "check":
        problems = check()
        if problems:
            print("baseline 잠금 실패:")
            print("\n".join("  " + p for p in problems))
            sys.exit(1)
        print("baseline OK (%d files)" % len(load()))
    elif cmd == "hook":
        raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace").lstrip("﻿")
        try:
            command = json.loads(raw).get("tool_input", {}).get("command", "")
        except Exception as e:
            # 입력을 못 읽으면 조용히 통과시키지 않고 사람에게 묻게 한다.
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": "baseline_lock hook 입력을 읽지 못했다: %s" % e,
            }}, ensure_ascii=False))
            return
        if "manage.py test" not in command:
            return
        problems = check()
        if problems:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "notes/baseline 기준값이 잠금과 다르다. 테스트 전에 사람에게 알려라: "
                                            + "; ".join(problems),
            }}, ensure_ascii=False))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
