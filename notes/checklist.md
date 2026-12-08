# bakerydemo 기능 체크리스트 (현대화 전 기능 중심 테스트 설계)

## 0. 범위 · 버전 · 사용법

- **대상**: Wagtail bakerydemo, 커밋 `64a1021` (2022-04-11) 레거시 원본. 이 문서는 코드에 **실제로 있는** 기능만 다룬다.
- **스택 버전** (`requirements/base.txt`): Django `>=4.0,<4.1`, Wagtail `>=2.16,<2.17`, wagtailfontawesome 1.1.x, django-debug-toolbar 3.x. DB는 SQLite (`bakerydemodb`), 검색 백엔드는 `wagtail.search.backends.database` (`settings/base.py`). production 설정에서는 env에 따라 Postgres, Elasticsearch, S3/GCS, Redis 캐시를 쓴다.
- **테스트 기준 데이터**: `python manage.py load_initial_data` → `bakerydemo/base/fixtures/bakerydemo.json` (+ `fixtures/media`). 테스트에서는 `fixtures = ['bakerydemo.json']`로 쓰되, 미디어 파일 복사가 필요하면 `call_command('load_initial_data')`를 쓴다.
- **확인 방법**:
  - (A) Django test client: `self.client.get(url)` → status, `assertContains`.
  - (M) 수동 확인: 개발 서버 `http://127.0.0.1:8040`. 2026-12-08에 상태코드를 실측했고, 결과는 각 항목에 "실측"으로 적었다.
- **사용법**: 각 항목의 `[ ]`는 현대화 전후에 같은 결과가 나오는지 확인하는 회귀 체크다. "⚠ 주목"은 레거시의 현재 동작(버그 포함)이다. 테스트는 **현재 동작을 고정(characterization)**하고, 수정하기로 결정하면 그때 기대값을 바꾼다.
- **Site 주의**: fixture의 Site는 `127.0.0.1:8000`이고 `is_default_site=True`다. 그래서 다른 포트나 testserver로 요청해도 기본 Site로 fallback된다. 절대 URL(sitemap, API `detail_url`)에는 `:8000`이 찍힌다.

페이지 트리 (fixture, 루트 pk=1 아래):

```
/home/ (HomePage 60)
├─ breads/ (BreadsIndexPage 3) ─ 11 BreadPage (34,35,36,37,39,40,42,49,53,57,59)
├─ blog/ (BlogIndexPage 61) ─ 6 BlogPage (62,68,72,73,74,77)
├─ locations/ (LocationsIndexPage 63) ─ 6 LocationPage (64,65,66,67,78,79)
├─ contact-us/ (FormPage 69)
├─ gallery/ (GalleryPage 70, collection=Bakeries)
└─ about/ (StandardPage 76)
```

---

## 1. 공개 페이지

### F01 홈페이지 (HomePage)
근거: `base/models.py: HomePage`, `templates/base/home_page.html`
- [ ] `/`가 200을 반환하고, 다음이 렌더링된다: 히어로 이미지(`fill-1920x600`), `hero_text`, CTA, 프로모 블록, body StreamField, 추천 섹션 1/2/3(자식 페이지를 각각 최대 4/3/6개).
- **검증**: GET `/` → 200 (실측 200). 응답에 `hero_text` 문구("A sample site designed to demonstrate…"), CTA 링크 `href="/about/"`(hero_cta_link=76), promo_title "Our most excellent brea…"가 있어야 한다. 섹션 1~3에 지정된 인덱스의 자식 링크가 각각 ≤4, ≤3, ≤6개인지 센다.
- **데이터셋 커버리지**: fixture에는 모든 필드가 채워진 상태만 있다. 부족한 케이스: `hero_cta_link=None`(링크 없이 텍스트만 나와야 함), promo 3필드가 모두 비어 있음(블록 숨김), `featured_section_N=None`, 자식이 0개인 섹션, `image=None`. `image=None`이면 `{% image None … as image %}`는 빈 값을 주고 style url이 빈 문자열이 된다(500은 아님). 섹션 3이 6개 제한을 넘는지는 breads(11개)를 지정해 확인한다. → setUp 팩토리로 만든다(§5).

### F02 StandardPage (About)
근거: `base/models.py: StandardPage`, `templates/base/standard_page.html`
- [ ] `/about/`이 200을 반환하고 title, introduction, 이미지, body StreamField가 나온다.
- **검증**: GET `/about/` → 200(실측). "Things to know about this demo site"와 "Welcome to the Wagtail Demo Site!"가 포함되는지 본다.
- **데이터 커버리지**: image/introduction/body가 빈 StandardPage는 없다 → 팩토리로 만든다.

### F03 StreamField 블록 렌더링
근거: `base/blocks.py`(heading/paragraph/image/block_quote/embed), `templates/blocks/*.html`
- [ ] 5종 블록이 각자의 템플릿으로 렌더링된다. heading은 `size`(h2/h3/h4/빈값)를 따르고, image_block은 caption과 attribution을 표시하며, blockquote는 attribute_name이 있을 때 출처를 표시한다.
- **검증**: (A) 페이지 body에 블록을 하나씩 넣은 팩토리 페이지를 만들고 태그와 클래스를 assert한다. embed는 외부 호출을 하므로 `wagtail.embeds` finder를 mock한다.
- **데이터 커버리지**: fixture에서 paragraph/heading/image_block이 쓰이는지는 body JSON에서 확인할 수 있다(blog 본문). `size=''`인 heading, attribution이 없는 quote, embed 블록은 fixture에서 확인되지 않았다 → 팩토리로 만든다.

