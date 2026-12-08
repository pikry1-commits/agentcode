# 기능 테스트 설계 (bakerydemo 레거시 → Django/Wagtail 현대화 전 안전망)

- 대상: bakerydemo 64a1021 (Django 4.0, Wagtail 2.16, Python 3.10 venv)
- 범위: 설계만. 테스트 파일·앱 코드 수정 없음. DB는 조회만 했다.
- 표기: **[확인]** = 코드 읽기 또는 `manage.py shell` 조회로 직접 확인. **[추측]** = 확인 안 함.

## 0. 입력 문서 상태

| 스킬이 가정한 문서 | 있음? | 대체 |
|---|---|---|
| notes/keep-N.md / notes/checklist.md | 없음 (작성 시점 notes/ 에는 request.md 만 있었다) | **코드에서 기능 목록을 직접 뽑았다** (아래 F1~F17). checklist.md 가 나오면 대조 필요 |
| harness/CONTRACT-N.md, notes/analysis-N.md, CLAUDE.md 「공통 규칙」 | 없음 | 이 문서가 검증 기준을 대신한다 |
| 기존 테스트 | 없음 (`TestCase` 검색 0건) [확인] | — |
| 뮤테이션 도구 | 없음 (requirements 에 mutmut/cosmic-ray 없음) [확인] | 6장 수동 뮤테이션 |

## 1. 영향 범위(★) 근거 — 업그레이드로 바뀌는 API

| 코드 | 업그레이드 시 변화 | 영향 기능 |
|---|---|---|
| `wagtail.core.*` import (models, fields, urls) | Wagtail 3.0에서 `wagtail.*` 로 이동, 5.0에서 옛 경로 삭제 | 전부 (import 실패 → 시작 불가) |
| `StreamFieldPanel`, `ImageChooserPanel` | 3.0 deprecated, 5.0 삭제 → `FieldPanel` | 관리자 편집 화면 (F15) |
| `StreamField(...)` (use_json_field 없음) | 4.x 경고, 5.0 필수, 6.0 JSONField 마이그레이션 | body 렌더 (F5,F9,F12) |
| `wagtail.search.models.Query` + `add_hit()` | 5.0에서 `wagtail.contrib.search_promotions` 로 이동 | 검색 (F10) |
| `wagtail.contrib.modeladmin` (base/wagtail_hooks.py) | 5.x deprecated, 6.0 삭제 → snippets ViewSet | 관리자 메뉴 (F15) |
| `RoutablePageMixin` `@route` 정규식 | 유지되나 `path()` 스타일 권장, reverse/서브URL 처리 변경 가능 [추측] | 태그 아카이브 (F7) |
| `Site.find_for_request`, `url_path`, `.in_menu()` | 유지, 단 multi-site/URL 캐싱 변경 [추측] | 메뉴·빵부스러기 (F13,F14) |
| `django.core.paginator` 예외 동작 | Django 5.x 유지, 단 `page(None)` 오류 메시지/타입 변경 가능성 [추측] | 페이지네이션 (F3,F10) |
| `AbstractEmailForm` 폼 제출 | 폼 빌더 내부(FormBuilder) 시그니처 변경 이력 있음 | F16 |
| API v2 (`PagesAPIViewSet`) | 필드/필터 직렬화 변경 이력 있음 | F17 |
| `datetime.now()` + `USE_TZ=True` | Django 5.0에서 USE_TZ 기본 True 고정; is_open은 naive now 사용 | 영업 여부 (F11) |

## 2. 연결표 (기능 → 테스트 → 잡으려는 실수)

명명 규칙 제안: `test_<기능>__<조건>__<기대결과>` (예: `test_breads_paginate__page_2_of_13__returns_1_item`). 파일은 앱별 `bakerydemo/<app>/tests/test_<영역>.py`.

