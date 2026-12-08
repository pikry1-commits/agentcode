# 문제 목록 — 업그레이드에서 풀어야 할 것

출처: `gap.md`에서 두 가지만 골랐다.
- 올리기를 막는 줄: A1~A12 전부
- `keep.md`의 기능을 깨뜨릴 수 있는 줄: B1~B12

이번에 뺀 줄:
- **B13 다국어:** `keep.md`에 없는 기능이다. API의 `locale` 값 변화는 B8 스냅샷 비교에서 같이 걸린다.
- **B14 `USE_L10N`:** 설정을 정리하는 일이고, 기능에 미치는 영향은 추측이다.
- **B15 `load_initial_data`:** 관리 명령이라 `keep.md` 범위 밖이다. A4를 고치면 함께 풀린다.

확인 명령은 모두 저장소 루트에서 `.venv\Scripts\python.exe`로 실행하는 것을 전제로 한다.

## 1. 올리기를 막는 것

| # | 문제 | 근거 | 풀렸는지 확인하는 법 |
|---|---|---|---|
| A1 | 버전 고정 | `requirements/base.txt:1,3` | `pip install -r requirements.txt` 후 `python -c "import django, wagtail; print(django.__version__, wagtail.__version__)"` → `6.x` `8.1.x`가 나와야 한다 |
| A2 | Python 버전 | `runtime.txt:1`, `Dockerfile:1` | `python --version` → 3.12.x. 두 파일에도 3.12가 적혀 있어야 한다 |
| A3 | 함께 깔리는 패키지(fontawesome, debug toolbar) | `requirements/base.txt:4-5` | `pip check` 결과가 "No broken requirements". 서버를 띄운 뒤 아무 공개 페이지를 열어 아이콘이 보이는지 확인 |
| A4 | `wagtail.core` import | `settings/base.py:60`, `urls.py:9`, 앱 코드 다수(gap.md A4) | `rg "wagtail\.core" bakerydemo --glob "!**/migrations/**"` 결과 0건. `python manage.py check` 통과 |
| A5 | 마이그레이션 파일의 `wagtail.core` | `*/migrations/0001_initial.py`, `0002/0003_auto_20170329_0055.py` 6-11행 | `rg "wagtail\.core" bakerydemo` 결과 0건. 빈 DB에서 `python manage.py migrate` 성공 |
| A6 | 삭제된 패널 클래스 | `base/models.py:8-19…`, `blog/models.py:13-18…`, `breads/models.py:7-14…`, `locations/models.py:10-13…` | `rg "StreamFieldPanel\|ImageChooserPanel\|SnippetChooserPanel\|edit_handlers" bakerydemo` 결과 0건. 관리자에서 각 페이지 타입의 편집 화면이 열린다 |
| A7 | modeladmin 삭제 | `settings/base.py:57`, `base/wagtail_hooks.py:1,71-72` | `rg "modeladmin" bakerydemo` 결과 0건(또는 `wagtail_modeladmin` 패키지로 교체). 관리자 메뉴에 Bread · Bakery 그룹이 그대로 있다 |
| A8 | 검색 기록 `Query` 이동 | `search/views.py:6,38` | `rg "wagtail.search.models import Query" bakerydemo` 결과 0건. `/search/?q=bread` 응답 200 |
| A9 | StreamField JSON 전환 | `base/models.py:124,174,306,350`, `blog/models.py:70`, `breads/models.py:101`, `locations/models.py:142` | `python manage.py makemigrations --check --dry-run` → "No changes detected"(전환 마이그레이션이 이미 만들어져 있다는 뜻). 본문 내용은 B1에서 확인 |
| A10 | 단계 없이 한 번에 올리기 | 레거시 wagtail 2.16 | 단계마다 `python manage.py migrate` 성공과 `python manage.py showmigrations` 미적용 0건을 기록. 각 단계의 커밋이 남아 있는지 확인 |
| A11 | 저장소 설정(`STORAGES`) | `settings/production.py:92,101,110` | `DJANGO_SETTINGS_MODULE=bakerydemo.settings.production python manage.py check --deploy` 통과, `collectstatic --noinput` 성공 |
| A12 | debug toolbar를 조건 없이 불러옴 | `urls.py:5,24`, `settings/base.py:66,78` | debug toolbar를 제거한 환경에서 production 설정으로 `python manage.py check` 통과 |