### F04 블로그 인덱스
근거: `blog/models.py: BlogIndexPage.get_context, get_child_tags`, `templates/blog/blog_index_page.html`
- [ ] `/blog/`가 live인 BlogPage 6개를 `-date_published` 순으로 나열한다. 각 항목에 이미지 `fill-850x450-c50`, introduction 15단어, 날짜와 저자가 나오고, 상단에 전체 태그 목록(정렬, 중복 제거)이 나온다.
- **검증**: GET `/blog/` → 200(실측). 제목 순서: Icelandic Baking Show(03-21) → Desserts(02-24) → Bread and Circuses(02-14) → Joy of Soda(02-08) → Sliced Bread(02-02) → Wild Yeast(01-12). 태그 링크 `/blog/tags/<slug>/`가 13개 이하인지 확인한다(태그 13개 중 실제로 연결된 것만).
- **데이터 커버리지**: 있음: 태그 1개(Desserts), 2개, 3개(Joy of Soda). 저자 1명과 2명(73, 74). 부족함: 태그 0개, `date_published=None`(정렬할 때 NULL 위치가 DB마다 다르므로 현대화 회귀 포인트다), 저자 0명(admin은 min_num=1로 막지만 코드상 생성은 가능하다), image=None, **draft/unpublished 포스트**(fixture의 모든 페이지가 live다), 포스트 0개인 인덱스.

### F05 블로그 태그 필터 (RoutablePage)
근거: `BlogIndexPage.tag_archive` (`@route ^tags/$`, `^tags/([\w-]+)/$`)
- [ ] `/blog/tags/<slug>/`는 해당 태그 포스트만 보여주고 "Viewing all blog posts by <tag>"를 표시한다. 없는 태그는 `/blog/`로 302 리다이렉트하고 INFO 메시지 `There are no blog posts tagged with "<slug>"`를 남긴다. `/blog/tags/`는 메시지 없이 302.
- **검증**: `/blog/tags/yeast/` → 200(실측). `/blog/tags/nope/` → 302, Location `/blog/`(실측 302). follow=True로 메시지가 나오는지 본다(`includes/messages.html`). `/blog/tags/` → 302(실측).
- ⚠ 주목: tag_archive는 `render(..., {'tag','posts'})`만 넘기고 `page`/`self`를 넘기지 않는다. 그래서 태그 뷰에서는 상단 태그 목록(`page.get_child_tags`), 헤더의 title/introduction, 메뉴 active 상태가 비어 있다. 태그 뷰의 posts는 정렬이 없다(`get_posts`에 order_by 없음). 태그 slug에 `[\w-]` 이외의 문자가 있으면 404가 난다.
- **데이터 커버리지**: 존재하지만 연결된 포스트가 없는 태그는 fixture에 없다(13개 모두 연결됐는지는 BlogPageTag 12건으로 확인했다. 12건 < 13개이므로 **최소 1개 태그는 고아**일 가능성이 있다 → 테스트에서 그 태그로 요청하면 200과 빈 목록이 나와야 한다). 부족함: 다른 BlogIndex 아래 포스트가 같은 태그를 쓰는 경우, 유니코드/대문자 slug, draft 포스트에 붙은 태그.

### F06 블로그 상세
근거: `BlogPage.authors`, `get_tags`, `templates/blog/blog_page.html`
- [ ] `/blog/<slug>/`에 히어로 이미지, introduction, 저자(아바타 `fill-50x50-c100`와 이름), date_published, body, 태그 버튼(`/blog/tags/<slug>`)이 나온다.
- **검증**: `/blog/wild-yeast/` → 200(실측). 저자 이름이 있고 `href="/blog/tags/` 링크가 2개인지 본다. Joy of Soda는 저자 2명, 태그 3개다.
- **데이터 커버리지**: 저자 이미지 없음(People 4명 모두 이미지 있음 → 부족), 태그 없음, 날짜 없음, image 없음. `has_unpublished_changes=True`인 페이지 62와 74가 있다 → 공개 화면에는 발행본만 나와야 한다(draft 내용이 노출되지 않는지 검증할 수 있는 유일한 기존 케이스다).

### F07 빵 인덱스 + 페이지네이션
근거: `breads/models.py: BreadsIndexPage.get_breads/paginate`(12개/페이지, `-first_published_at`), `templates/breads/breads_index_page.html`, `templates/includes/pagination.html`
- [ ] `/breads/`가 live BreadPage를 최신 발행 순으로 12개씩 보여준다. 항목마다 썸네일 `fill-180x180-c100`, Origin, Type이 나온다. `?page=abc`이면 1페이지, 범위를 넘는 page면 마지막 페이지를 보여준다.
- **검증**: `/breads/`, `?page=2`, `?page=abc` 모두 200(실측). 11개가 1페이지에 모두 나온다. 첫 항목은 Bolani(first_published 가장 늦음)이고 마지막은 Anadama다.
- ⚠ 주목: (1) 페이지네이션 표시 조건이 `breads.paginator.count > 1`(항목 수)이다. 그래서 1페이지뿐이어도 페이지네이션 UI가 나온다. (2) 링크 형식이 `?page={{ query_string|urlencode }}&page=N` → `?page=&page=N`이다. 동작은 하지만(QueryDict는 마지막 값을 쓴다) 비정상 URL이다.
- **데이터 커버리지**: fixture는 11개라서 **페이지 경계(12, 13, 24, 25개)를 검증할 수 없다**. 부족함: 13개 이상(2페이지), 정확히 12개, 0개, page=0/음수, origin/bread_type None, image None.