| # | 기능 (코드 위치) | ★ | 테스트 이름 | ★이면 잡으려는 회귀 |
|---|---|---|---|---|
| F1 | 홈페이지 렌더 200 (base.HomePage) | ★ | test_home__get__200_and_hero_text | wagtail.core import/StreamField 마이그레이션 깨짐 |
| F2 | 빵 목록: live만, 최신 first_published_at 순 (breads/models.py:182) | ★ | test_breads_list__draft_excluded / test_breads_list__order_newest_first | `.live()` 누락, 정렬 부호 반전 |
| F3 | 빵 목록 페이지네이션 12개/쪽, 잘못된 page→1쪽, 범위초과→마지막쪽 (:195) | ★ | test_breads_paginate__12_items__1_page / __13_items__page2_has_1 / __page_abc__first / __page_999__last / __page_0__last | 12→다른 값, 예외처리 순서 변경, off-by-one |
| F4 | 빵 상세 (원산지·종류·재료 M2M) | ★ | test_bread_detail__shows_origin_type_ingredients | ParentalManyToMany/ClusterableModel 변화 |
| F5 | 블로그 목록 date_published 내림차순, live만 (blog/models.py:170) | ★ | test_blog_index__order_by_date_desc / __draft_excluded | 정렬 반전, `.live()` 누락 |
| F6 | 블로그 저자 목록 authors() (:95) | | test_blog_authors__two_people__in_sort_order | — |
| F7 | 태그 아카이브 /blog/tags/<slug>/: 해당 태그만, 없는 태그→index로 redirect+메시지, /tags/ → redirect (:183) | ★ | test_tag_archive__existing__only_tagged / __unknown__302_and_message / __no_tag__302 | RoutablePage 라우팅 변경, 리다이렉트 대상 |
| F8 | 태그 URL 생성 get_tags = parent.url + 'tags/' + slug (:110) / get_child_tags 정렬·중복제거 (:213) | ★ | test_blog_get_tags__url_format / test_child_tags__dedup_sorted | page.url 끝 슬래시 처리 변화 |
| F9 | 위치 목록 title 오름차순 live (locations/models.py:110) | | test_locations_index__order_by_title | — |
| F10 | 검색: q 없음→빈 결과, q 있음→Blog/Bread/Location만, 10개/쪽, Query hit 기록 (search/views.py) | ★ | test_search__no_query__empty / __matches_bread_title / __standard_page_not_returned / __11_results__page2_has_1 / __records_query_hit | Query 모델 이동, 검색 백엔드 변경, 페이지 크기 |
| F11 | 영업 중 is_open: 오늘 요일 + opening ≤ now ≤ closing (양끝 포함) (locations/models.py:183) | ★ | test_is_open__at_opening__true / __1min_before_opening__false / __at_closing__true / __1min_after_closing__false / __closed_day__false / __tuesday__(현재 버그 기록) | lte/gte → lt/gt 변경, 시간대(aware/naive) 변경, 요일 코드 |
| F12 | 위치 상세 lat/long 분리 (get_context) | | test_location_context__lat_long_split | — |
| F13 | 상단 메뉴: live+in_menu 자식, active = url_path prefix (navigation_tags.py) | ★ | test_top_menu__only_live_in_menu / __active_flag_prefix | in_menu/Site API 변화 |
| F14 | 빵부스러기: depth≤2 비움, 그 외 depth>1 조상 | ★ | test_breadcrumbs__home_empty / __depth3_two_items | treebeard/Page 쿼리 변화 |
| F15 | 관리자: 페이지 편집 화면 200, Wagtail Bakery 메뉴(modeladmin) 목록 200 | ★ | test_admin_edit_bread__200 / test_admin_modeladmin_people_index__200 | Panel 삭제, modeladmin 삭제 |
| F16 | 문의 폼 제출 → FormSubmission 1건 + thank-you 렌더 | ★ | test_form_page__post_valid__creates_submission | FormBuilder 변경 |
| F17 | API /api/v2/pages/ ?type=breads.BreadPage 개수 | ★ | test_api_pages__filter_type__count | API 직렬화 변경 |
| F18 | 푸터 텍스트: FooterText 첫 행 body, 없으면 "" | | test_footer__none__empty / __one__body | — |
| F19 | 사이트맵 /sitemap.xml 에 live 페이지만 | ★ | test_sitemap__live_only | contrib.sitemaps 변경 |
| F20 | 갤러리: collection 의 이미지 | | test_gallery_tag__images_of_collection | — |

기능 20개 / ★ 15개 (F1,2,3,4,5,7,8,10,11,13,14,15,16,17,19).

## 3. 기능별 최소 데이터와 기대값 (규칙 → 식 → 값)

공통: setUp 팩토리로 Root(depth1) → HomePage(depth2) → 각 IndexPage(depth3) → 자식(depth4). Site(root_page=HomePage, is_default_site=True).

### F3 빵 페이지네이션 (★ 경계: 12 / 13)
규칙: per_page=12, 쪽수 = ceil(N/12); page 비정수/없음 → 1쪽; 범위 밖 정수(0 포함) → 마지막 쪽 (Django `validate_number`: <1 → EmptyPage).
| 데이터 N | 요청 page | 기대 number | 기대 항목 수 | 식 |
|---|---|---|---|---|
| 12 | 없음 | 1 | 12 | ceil(12/12)=1 |
| 12 | 2 | 1 | 12 | 범위 초과 → num_pages=1 |
| 13 | 1 | 1 | 12 | |
| 13 | 2 | 2 | 1 | 13-12 |
| 13 | abc | 1 | 12 | PageNotAnInteger |
| 13 | 0 | 2 | 1 | EmptyPage → 마지막 |
| 13 | 3 | 2 | 1 | |
첫 항목 = first_published_at 가장 최근. 데이터: 초안 1개를 추가해 N에 안 셈을 확인.

