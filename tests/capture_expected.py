"""기대값을 원본에서 한 번만 뜬다. 업그레이드 뒤에는 돌리지 않는다.

- 원본(legacy-start)을 꺼낸 worktree 에서 원본 .venv 로만 돌린다:
    <worktree>> <repo>\\.venv\\Scripts\\python.exe manage.py test tests.capture_expected
- 앱 코드가 legacy-start 와 다르거나, tests/expected/ 에 파일이 이미 있으면 거부한다(덮어쓰지 않는다).
- 파일 이름이 test*.py 가 아니라서 `manage.py test` 의 자동 탐색에는 걸리지 않는다.
"""
import json
import os
import subprocess
import sys

import django
import wagtail
from django.test import TestCase

from .support import BUGS, EXPECTED_DIR, FEATURES, KeepCases, keep_settings, normalize


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


@keep_settings
class CaptureExpected(KeepCases, TestCase):
    @classmethod
    def setUpClass(cls):
        legacy = _git("rev-parse", "legacy-start^{commit}")
        head = _git("rev-parse", "HEAD")
        changed = _git("status", "--porcelain", "--", "bakerydemo")
        if head != legacy or changed:
            raise RuntimeError("원본(legacy-start=%s)이 아니다: HEAD=%s, 바뀐 앱 파일=%r"
                               % (legacy, head, changed))
        if os.path.isdir(EXPECTED_DIR) and os.listdir(EXPECTED_DIR):
            raise RuntimeError("tests/expected/ 가 비어 있지 않다 — 기대값은 한 번만 뜬다")
        os.makedirs(EXPECTED_DIR, exist_ok=True)
        cls.legacy = legacy
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with open(os.path.join(EXPECTED_DIR, "_source.json"), "w", encoding="utf-8",
                  newline="\n") as f:
            json.dump({"legacy_start": cls.legacy, "python": sys.version.split()[0],
                       "django": django.get_version(), "wagtail": wagtail.__version__,
                       "frozen_location_time": "2026-12-07 10:00 (Mon) 등 테스트마다 고정"},
                      f, ensure_ascii=False, indent=1)
            f.write("\n")

    def expect(self, key, observed):
        path = os.path.join(EXPECTED_DIR, key + ".json")
        if os.path.exists(path):
            raise RuntimeError("이미 있다 — 덮어쓰지 않는다: %s" % path)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"key": key, "feature": FEATURES[key], "bug": key in BUGS,
                       "observed": normalize(observed)}, f, ensure_ascii=False, indent=1,
                      sort_keys=True)
            f.write("\n")
