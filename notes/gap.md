# 업그레이드 갭 — bakerydemo → Wagtail 8.1 · Django 6 · Python 3.12

기준: 레거시 커밋 e6ce35a (Wagtail 2.16, Django 4.0, Python 3.10/3.9). 코드는 고치지 않았다.
근거 줄은 grep으로 확인했다. 각 버전 변경 내용은 Wagtail 2.x→6.x, Django 4.0→5.x에 대해 알고 있는 지식 기준이다. Wagtail 8.1 · Django 6 릴리스 노트로 확인하지 않았고, 그런 항목은 「추측」으로 표시했다.
기능 이름과 ★ 표시는 `keep.md`와 같다.

## A. 올리기를 막는 것 (이대로면 설치 · 기동 · 마이그레이션이 실패)

| # | 막는 것 | 근거(파일:줄) | 이유 |
|---|---|---|---|
| A1 | 버전이 고정돼 있음 | `requirements/base.txt:1` `Django>=4.0,<4.1`, `:3` `wagtail>=2.16,<2.17` | 목표 버전이 설치되지 않는다 |
| A2 | Python 버전 지정 | `runtime.txt:1` `python-3.10.2`, `Dockerfile:1` `python:3.9-slim` | 3.12가 아니다. Django 6은 3.12 이상이 필요하다 |
| A3 | 함께 깔리는 패키지 | `requirements/base.txt:4` `wagtailfontawesome<1.2`, `:5` `django-debug-toolbar<4` | 오래된 버전대라 새 Django · Wagtail과 맞지 않을 가능성이 있다(추측). wagtailfontawesome은 관리가 멈춘 패키지다 |
| A4 | `wagtail.core` 경로가 Wagtail 5에서 삭제됨 | `settings/base.py:60` · `urls.py:9` · `base/blocks.py:3` · `base/models.py:16-17` · `blog/models.py:14-15` · `breads/models.py:10-11` · `locations/models.py:9,11` · `search/views.py:5` · `base/templatetags/navigation_tags.py:3` · `base/management/commands/load_initial_data.py:8` | import 오류로 앱이 뜨지 않는다 → `wagtail` / `wagtail.models` / `wagtail.fields` / `wagtail.blocks`로 바꿔야 한다 |
| A5 | 기존 마이그레이션 파일도 `wagtail.core`를 씀 | `base/migrations/0001_initial.py:8-9`, `base/migrations/0002_auto_20170329_0055.py:6-7`, `blog/migrations/0001_initial.py:10-11`, `blog/migrations/0003_auto_20170329_0055.py:6-7`, `breads/migrations/0001_initial.py:8-9`, `breads/migrations/0003_auto_20170329_0055.py:6-7`, `locations/migrations/0001_initial.py:9-10`, `locations/migrations/0003_auto_20170329_0055.py:6-7` | `migrate`가 import 단계에서 실패한다 |
| A6 | `wagtail.admin.edit_handlers` 경로와 `StreamFieldPanel` · `ImageChooserPanel` · `SnippetChooserPanel` 삭제(Wagtail 5) | `base/models.py:8-19,60,129-130,253,261,265,320-321,356-357` · `blog/models.py:13,16,18,38,82-83,156` · `breads/models.py:7-8,14,127-128,174` · `locations/models.py:10,13,123,169-170` | import 오류가 난다 → `wagtail.admin.panels.FieldPanel`로 바꿔야 한다 |
| A7 | `wagtail.contrib.modeladmin` 삭제(Wagtail 6) | `settings/base.py:57`, `base/wagtail_hooks.py:1,71-72` | 앱이 뜨지 않는다 → snippet ViewSet이나 `wagtail-modeladmin` 패키지로 바꿔야 한다 |
| A8 | 검색 기록 `Query` 모델 이동 | `search/views.py:6,38` (`wagtail.search.models.Query`) | Wagtail 6에서 import 오류가 난다 → `wagtail.contrib.search_promotions.models.Query`로 바꿔야 한다. 이 앱은 이미 `settings/base.py:44`에 들어 있다 |
| A9 | StreamField에 `use_json_field` 필요 | `base/models.py:124,174,306,350` · `blog/models.py:70` · `breads/models.py:101` · `locations/models.py:142` | Wagtail 4~5에서는 경고만 나고, 6부터 JSONField가 기본이 된다. 기존 데이터를 옮기는 마이그레이션이 필요하다 |
| A10 | 단계 없이 한 번에 올리기 | 레거시 `wagtail 2.16` | Wagtail 마이그레이션 정리(squash) 때문에 중간 버전을 거쳐야 할 수 있다(추측). LTS를 하나씩 거치는 경로가 안전하다 |
| A11 | 저장소 설정 방식 | `settings/production.py:92` `STATICFILES_STORAGE`, `:101,110` `DEFAULT_FILE_STORAGE` | Django 5.1에서 삭제됐다 → `STORAGES` 딕셔너리로 바꿔야 한다. 운영 설정에만 해당한다 |
| A12 | debug toolbar를 조건 없이 불러옴 | `urls.py:5,24`, `settings/base.py:66,78` | 공통 설정에 들어 있어서, 운영이나 새 환경에서 패키지가 없거나 버전이 맞지 않으면 기동이 실패한다 |