### F08 빵 상세
근거: `BreadPage`, `templates/breads/bread_page.html`
- [ ] `/breads/<slug>/`에 title, `width-500` 이미지, introduction, body, origin, bread_type, ingredients 목록이 나온다.
- **검증**: `/breads/anpan/` → 200(실측). "Japan", "Sweet bun"이 포함되는지 본다.
- **데이터 커버리지**: ⚠ fixture의 BreadPage 11개는 **모두 ingredients가 0개**다. 재료 목록이 렌더링되는 경로가 전혀 검증되지 않는다 → 팩토리에서 재료 2개를 연결한다. origin None, type None, image None도 없다. Country title에 개행이 있는 경우는 있다(pk 5 "India (Kerala)\nSri Lanka", 21, 15). BreadType에 쓰레기 값 "asdf"(pk 1)가 있지만 사용하는 빵은 없다.

### F09 로케이션 인덱스
근거: `locations/models.py: LocationsIndexPage.get_context`(title 순), `templates/locations/locations_index_page.html`
- [ ] `/locations/`가 live LocationPage를 title 알파벳 순으로 보여준다. 항목마다 이미지 `fill-660x270-c75`, 주소, `https://google.com/maps/?q=<lat_long>` 링크가 나온다.
- **검증**: 200(실측). 순서: Akranes, Hof, Höfn, Reykjavik, Selfoss, Vik. Höfn의 위치는 DB collation에 따라 달라질 수 있다 → 회귀 포인트.
- **데이터 커버리지**: 부족함: 로케이션 0개, image None. lat_long에 공백이 있는 경우(65, 67)는 있다.

### F10 로케이션 상세: 영업시간 · 현재 영업중 · 지도
근거: `LocationPage.operating_hours/is_open/get_context`, `OperatingHours.__str__`, `locations/choices.py`, `templates/locations/location_page.html`
- [ ] 요일별 영업시간을 나열한다. `closed=True`이면 "Closed"로 표시한다. `is_open`에 따라 영업중/종료 배지를 보여준다. context의 `lat`/`long`은 lat_long을 `,`로 나눈 값이다. Google Maps JS를 `GOOGLE_MAP_API_KEY`로 로드한다.
- **검증**: `/locations/reykjavik/` → 200(실측). `maps.googleapis.com/maps/api/js?key=AIzaSy…`가 있는지 본다. `is_open`은 `freezegun`(또는 `datetime` mock)으로 시각을 고정해 단위 테스트한다.
- ⚠ **주목 (버그)**: `is_open`은 `now.strftime('%a').upper()`로 요일 코드를 만든다. 결과는 `MON/TUE/WED/THU/FRI/SAT/SUN`이다. 그런데 DAY_CHOICES는 `TUES`, `THUR`라서 **화요일과 목요일에는 항상 '닫힘'**으로 나온다. 그 밖의 동작:
  - `closed` 플래그를 보지 않는다(시간 필드가 None이면 lte/gte가 매칭되지 않아 결과적으로 닫힘).
  - 자정을 넘는 영업(예: 22:00–02:00)은 항상 닫힘이다.
  - 같은 요일에 행이 2개면 `MultipleObjectsReturned` → **500**이 난다.
  - 시간대를 고려하지 않는다(naive `datetime.now()`, TIME_ZONE=UTC, USE_TZ=True).
  - 로케일 의존: `%a`는 비영어 로케일에서 깨진다.
  - `long`은 `split(",")[1]`이라 앞 공백이 남는다(" -21.95…"). JS 숫자 문맥이라 문제는 없다. 쉼표가 없는 lat_long은 validator가 막지만, 직접 저장하면 IndexError로 500이 난다.
  - `__str__`에 TIME_ZONE "UTC"가 붙어 `<time datetime="MON: 08:00 - 18:00 UTC">`처럼 비표준 datetime 속성이 된다.
- **데이터 커버리지**: 있음: 7요일 모두 있는 로케이션 6개, `closed=True`이고 시간이 None인 휴무일(67 TUES/SUN, 64 SAT/SUN, 66 FRI, 65/78/79 SUN), 이른 오픈(05:00), 늦은 종료(22:00). 부족함: **자정을 넘는 영업**, **영업시간 행이 0개인 로케이션**(일부 요일만 있는 경우 포함), **closed=True인데 시간 값도 있는 모순 데이터**, 같은 요일 중복 행, opening만 있고 closing이 None인 행, 경계 시각(정확히 opening/closing 시각 — lte/gte라 포함), 화·목 is_open 검증.

