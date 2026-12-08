"""기능 중심 회귀 테스트 — 원본(legacy-start)이 낸 출력(tests/expected/)과 같아야 한다.

실행: .venv\\Scripts\\python.exe manage.py test tests -v 2
기대값은 고치지 않는다. 다르면 기대값이 아니라 코드를 의심하고, 사람에게 알린다.
"""
import json
import os

from django.test import TestCase

from .support import BUGS, EXPECTED_DIR, FEATURES, KeepCases, keep_settings, normalize


@keep_settings
class KeepTests(KeepCases, TestCase):
    def expect(self, key, observed):
        path = os.path.join(EXPECTED_DIR, key + ".json")
        self.assertTrue(os.path.exists(path), "기대값 파일이 없다: %s" % path)
        with open(path, encoding="utf-8") as f:
            want = json.load(f)
        mark = " [⚠ 원본 버그를 지키는 테스트]" if key in BUGS else ""
        self.assertEqual(want["observed"], normalize(observed),
                         "%s 「%s」%s — 원본 출력과 다르다" % (key, FEATURES[key], mark))