### F10 검색 페이지네이션 (★ 10 / 11)
규칙: per_page=10. 공통 단어("rye")를 제목에 가진 BreadPage 11개 → page=2 항목 1개; 10개면 page=2 → 마지막쪽(1) 10개. StandardPage 제목 "rye" 는 결과에 없어야 함 (DB 백엔드 분기, 하드코딩 3모델). Query.get("rye").hits 증가 1 (daily hits 합). 주의: 검색 색인은 database 백엔드에서 저장 시 갱신되는지 확인 필요 [추측] — 필요하면 `update_index` 호출.

### F11 is_open (★ 경계 4개 + 요일)
규칙: 오늘 요일 행이 있고 `opening_time <= now.time() <= closing_time` (양끝 포함, 코드 `lte/gte`) → True. 시간은 **naive 서버 로컬 now** (USE_TZ 무관). 테스트는 `bakerydemo.locations.models.datetime` 을 mock 하여 고정.
데이터: MON 09:00–17:00 한 행, SUN closed(시각 None).
| now (월요일) | 기대 |
|---|---|
| 08:59 | False |
| 09:00 | True (경계) |
| 17:00 | True (경계) |
| 17:01 | False |
| 일요일 12:00 | False (시각 null → 비교 불일치) |
| 화요일 12:00, 행 day='TUES' 09–17 | **규칙값 True / 현재값 False** (아래 5장) |

### F5/F7/F8 블로그
데이터: 게시글 A(date 2020-01-02, tags=[yeast]), B(2020-01-01, tags=[yeast, fire]), C 초안(2020-01-03, tags=[fire]).
- 목록 순서 = [A, B] (C 제외, date desc).
- /blog/tags/fire/ → [B] 만 (C 초안 제외). /blog/tags/none/ → 302 → /blog/, 메시지 'There are no blog posts tagged with "none"'. /blog/tags/ → 302, 메시지 없음.
- B.get_tags url = '/blog/tags/yeast', '/blog/tags/fire' (끝 슬래시 없음 — 식: '/' + join(strip('/')) ).
- get_child_tags → 정렬 [fire, yeast] (Tag 정렬은 name 기준 [추측: Tag.__lt__ 미정의 시 sorted 실패 가능 — 현재 DB에서는 동작 확인함]).

### F13/F14 메뉴·빵부스러기
데이터: Home 아래 Breads(show_in_menus=True, live), About(show_in_menus=False), Draft(show_in_menus=True, live=False). 기대 top_menu = [Breads]. calling_page=Bread 상세 → Breads.active=True. 빵부스러기: Home → (); Breads 상세(depth4) → [Home, Breads, 상세] (depth>1, inclusive).

### F2/F9/F12/F18 등
- F2: 빵 3개 first_published_at t1<t2<t3 → [t3,t2,t1].
- F9: 제목 "Vik","Hof" → [Hof, Vik].
- F12: lat_long "64.1, -21.9" → lat "64.1", long " -21.9" (앞 공백 그대로 — 현재 규칙).
- F18: FooterText 0행 → ""; 2행 → 첫 행(pk 순 [추측: Meta ordering 없음]).

## 4. 실행 구조 제안

- 기반: `wagtail.test.utils.WagtailPageTestCase`(현대) / 레거시에선 `wagtail.tests.utils.WagtailPageTests` — 업그레이드 시 import 경로가 바뀌므로 **`django.test.TestCase` + 자체 팩토리**를 기본으로 하고 Wagtail 전용 assert(assertCanCreateAt 등)는 F15 에만 쓴다.
- 데이터: base/fixtures/bakerydemo.json 은 크고 이미지 파일 의존 → 회귀 경계 테스트엔 쓰지 않음. `setUpTestData` 에서 `parent.add_child(instance=...)` 팩토리 함수(`tests/factories.py`). fixture 기반 스모크 1개(F1, 전체 페이지 200 순회)만 별도.
- 시간: `unittest.mock.patch('bakerydemo.locations.models.datetime')` 로 now 고정.
- 검색: 테스트 settings 에 database 백엔드 유지, 데이터 저장 후 `call_command('update_index')`.
- 실행: `.venv\Scripts\python.exe manage.py test bakerydemo --settings=bakerydemo.settings.dev -v 2` (경계만: `manage.py test bakerydemo.breads bakerydemo.locations bakerydemo.search`).