### F11 갤러리 페이지
근거: `GalleryPage`(collection FK, subpage_types=[]), `base/templatetags/gallery_tags.py`, `templates/tags/gallery.html`
- [ ] `/gallery/`에 지정 컬렉션(Bakeries, pk 2)의 이미지가 모두 렌더링된다(하위 컬렉션은 포함하지 않는다).
- **검증**: 200(실측). Bakeries 컬렉션 이미지 수와 `<img` 수가 같은지 본다(fixture 이미지 중 collection=2인 것, 약 11장).
- **데이터 커버리지**: 부족함: `collection=None`(`filter(collection=None)`이라 빈 갤러리), 빈 컬렉션(Other도 이미지가 있음 → 새로 만들어야 함), 하위 컬렉션에 이미지가 있는 경우, GalleryPage 아래 자식 페이지 생성 시도(admin에서 막혀야 함).

### F12 폼 페이지 (Contact Us) 제출
근거: `FormPage(AbstractEmailForm)`, `FormField`, `templates/base/form_page.html`, `form_page_landing.html`, `settings/dev.py EMAIL_BACKEND=console`
- [ ] GET `/contact-us/`에 5개 필드(Subject, Your Name, Your Email[기본값 you@example.com], Purpose 드롭다운[Comment/Question/Feedback], Body)가 필수 표시 `*`와 함께 나오고 CSRF 토큰이 있다. 유효한 POST를 보내면 FormSubmission이 저장되고, `to_address`로 이메일을 보내고, thank_you_text가 있는 landing 페이지가 나온다. 무효한 POST는 폼을 다시 그리고 에러를 보여준다.
- **검증**: (A) POST 유효 데이터 → 200, `"We've received your message"` 포함, `FormSubmission.objects.count()` +1, `len(mail.outbox)==1`, 제목 "Contact message from Wagtail Demo site". (A) Body를 빼고 POST → 200, 제출 수 변화 없음.
- ⚠ 주목: 템플릿은 **`form.subject.errors`만** 출력한다. 다른 필드 에러는 표시되지 않는다(필드 루프에 errors 출력이 없음). 템플릿의 `page.intro`는 모델에 없는 필드라 항상 빈 값이다.
- **데이터 커버리지**: 있음: 기존 제출 1건(admin 제출 목록 검증용). 부족함: 필수 필드 누락, 이메일 형식 오류, 드롭다운에 없는 값, `to_address` 빈 FormPage(메일 미발송), 다른 필드 타입(checkbox, number, date 등은 fixture에 없음).

### F13 메뉴 · 브레드크럼 · 푸터 스니펫
근거: `base/templatetags/navigation_tags.py`(get_site_root, top_menu, top_menu_children, breadcrumbs, get_footer_text), `templates/includes/header.html`, `tags/top_menu*.html`, `tags/breadcrumbs.html`, `includes/footer.html`
- [ ] 상단 메뉴: 사이트 루트의 live이면서 `show_in_menus`인 자식(Breads, Blog, Locations, Contact Us, Gallery, About)이 나오고, 현재 경로 접두사로 active 표시가 된다. 자식이 메뉴 대상이면 드롭다운이 생긴다. 브레드크럼은 depth>2에서만 표시된다. 푸터는 첫 번째 FooterText 본문이다.
- **검증**: 아무 페이지에서 6개 메뉴 링크를 확인한다. `/blog/wild-yeast/`에서 Blog 항목이 active이고 브레드크럼에 Home > Blog > …가 나온다. 푸터에 "Copyright <b>The Wagtail Bakery</b>, 2019"가 있다.
- **데이터 커버리지**: fixture의 depth 4 페이지는 모두 `show_in_menus=False`라서 **드롭다운 경로(has_menu_children=True)가 검증되지 않는다**. 부족함: 메뉴에 노출된 손자 페이지, FooterText 0개(빈 푸터), 2개(첫 번째만 사용), 메뉴에 노출된 draft 페이지(숨겨져야 함). `tags/sidebar_menu.html`과 `table_of_contents_menu.html`은 어디서도 include되지 않는 죽은 템플릿이다(sidebar는 존재하지 않는 `has_protocol_parent` 필터를 쓴다).

### F14 이미지 렌디션
근거: 각 템플릿의 `{% image %}` 필터(fill-1920x600, fill-850x450-c50, fill-180x180-c100, width-500, fill-50x50-c100 등), `People.thumb_image`
- [ ] 페이지를 렌더링하면 렌디션이 생성되고 `/media/images/…` URL이 응답한다. 원본 파일이 없어도 Wagtail은 페이지를 500으로 만들지 않는다(`thumb_image`는 bare except로 '' 반환).
- **검증**: 페이지 응답의 `<img src>`를 추출해 GET → 200 (DEBUG에서 static() 서빙). `Rendition.objects.count()`가 증가하는지 본다.
- **데이터 커버리지**: 원본 파일이 없는 Image 레코드, focal point가 있는 이미지(fixture 전부 None), 아주 작은 원본(업스케일 경계), 다양한 비율(Appam 1200x541 같은 가로형은 있음). → 팩토리와 임시 MEDIA_ROOT로 만든다.