## 2. `keep.md`의 기능을 깨뜨릴 수 있는 것

| # | 기능 | 근거 | 풀렸는지 확인하는 법 |
|---|---|---|---|
| B1 | ★ 데이터 그대로: 본문 | StreamField 7곳 | **올리기 전에** 각 페이지 본문 블록을 덤프해 둔다(`manage.py shell`에서 `[(p.id, list(p.specific.body.raw_data)) for p in Page.objects.all() if hasattr(p.specific,'body')]`를 JSON으로 저장). 올린 뒤 같은 덤프를 떠서 diff가 0건. 페이지 · 이미지 개수도 함께 비교 |
| B2 | ★ 블로그 태그 필터 | `blog/models.py:12,133,181-198` | `/blog/tags/<있는 slug>/` → 200이고 그 태그의 글만 나온다. `/blog/tags/없는태그/` → 302 후 안내 메시지. `/blog/tags/` → 302 |
| B3 | ★ 블로그 글 순서 | `blog/models.py:172-174` | `/blog/` 글 제목 순서를 올리기 전후로 저장해 비교(같아야 한다) |
| B4 | ★ 검색 | `search/views.py:6,38,48-54`, `settings/base.py:179-183` | 미리 정한 검색어 몇 개(예: `bread`, `london`, 블로그 제목 단어)의 결과 목록을 전후로 비교. 글 · 빵 · 매장이 나오는지, 검색 후 관리자 Search Terms 화면에 기록이 생기는지 확인 |
| B5 | ★ 문의 → 감사 화면 | `base/models.py:18,330-357`, `templates/base/form_page.html:27` | 문의 페이지에서 정상 입력 후 제출 → 감사 화면. 관리자 Forms 제출 목록에 같은 필드 이름(키)으로 저장된다 |
| B6 | ★ 매장 영업 상태 | `locations/models.py:186-188`, `settings/base.py:148,154` | 매장 상세 화면에 영업시간 표와 상태 문구가 보인다. 시각을 고정하는 테스트로 여는 시각 1분 전/정각, 닫는 시각 정각/1분 후를 전후로 비교. 화 · 목 결함은 결정한 기준(현재 동작 유지 또는 버그 수정)대로 결과가 나와야 한다 |
| B7 | ★ 메뉴 · ☰ 버튼 | `templates/tags/top_menu.html:7`, `templates/includes/head.html:30` | 모든 메뉴 링크가 200. 브라우저 폭을 768px 미만으로 줄여 ☰을 누르면 메뉴가 열린다. 콘솔에 JS 오류가 없다 |
| B8 | ★ `/api/v2/pages/` 응답 그대로 | `bakerydemo/api.py:1-15` | **올리기 전에** `/api/v2/pages/`, `/api/v2/pages/<id>/`, `?type=blog.BlogPage&fields=*`의 응답 JSON을 저장. 올린 뒤 키 이름과 값을 비교(새로 생긴 키는 따로 목록으로 만들어 허용 여부를 판단) |
| B9 | ★ 데이터 그대로: 이미지 | `templates/base/home_page.html:7,31`, `templates/tags/gallery.html:4` 등 | 이미지 개수와 원본 파일 경로를 전후로 비교. 공개 페이지의 모든 `<img src>`가 200(렌디션이 새로 만들어지는지 확인) |
| B10 | 사이트맵 | `urls.py:8,22` | `/sitemap.xml`이 200이고 올바른 XML. URL 목록이 전후로 같다 |
| B11 | 갤러리 | `base/templatetags/gallery_tags.py:3` | 갤러리 페이지의 이미지 개수가 전후로 같다 |
| B12 | 빵 페이지 나누기 | `breads/models.py:195-203`, `templates/breads/breads_index_page.html:41` | `/breads/?page=1`, `?page=abc`, `?page=999`가 모두 200이고 결과가 전후로 같다 |

## 순서 주의
B1 · B3 · B4 · B8 · B9는 올리기 **전에** 레거시 상태에서 비교 기준값을 떠 두어야 확인할 수 있다.
