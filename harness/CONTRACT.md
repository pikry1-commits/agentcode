# bakerydemo 업그레이드 검증 기준 — 지킬 기능과 완료 기준

- 검증 기준 = 버전을 올리기 전후에 바뀌면 안 되는 기능(회귀)과, 「됐다」고 말할 조건의 목록이다.
- 요청서: `notes/request.md` · 지킬 기능 체크리스트: `notes/keep.md` · 풀 문제: `notes/problems.md`(A1~A12, B1~B12) · 근거: `notes/gap.md` · 작업 규칙: `CLAUDE.md`
- 테스트가 「맞다」고 볼 값은 **레거시에서 뜬 기준값(`notes/baseline/`)** 과 요청서의 규칙이다. 올린 뒤의 화면이나 응답을 보고 기대값을 고치지 않는다(고치면 회귀가 정답이 된다).
- 기준값은 레거시 커밋 `e6ce35a`(Django 4.0.10 · Wagtail 2.16.3 · Python 3.10)에서 `notes/baseline/capture_baseline.py`로 떴고, 파일 49개의 해시가 `notes/baseline.sha256`에 잠겨 있다.
- 표의 번호(K1 …)는 「기능 한 줄 → 테스트(`test_k1_…`) → 검사 출력의 한 줄」을 잇는 고리다.

## 목표

레거시 bakerydemo를 **Wagtail 8.1 · Django 6 · Python 3.12** 로 올린다. Wagtail LTS를 하나씩 거친다: 2.16 → 4.1 → 5.2 → 6.x → (7.x) → 8.1. 단계마다 아래 「완료 기준」의 단계 조건을 채우고 멈춘다. 기능 추가 · 리팩터링 · 레거시 결함(⚠) 수정은 목표가 아니다.

## 유지할 기능 (회귀: 올리기 전후 모두 같아야 한다)

★ = `notes/request.md`의 유지할 기능(요청자 필수). 기대값은 `notes/baseline/`의 해당 파일과 같아야 한다.

| 번호 | 유지할 기능 | 기준값 파일 | 기대값 (레거시에서 뜬 값) | problems.md |
|---|---|---|---|---|
| K1 ★ | 메뉴: 홈과 위 메뉴로 모든 화면에 간다. 좁은 화면에서 ☰ 단추로 메뉴가 열린다 | `menus.json` | 위 메뉴 순서 Breads · Locations · Blog · Gallery · Contact Us · About, 링크마다 200. ☰는 폭 768px 미만에서 수동 확인 | B7 |
| K2 ★ | 블로그 글 목록의 순서가 그대로다 | `blog.json` `order` | The Great Icelandic Baking Show → Desserts with Benefits → Bread and Circuses → The Joy of (Baking) Soda → The Greatest Thing Since Sliced Bread → Tracking Wild Yeast (6개, `date_published` 내림차순) | B3 |
| K3 ★ | 태그를 누르면 그 태그의 글만 남는다 | `blog.json` `posts_by_tag` | 태그 13개 각각의 글 목록이 같다(예: fermentation 2개). 없는 태그 → 블로그 목록으로 302 + 안내 메시지 | B2 |
| K4 ★ | 빵마다 원산지와 종류가 보인다 | `breads.json` | 빵 11개의 원산지 · 종류가 같다(예: Bolani — Afghanistan · Flatbread). 목록 1쪽, page=1·2·abc·0·999 모두 1쪽 | B12 |
| K5 ★ | 매장의 영업시간과 영업 상태 문구가 보인다 | `locations.json` | 매장 6개의 요일별 영업시간이 같다(예: Hof MON 08:00–18:00). 영업 상태는 시각을 고정한 테스트로 레거시와 같은 결과(⚠ 화·목 결함 포함) | B6 |
| K6 ★ | 검색하면 맞는 글 · 빵 · 매장이 나온다 | `search.json` | bread → 6건(Bagel, Black bread, Bread and Circuses, The Great Icelandic Baking Show, The Joy of (Baking) Soda, The Greatest Thing Since Sliced Bread) · baguette 1 · sourdough 1 · london · tea · 없는 단어 · 빈 검색어 0 | A8 · B4 |
| K7 ★ | 문의를 보내면 감사 화면이 뜬다 | (테스트에서 만든다) | 정상 제출 → 감사 화면 200, 제출 기록 1건 · 필드 이름(키) 레거시와 같다 | B5 |
| K8 ★ | `/api/v2/pages/` 응답의 항목 이름과 값이 그대로다 | `api/*.json`, `api_status.json` | `meta.total_count` 30 · 항목 키 `id` · `meta` · `title` · meta 키 `detail_url` · `first_published_at` · `html_url` · `locale` · `slug` · `type` · 값 같음. limit 21 이상 → 400 "limit cannot be higher than 20" | B8 |
| K9 ★ | DB의 페이지와 이미지가 그대로다 | `meta.json` · `pages.json` · `pages_fields.json` · `bodies.json` · `images.json` | 페이지 31(타입별 수 같음) · 트리 · slug · url_path 같음, 본문 27개 블록 데이터 같음, 이미지 37 · 파일 SHA-256 같음 | A9 · B1 · B9 |
| K10 | 사이트맵이 공개 페이지를 담는다 | `sitemap.xml` | URL 목록이 같다 | B10 |
| K11 | 갤러리가 컬렉션 이미지를 보여 준다 | `images.json` | 갤러리 컬렉션 이미지 수가 같다 | B11 |
| K12 | 푸터 문구가 모든 화면에 나온다 | `menus.json` `footer` | 문구가 같다 | — |