### F15 검색
근거: `search/views.py`, `templates/search/search_results.html`, `includes/search_box.html`(base.html)
- [ ] `/search/?q=` → DB 백엔드에서 BlogPage, BreadPage, LocationPage의 live 결과만 합쳐 10개씩 페이지네이션하고, `Query.add_hit()`로 검색어 통계를 기록한다. q가 없으면 빈 결과다. 결과마다 타입 라벨(blog/location/bread)과 search_description을 보여준다. ES 백엔드면 `Page.objects.live().search`를 쓴다.
- **검증**: `?q=bread` → 200(실측), 결과 링크 여러 개. `?q=zzzz` → 200, "No results" 계열 문구. `/search/` → 200, 빈 폼. `?q=bread&page=99` → 마지막 페이지. 검색 후 `wagtailsearch.Query`의 해당 검색어 hits가 +1인지 본다.
- ⚠ 주목: (1) 템플릿에 **페이지네이션 UI가 없다**. 11번째 이후 결과는 UI로 닿을 수 없다. (2) StandardPage, HomePage, FormPage, GalleryPage는 DB 백엔드에서 검색 대상이 아니다(ES일 때만 포함) → 백엔드에 따라 동작이 다르다. (3) 결과 순서는 `id__in` 필터 결과라 관련도 순이 아니다. (4) 테스트 전에 `update_index`가 필요하다(fixture loaddata만으로는 인덱스가 비어 있을 수 있음).
- **데이터 커버리지**: 있음: 기존 Query 3건. 부족함: 결과 0건, 정확히 10건과 11건(페이지 경계), draft 페이지만 매칭되는 검색어(결과에 나오면 안 됨), 특수문자나 유니코드 검색어("Höfn"), 아주 긴 q.

### F16 sitemap.xml
근거: `urls.py path('sitemap.xml', sitemap)`, `django.contrib.sitemaps`
- [ ] live이고 공개된 페이지의 `<loc>`와 `<lastmod>`가 나온다.
- **검증**: 200(실측). `<loc>http://127.0.0.1:8000/</loc>`처럼 Site의 포트 8000이 들어간다. 페이지 30개(root 제외) 중 Site 루트 하위만 나온다. 응답이 느렸다(실측 시 첫 요청에서 수십 초) → 성능 회귀 기준점으로 기록해 둔다.
- **데이터 커버리지**: draft 페이지와 비공개(PageViewRestriction) 페이지가 없다 → 제외되는지 검증할 수 없다. 만들어야 한다.

### F17 404 / 500 / 디버그 라우트
근거: `templates/404.html`, `500.html`, `urls.py`(DEBUG일 때 `test404/`, `test500/`, favicon redirect, static/media 서빙, `__debug__/`)
- [ ] 없는 경로는 404이고 커스텀 템플릿("404 - Page not found")을 쓴다(DEBUG=False일 때). `/test404/`와 `/test500/`은 템플릿을 200으로 미리보기한다(DEBUG 전용). `/favicon.ico` → 302 `/static/img/bread-favicon.ico`.
- **검증**: `/nonexistent/` → 404(실측). `/test404/`, `/test500/` → 200(실측). `/favicon.ico` → 302(실측). `override_settings(DEBUG=False)`로 404 템플릿 문구를 확인한다. 이때 test 라우트는 URLconf 로딩 시점에 결정되므로 reload가 필요하다는 점에 주의한다.
- ⚠ 주목: `urls.py`가 `debug_toolbar`를 무조건 import하고 `__debug__/`를 등록한다 → production에서도 debug_toolbar 설치가 필수다.

### F18 문서 서빙
근거: `urls.py path('documents/', wagtaildocs_urls)`
- [ ] `/documents/<id>/<filename>` 다운로드가 동작한다.
- **데이터 커버리지**: fixture에 **Document가 0건**이다(`/api/v2/documents/` 빈 목록) → 팩토리로 하나 업로드해 검증한다.

### F19 다국어(i18n) 설정
근거: `settings/base.py`의 `WAGTAIL_I18N_ENABLED=True`, `LANGUAGES` en/de/ar, `wagtail.locales`, `wagtail.contrib.simple_translation`
- [ ] admin에 Locales 메뉴와 페이지 "Translate"(simple_translation) 액션이 있다. 공개 URL에 언어 접두사는 없다(`i18n_patterns` 미사용).
- **검증**: admin `/admin/locales/` → 200. 페이지 번역 생성 → 새 locale 트리에 복제되는지 본다.
- **데이터 커버리지**: fixture에는 기본 locale 하나만 있다. de/ar 번역 페이지가 없다. RTL(ar) 렌더링도 검증할 수 없다.

### F20 리다이렉트 · 검색 프로모션
근거: `wagtail.contrib.redirects`(middleware 포함), `wagtail.contrib.search_promotions`
- [ ] admin에서 만든 Redirect(예: `/old/` → `/about/`)가 301/302로 동작한다. 검색 프로모션은 admin에서 관리할 수 있지만 **검색 결과 템플릿에서 사용하지 않는다**.
- **데이터 커버리지**: fixture에 Redirect와 SearchPromotion이 0건이다 → 테스트에서 만든다.

---

## 2. Wagtail 관리자

### A01 로그인 / 권한
근거: `urls.py admin/`, fixture의 `auth.user`(admin, superuser), `auth.group` 2개(Editors/Moderators), `grouppagepermission` 6건
- [ ] `/admin/` 비로그인 → 302 로그인 페이지(실측 302). admin 로그인 후 대시보드 200.
- **검증**: `client.force_login(User.objects.get(username='admin'))` → `/admin/` 200. fixture의 비밀번호 해시 원문은 알 수 없다. 로컬 셋업에서 비밀번호를 재설정했다면 그 값을 쓴다(테스트에서는 force_login).
- **데이터 커버리지**: 부족함: Editors/Moderators 그룹에 속한 비슈퍼유저(fixture 그룹에 멤버 0명) → 권한 차등 테스트용 사용자를 팩토리로 만든다. 비활성 사용자도 필요하다.