## B. 올리면 깨질 수 있는 기능 (기동은 되지만 동작이 달라질 위험)

| # | 기능(keep.md) | 근거(파일:줄) | 깨질 수 있는 이유 |
|---|---|---|---|
| B1 | ★ 데이터 그대로: 모든 페이지 본문 | StreamField 7곳(A9) | 텍스트에서 JSON으로 바뀌는 마이그레이션 중 블록 데이터가 바뀌거나 사라질 위험 |
| B2 | ★ 블로그 태그 필터 | `blog/models.py:12,133,181-198` (RoutablePageMixin, `@route` 정규식) | 라우팅 API 변경(`re_path`/`path` 처리, `serve_preview` 시그니처). 태그 뷰가 `page`를 넘기지 않는 기존 결함(`:194-197`)이 새 템플릿 태그에서는 오류가 될 수 있다 |
| B3 | ★ 블로그 글 순서 | `blog/models.py:172-174` | 쿼리 자체는 안정적이다. 다만 `date_published` 값이 같은 글끼리의 순서는 보장되지 않는다 |
| B4 | ★ 검색 | `search/views.py:6,38,48-54`, `settings/base.py:179-183` | `Query` 이동(A8), database 검색 백엔드 동작 변경(Wagtail 5에서 새로 구현) → 결과 집합과 순서가 바뀔 수 있다 |
| B5 | ★ 문의 → 감사 화면 | `base/models.py:18,330-357` (AbstractEmailForm), `templates/base/form_page.html:27` | 폼 빌더 API와 `get_form_fields`, `clean_name` 처리 변경으로 필드 이름(제출 데이터의 키)이 달라질 수 있다 |
| B6 | ★ 매장 영업 상태 | `locations/models.py:186-188` `datetime.now()` + `strftime('%a')`, `settings/base.py:148,154` | 버전과는 상관없는 기존 결함(화 · 목 판정). 새 환경에서 서버 시간대가 다르면 결과가 달라진다 |
| B7 | ★ 메뉴 · ☰ 버튼 | `templates/tags/top_menu.html:7`, `templates/includes/head.html:30` `{% load wagtailfontawesome %}` | wagtailfontawesome이 호환되지 않으면 템플릿 로드가 실패한다(A3). ☰ 버튼은 정적 Bootstrap JS라서 영향이 적다 |
| B8 | ★ `/api/v2/pages/` 응답 그대로 | `bakerydemo/api.py:1-15` | Wagtail 버전마다 `meta`에 들어가는 필드(`locale`, `alias_of` 등)와 `html_url` · `detail_url` 형식이 달라질 수 있다 → 응답 스냅샷 비교가 필요하다 |
| B9 | ★ 데이터 그대로: 이미지 | `{% image … %}` 템플릿 태그(예: `templates/base/home_page.html:7,31`, `templates/tags/gallery.html:4`) | 렌디션 파일 이름과 URL 규칙, 그리고 `{% image %}`의 HTML 속성(`decoding`, `loading` 등)이 바뀔 수 있다 |
| B10 | 사이트맵 | `urls.py:8,22` | 내부 API는 안정적이다. `lastmod` 형식과 절대 URL(Site 포트 8000)은 다시 확인해야 한다 |
| B11 | 갤러리 | `base/templatetags/gallery_tags.py:3` | 컬렉션과 이미지 쿼리는 안정적이다(위험 낮음) |
| B12 | 빵 페이지 나누기 | `breads/models.py:195-203`, `templates/breads/breads_index_page.html:41` | Django Paginator 예외 처리는 그대로다(위험 낮음) |
| B13 | 다국어 · 번역 | `settings/base.py:56,59,189-194` (`wagtail.locales`, `simple_translation`) | Wagtail 버전마다 locale 앱 구성이 바뀐다. URL이나 API의 `locale` 값에 영향이 갈 수 있다(추측) |
| B14 | 설정 정리 | `settings/base.py:152` `USE_L10N` | Django 5에서 삭제됐다. 기동에는 영향이 없을 것으로 본다(추측). 날짜 · 숫자 표기는 다시 확인해야 한다 |
| B15 | 관리 명령 `load_initial_data` | `base/management/commands/load_initial_data.py:8` | A4와 같은 import 오류. 초기 데이터 적재 절차가 깨진다 |

## 제안하는 진행 순서
1. **테스트를 먼저 고정:** 올리기 전에 지금 코드 기준으로 `keep.md`의 ★ 항목을 테스트로 고정한다. 특히 B1(본문 블록), B8(API 응답), B9(이미지)는 응답 스냅샷으로 남겨 둔다.
2. **LTS 단계로 올리기:** 2.16 → 4.1 → 5.2 → 6.x → (7.x) → 8.1 순서로 한 단계씩 올리고, 단계마다 테스트를 통과시킨다.
   - A4 · A6 · A9는 4.1~5.2 구간에서 처리한다.
   - A7 · A8은 6.x 구간에서 처리한다.
   - Python과 Django는 각 Wagtail 버전이 지원하는 범위에 맞춰 함께 올린다.
3. **Wagtail 8.1 · Django 6 릴리스 노트로 다시 확인:** 「추측」 항목과 6.x 이후의 변경을 실제 노트와 대조한다.