⚠ 레거시 결함(keep.md의 ⚠ 표시)은 지금 동작 그대로가 기대값이다. 바꾸려면 사람이 먼저 정한다.

## 완료 기준

### 단계마다 (한 LTS 단계가 끝났다고 말할 조건)

1. `python notes/baseline_lock.py check` → `baseline OK (49 files)`
2. `python manage.py check` → 오류 0
3. `python manage.py makemigrations --check --dry-run` → `No changes detected`
4. DB **복사본**에 `python manage.py migrate` 성공, `showmigrations` 미적용 0
5. `python manage.py test bakerydemo -v 2` → 실패 0 · 오류 0 · skip 늘지 않음
6. 기준값 재추출(`BASELINE_OUT=notes/after-<버전>`) 후 `git diff --no-index notes/baseline notes/after-<버전>` → `meta.json`의 버전 줄 말고 차이 0. 차이가 있으면 줄마다 K 번호와 함께 보고하고 사람이 판단한다
7. 그 단계에서 푼다고 한 problems.md 항목마다 「풀렸는지 확인하는 법」 결과
8. review-diff 스킬의 막는 지적 「없음」
9. 커밋 1개(사람 승인 후), 셋업 · 생성 파일이 끼지 않음

### 전체 (업그레이드가 끝났다고 말할 조건)

- 설치된 버전: `python --version` 3.12.x · Django 6.x · Wagtail 8.1.x
- 단계 조건 1~8을 8.1에서 모두 채움
- `rg "wagtail\.core|edit_handlers|StreamFieldPanel|ImageChooserPanel|SnippetChooserPanel|modeladmin|wagtail.search.models import Query" bakerydemo` → 0건
- problems.md A1~A12 · B1~B12 모두 「풀림」, 근거 출력이 단계 보고에 있음
- K1 ☰ 메뉴 · K7 문의 화면은 브라우저 수동 확인 기록이 있음
- Wagtail · Django 경고(DeprecationWarning)가 새로 생기지 않았거나 목록으로 남김

## 변경 범위

### 고칠 파일 (업그레이드에 필요한 만큼만)

| 파일 | 무엇을 | problems.md |
|---|---|---|
| `requirements.txt` · `requirements/base.txt` · `requirements/production.txt` · `runtime.txt` · `Dockerfile` | 버전 · Python 이미지 | A1 · A2 · A3 |
| `bakerydemo/settings/base.py` · `dev.py` · `production.py` | 앱 목록(`wagtail.core` · modeladmin · debug toolbar), `STORAGES`, 삭제된 설정 | A4 · A7 · A11 · A12 |
| `bakerydemo/urls.py` · `bakerydemo/api.py` | import 경로, debug toolbar 조건부 | A4 · A12 · B8 |
| `bakerydemo/base/models.py` · `base/blocks.py` · `blog/models.py` · `breads/models.py` · `locations/models.py` | import 경로 · 패널 클래스 · StreamField 옵션 | A4 · A6 · A9 |
| `bakerydemo/search/views.py` | `Query` 경로 | A8 |
| `bakerydemo/base/wagtail_hooks.py` | modeladmin 대체 | A7 |
| `bakerydemo/base/templatetags/navigation_tags.py` · `gallery_tags.py` · `base/management/commands/load_initial_data.py` | import 경로 | A4 |
| `bakerydemo/*/migrations/0001~0003_*.py` | **import 줄만** `wagtail.core` → `wagtail.*` | A5 |
| `bakerydemo/*/migrations/` 새 파일 | 업그레이드가 요구하는 새 마이그레이션(StreamField JSON 등) | A9 |
| `bakerydemo/templates/**` | 삭제된 템플릿 태그 · 패키지가 요구할 때만(예: `wagtailfontawesome`) | A3 · B7 |
| `bakerydemo/*/tests*.py` 새 파일 | K1~K12를 지키는 **새** 테스트 추가 | — |
| `notes/after-<버전>/` | 단계별 재추출 기준값(커밋하지 않는다) | — |
| `notes/` 진행 기록 · 단계 보고 | 기록 | — |

### 고치지 않을 파일

| 파일 | 이유 |
|---|---|
| `notes/baseline/**` · `notes/baseline.sha256` · `notes/baseline_lock.py` | 기대값과 그 잠금 |
| `notes/request.md` · `notes/keep.md` · `notes/problems.md` · `notes/gap.md` · `harness/CONTRACT.md` | 기준 문서(바꾸려면 사람이 한다) |
| 한 번 커밋된 테스트 파일의 기대값 · 데이터 · skip | 기대값 |
| `bakerydemo/base/fixtures/**` | 기준값을 만든 데이터 |
| `bakerydemo/static/**` | 화면 자산(업그레이드와 무관) |
| `bakerydemodb` · `bakerydemo/media/**` | 실제 DB와 미디어 |
| `.venv/` | 원본 가상환경(단계마다 새 venv를 쓴다) |
| `CLAUDE.md` · `.claude/**` · `.gitignore` · `.gitattributes` | 하네스(바꾸려면 사람이 한다) |
| ⚠ 결함 코드(`locations/models.py:186-188` 요일 판정 등) | 사람이 정하기 전까지 동작 유지 |