### A02 페이지 편집 · 미리보기 · 발행 · 리비전
근거: 각 모델의 `content_panels`, `parent_page_types`/`subpage_types`, `BlogIndexPage.serve_preview`
- [ ] 각 페이지 타입의 편집 화면(`/admin/pages/<id>/edit/`)이 200이다. 필수 필드를 검증한다(LocationPage address/lat_long 정규식, BlogPage 저자 min_num=1, FormPage body 필수). 저장(draft) → 공개 화면은 그대로이고, 발행 → 공개 화면에 반영된다. 미리보기가 동작한다(BlogIndexPage는 serve_preview 오버라이드).
- **검증**: (A) `/admin/pages/<pk>/edit/` GET 200(타입 9종 각각). POST로 lat_long="abc" → 에러 "Lat Long must be a comma-separated…". 부모/자식 제약: `/admin/pages/add/breads/breadpage/61/`(블로그 인덱스 아래) → 403/거부. GalleryPage 아래 자식 추가 불가.
- ⚠ 주목: LocationPage의 `content_panels`에 slug와 promote 탭 기본 패널이 따로 있는지 확인한다(`Page.content_panels`를 쓰지 않고 title만 직접 선언함).
- **데이터 커버리지**: has_unpublished_changes가 있는 페이지 62와 74로 "draft 비교와 발행" 흐름을 검증할 수 있다. 예약 발행(go_live_at), 만료, 잠금, 워크플로 데이터는 없다.

### A03 스니펫 관리
근거: `@register_snippet`: People, FooterText, Country, BreadIngredient, BreadType
- [ ] `/admin/snippets/` 아래 5종 목록, 추가, 수정, 삭제가 동작한다. People 검색은 first_name/last_name 인덱스를 쓴다.
- **검증**: `/admin/snippets/base/people/` 200, `/admin/snippets/breads/country/` 200 등.
- **데이터 커버리지**: People 삭제 시 BlogPeopleRelationship이 CASCADE로 지워지는지, Country 삭제 시 BreadPage.origin이 SET_NULL로 바뀌는지 본다. fixture 관계로 검증할 수 있다.

### A04 ModelAdmin 메뉴
근거: `base/wagtail_hooks.py` — 그룹 "Bread Categories"(Ingredient/Type/Country, order 200), "Bakery Misc"(People[list_display+thumb_image, list_filter job_title], FooterText, order 300)
- [ ] admin 사이드 메뉴에 두 그룹이 보인다. `/admin/breads/breadingredient/` 등 목록과 검색이 동작한다. People 목록에 50x50 썸네일과 job_title 필터가 나온다.
- **검증**: `/admin/base/people/?job_title=Director` → Olivia Ava 1건. `/admin/breads/country/?q=India` → 2건(pk 5, 21).
- **데이터 커버리지**: 이미지가 없는 People(thumb_image='')가 없다 → 만든다.

### A05 폼 제출 조회 / CSV
근거: `wagtail.contrib.forms`
- [ ] `/admin/forms/`에 Contact Us가 나오고, 제출 목록에 fixture의 1건이 있으며 CSV export가 된다.
- **데이터 커버리지**: 제출 1건뿐이라 날짜 필터와 페이지네이션 경계를 검증할 수 없다 → 대량 생성 팩토리.

### A06 이미지 · 문서 · 컬렉션 관리
- [ ] `/admin/images/` 목록(37장), 컬렉션 필터(Root/Bakeries/Other/BreadPage Images), 업로드. `/admin/documents/`는 비어 있다.

### A07 Django admin
근거: `urls.py django-admin/`
- [ ] `/django-admin/` 비로그인 → 302(실측). 로그인 후 200.

---

## 3. API (Wagtail API v2)
근거: `bakerydemo/api.py`(pages, images, documents), `urls.py api/v2/`

### P01 pages 엔드포인트
- [ ] `/api/v2/pages/`는 live 페이지 목록을 반환한다(실측 `total_count: 30`). `?type=blog.BlogPage&fields=date_published` 필터와 필드 선택, `/api/v2/pages/<id>/` 상세, `?search=` 검색을 지원한다.
- **검증**: 200, JSON `meta.total_count==30`. `?type=breads.BreadPage` → 11. `?type=blog.BlogPage` → 6. `/api/v2/pages/62/` → `meta.type=="blog.BlogPage"`. `detail_url`의 호스트가 `127.0.0.1:8000`인지 본다.
- ⚠ 주목: 모델에 `api_fields`가 정의되지 않았다 → 커스텀 필드(introduction, body 등)는 API로 노출되지 않는다(`?fields=introduction` → 400).
- **데이터 커버리지**: draft와 비공개 페이지가 API에서 제외되는지 검증할 데이터가 없다.

### P02 images / documents 엔드포인트
- [ ] `/api/v2/images/` 200(37건), `/api/v2/documents/` 200(0건).

---

## 4. 관리 명령 · 설정 기반 동작