## 5. 규칙값 vs 현재값 (manage.py shell, 조회만, 2026-12-08)

| 항목 | 규칙값 | 현재값 | 일치 | 근거 |
|---|---|---|---|---|
| 빵 live 수 / 쪽수 | 11 / ceil(11/12)=1 | 11 / 1 | O | [확인] |
| page=None,1,2,abc,0,999 | 모두 1쪽 11개 | 모두 1쪽 11개 | O | [확인] (N<12 이라 경계 검증 불가 → 테스트 데이터 필요) |
| 블로그 순서 | date desc | 2019-03-21 … 2019-01-12 내림차순 6개 | O | [확인] |
| child tags | 정렬·중복제거 | baking,dessert,fermentation,fire,grain,sandwich,soda,yeast | O | [확인] |
| 태그 URL | /blog/tags/<slug> | '/blog/tags/yeast' | O | [확인] |
| FooterText | 1행 body | 1행 존재 | O | [확인] |
| **is_open 화·목** | DAY_CHOICES 에 TUES/THUR 행이 있으면 화/목에도 시간 내 True | `strftime('%a').upper()` = 'TUE'/'THU' ≠ 'TUES'/'THUR' → **화·목은 항상 False** | **X (불일치, 고치지 않음)** | 코드 locations/models.py:185 + choices.py [확인]; `strftime` 값은 python으로 확인 [확인]; 실제 is_open 호출은 안 함 |
| is_open 시간대 | 업무상 매장 현지(아이슬란드=UTC) | 서버 로컬 naive now (Windows 로컬 시각) | 위험 | [확인: 코드], 영향은 [추측] |
| lat/long | 숫자 | 'Reykjavik' long=' -21.950953' (앞 공백) | 표시만 영향 [추측] | [확인] |
| 검색 hit 기록 | q 있으면 +1 | 미실행 (DB 쓰기 금지) | 미확인 | |

→ 회귀 테스트로 F11 화요일 케이스를 넣으면 **현재 코드에서 실패**한다. 스킬 규칙상 테스트도 코드도 고치지 말고 사람에게 판단을 묻는다: (a) 현재 동작(화·목 False)을 고정할지, (b) 버그로 보고 재현 테스트로 분리할지.

## 6. 수동 뮤테이션 (도구 없음)

| ★ | 위치 | 변경 | 잡는 테스트 |
|---|---|---|---|
| F3 | breads/models.py:197 | `12` → `11` / `13` | test_breads_paginate__13_items__page2_has_1, __12_items__1_page |
| F3 | :202-203 | EmptyPage → `paginator.page(1)` | __page_999__last, __page_0__last |
| F2 | :184 | `'-first_published_at'` → `'first_published_at'` | test_breads_list__order_newest_first |
| F2/F5 | :183, blog:172 | `.live()` 삭제 | __draft_excluded |
| F5 | blog/models.py:174 | `'-date_published'` → `'date_published'` | test_blog_index__order_by_date_desc |
| F7 | blog:190 | `return redirect(self.url)` → `pass` 후 진행 | __unknown__302_and_message |
| F8 | blog:117 | `'tags'` → `'tag'` | test_blog_get_tags__url_format |
| F10 | search/views.py:48 | `10` → `20` | test_search__11_results__page2_has_1 |
| F10 | :39-42 | `query.add_hit()` 삭제 | __records_query_hit |
| F10 | :28 | bread_results 를 page_ids 에서 제외 | __matches_bread_title |
| F11 | locations/models.py:190 | `opening_time__lte` → `__lt` | test_is_open__at_opening__true |
| F11 | :191 | `closing_time__gte` → `__gt` | test_is_open__at_closing__true |
| F11 | :191 | `__gte` → `__lte` (방향 반전) | __1min_after_closing__false |
| F13 | navigation_tags.py:42 | `.in_menu()` 삭제 | test_top_menu__only_live_in_menu |
| F14 | :84 | `depth <= 2` → `depth <= 1` | test_breadcrumbs__home_empty |

돌려 본 뮤테이션 없음 (테스트가 아직 없으므로) — 모두 [추측: 잡을 것으로 설계].

## 7. 확인 못한 것

- notes/checklist.md 미존재 → 기능 목록은 코드 기반. 대조 필요.
- 템플릿 측 규칙(home 의 featured section 개수 등)은 읽지 않음.
- F15/F16/F17/F19 현재값: 쓰기·서버 기동이 필요해 미확인.
- is_open 실제 호출, 검색 결과·hit 기록: 미실행.