### C01 `load_initial_data`
근거: `base/management/commands/load_initial_data.py`
- [ ] 빈 DB에 migrate한 뒤 실행하면: fixtures/media를 default_storage로 복사하고, 기본 Site(localhost)와 "Welcome to your new Wagtail site!" 페이지를 삭제하고, loaddata와 update_index를 수행한 뒤 완료 메시지를 출력한다.
- **검증**: (A) `call_command('load_initial_data')` 후 `Page.objects.count()==31`, `Site.objects.get().hostname=='127.0.0.1'`, `BreadPage.objects.count()==11`. 미디어 파일이 `MEDIA_ROOT/original_images/`에 있는지 본다. 테스트에서는 `override_settings(MEDIA_ROOT=tmpdir)`를 쓴다.
- ⚠ 주목: 멱등이 아니다. 두 번 실행하면 `default_storage.save`가 같은 이름의 파일을 접미사를 붙여 중복 저장한다. loaddata는 pk가 같아 덮어쓴다.

### C02 설정 분기
근거: `settings/base.py`, `dev.py`, `production.py`
- [ ] dev: DEBUG=True, console email, ALLOWED_HOSTS `*`.
- [ ] production: `DJANGO_SECRET_KEY`가 없으면 임시 키와 경고. `DJANGO_SECURE_SSL_REDIRECT`. `DATABASE_URL`(dj-database-url). `CACHE_URL`. `ELASTICSEARCH_ENDPOINT`가 있으면 ES5 백엔드(+AWS 서명). `AWS_STORAGE_BUCKET_NAME`/`GS_BUCKET_NAME`이면 원격 스토리지.
- **검증**: 환경변수 조합별로 `importlib.reload(settings.production)`를 실행해 `WAGTAILSEARCH_BACKENDS['default']['BACKEND']`를 assert한다. 검색 뷰의 ES 분기(F15)를 mock으로 확인한다.
- ⚠ 주목: base.py에 `SECRET_KEY`와 `GOOGLE_MAP_API_KEY`가 하드코딩돼 있다.

---

## 5. 부족한 데이터셋 구축 명세

원칙: **기존 fixture는 수정하지 않는다**(회귀 기준). 경계 사례는 테스트 `setUpTestData`의 팩토리 함수로 만든다. 아래 표가 팩토리 명세다. 파일로 된 별도 fixture는 만들지 않았다. 페이지 트리 삽입은 `parent.add_child(instance=...)`와 리비전 API가 필요해 JSON fixture로 관리하기 어렵기 때문이다.

| ID | 만들 데이터 | 생성 방법 (setUp) | 쓰는 기능 |
|---|---|---|---|
| D1 | 태그 0개, `date_published=None`, image=None인 BlogPage | `blog_index.add_child(instance=BlogPage(title=..., slug='no-tag'))` + 저자 1명 | F04 F06 |
| D2 | draft BlogPage(live=False)에 태그 `drafttag` | `add_child` 후 `page.unpublish()` 또는 `live=False`로 생성, `save_revision()`만 | F04 F05 F15 F16 P01 |
| D3 | 발행 후 수정본이 draft인 페이지 | `p.title='DRAFT-ONLY'; p.save_revision()`(publish 안 함) | F06 A02 |
| D4 | 비공개 페이지 | `PageViewRestriction.objects.create(page=p, restriction_type='password', password='x')` | F16 P01 F15 |
| D5 | 빵 2개 추가(총 13개) / 1개 추가(총 12개) | `for i in range(n): breads_index.add_child(instance=BreadPage(title=f'Extra {i}'))` | F07 |
| D6 | BreadsIndexPage 자식 0개 | 새 BreadsIndexPage를 홈 아래에 생성 | F07 F01(빈 섹션) |
| D7 | ingredients 2개, origin/type None, image None인 BreadPage | `bp.ingredients.set([1,2]); bp.save_revision().publish()` | F08 |
| D8 | 자정 넘김 로케이션 | LocationPage + hours `FRI 22:00–02:00` | F10 |
| D9 | 영업시간 0행 로케이션 / 일부 요일만 있는 로케이션 | hours 없이 생성 / MON만 | F10 |
| D10 | 같은 요일 중복 행 | `MON 08–12`, `MON 13–18` | F10(500 재현) |
| D11 | closed=True + 시간 존재 / opening만 있음 | `closed=True, 09:00–18:00` / `closing=None` | F10 |
| D12 | is_open 시각 고정 | `freezegun.freeze_time('2026-12-08 10:00')`(화), `'2026-12-10 10:00'`(목), `'2026-12-07 10:00'`(월), 정확히 경계 08:00/18:00 | F10 |
| D13 | 갤러리 collection=None, 빈 컬렉션, 하위 컬렉션 이미지 | `Collection.get_first_root_node().add_child(name='Empty')` | F11 |
| D14 | FormPage `to_address=''` | 기존 69 복제 후 수정 | F12 |
| D15 | 폼 POST 페이로드 세트 | 유효 / Body 누락 / 이메일 `abc` / purpose `Other` | F12 |
| D16 | 메뉴 노출 손자 페이지 | `/about/team/` StandardPage, `show_in_menus=True` | F13 |
| D17 | FooterText 0개 / 2개 | `FooterText.objects.all().delete()` / 하나 더 생성 | F13 |
| D18 | 이미지 없는 People, 그룹 소속 편집자 | `People(..., image=None)`, `User` + `Group.objects.get(name='Editors')` | F06 A01 A04 |
| D19 | 원본 파일이 없는 Image | `Image.objects.create(file='original_images/missing.jpg', width=10, height=10)` | F14 |
| D20 | Document 1건 | `Document.objects.create(title='t', file=SimpleUploadedFile(...))` | F18 P02 |
| D21 | 검색 경계 | `q`가 정확히 10/11건 매칭되도록 고유 단어 'zebrabread'를 넣은 BreadPage 11개 + `update_index` | F15 |
| D22 | Redirect, SearchPromotion | `Redirect.objects.create(old_path='/old', redirect_page=about)` | F20 |
| D23 | HomePage 빈 필드 변형 | 홈 복사본 또는 직접 수정: cta_link None, promo 비움, featured None | F01 |
| D24 | 번역 페이지 | `Locale.objects.create(language_code='de')` + `page.copy_for_translation(locale)` | F19 |

공통 픽스처 로딩: `class Base(TestCase): fixtures=['bakerydemo.json']`, `setUpTestData`에서 `call_command('update_index')`. 미디어가 필요한 테스트는 `override_settings(MEDIA_ROOT=tmp)`를 걸고 `fixtures/media`를 복사한다. 시각 의존 테스트에는 `freezegun`이 추가로 필요하다(requirements에 없음).

---

## 6. 커버리지 매트릭스 (기능 × 데이터 케이스)

범례: **F** = fixture에 이미 있음, **D#** = §5 팩토리로 만들어야 함, `-` = 해당 없음

| 기능 \ 케이스 | 정상(기본) | 빈/0건 | 다수·경계 | 필드 누락(None) | draft/비공개 | 오류 입력 | 기타 |
|---|---|---|---|---|---|---|---|
| F01 홈 | F | D6 | F(섹션 slice) | D23 | - | - | - |
| F02 Standard | F | - | - | D23 유사 | D2 | - | - |
| F03 블록 | F(일부) | - | - | 팩토리 | - | - | embed mock |
| F04 블로그 인덱스 | F | D6 유사 | F(태그1~3, 저자1~2) | D1 | D2 | - | 날짜 NULL 정렬 D1 |
| F05 태그 필터 | F | 고아 태그(F 추정) | F | - | D2 | F(없는 slug 302) | - |
| F06 블로그 상세 | F | D1(태그0) | F | D1, D18 | F(62,74 draft 변경), D3 | - | - |
| F07 빵 인덱스 | F(11) | D6 | D5(12/13) | D7 | D2 유사 | F(page=abc/99) | count>1 버그 |
| F08 빵 상세 | F | ingr 0(F) | D7(ingr 2) | D7 | - | - | 개행 Country(F) |
| F09 로케이션 인덱스 | F | D6 유사 | - | 이미지 None 팩토리 | - | - | 유니코드 정렬(F) |
| F10 영업시간/is_open | F | D9 | D12(경계 시각) | D11 | - | D10(중복→500) | D8 자정, TUES/THUR 버그 D12 |
| F11 갤러리 | F | D13 | - | D13(None) | - | - | 하위 컬렉션 D13 |
| F12 폼 | F | - | - | D14 | - | D15 | 메일 outbox |
| F13 메뉴/푸터 | F | D17 | D17(2개) | - | D2 | - | 드롭다운 D16 |
| F14 렌디션 | F | - | - | D19 | - | D19 | focal point 팩토리 |
| F15 검색 | F | F(q 없음/무결과) | D21 | - | D2, D4 | F(page=99) | ES 분기 mock |
| F16 sitemap | F | - | - | - | D2, D4 | - | 포트 8000 |
| F17 404/500 | F | - | - | - | - | F | DEBUG=False |
| F18 문서 | - | F(0건) | - | - | - | - | D20 |
| F19 i18n | F(기본 locale) | - | - | - | - | - | D24 |
| F20 리다이렉트/프로모션 | - | F(0건) | - | - | - | - | D22 |
| A01 로그인/권한 | F(admin) | - | - | - | - | 비활성 사용자 | D18 그룹 사용자 |
| A02 편집/발행 | F | - | - | - | F(62,74), D3 | lat_long 오류 | 부모 제약 |
| A03 스니펫 | F | - | - | - | - | - | CASCADE/SET_NULL(F) |
| A04 ModelAdmin | F | - | F(필터/검색) | D18 | - | - | - |
| A05 폼 제출 조회 | F(1건) | - | 대량 팩토리 | - | - | - | CSV |
| A06 이미지/문서 관리 | F | F(문서 0) | - | - | - | - | - |
| A07 Django admin | F | - | - | - | - | - | - |
| P01 API pages | F(30) | - | - | - | D2, D4 | `?fields=introduction` 400 | - |
| P02 API images/docs | F | F(docs 0) | - | - | - | - | D20 |
| C01 load_initial_data | F | 빈 DB | 2회 실행 | - | - | - | MEDIA tmp |
| C02 설정 분기 | F(dev) | - | - | env 없음 | - | - | ES/S3 env |

**합계**: 공개 기능 20 + 관리자 7 + API 2 + 명령/설정 2 = **31개 기능 단위**.
