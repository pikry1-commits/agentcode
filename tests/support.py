"""기능 중심 테스트 본체 — keep.md 한 줄이 테스트 하나(k01~k38).

- 지키는 것은 「옳은 동작」이 아니라 원본(legacy-start)의 「지금 동작」이다. ⚠ 줄은 원본 버그를 그대로 지킨다(이름 끝 `_bug`).
- 기대값은 tests/expected/*.json 에만 있다. 원본에서 tests/capture_expected.py 로 한 번만 떴다. 손으로 고치지 않는다.
- 확인은 유저가 보는 글 · 순서 · 링크(tests/visible.py)와 API JSON으로만 한다. HTML 태그 · class 는 보지 않는다.
- 예제 데이터는 원본 서버와 같게 넣는다(load_initial_data 와 같은 fixture · media 복사 · update_index).
  실제 DB(bakerydemodb)와 media/ 는 건드리지 않는다(테스트 DB와 임시 media 폴더).
- 시각에 따라 바뀌는 값(매장 영업 상태)은 시각을 고정한다. 새로 만든 페이지의 발행 시각도 고정한다.
"""
import atexit
import hashlib
import json
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import Client, override_settings

try:  # Wagtail >= 3
    from wagtail.models import Page, PageViewRestriction, Site
except ImportError:  # Wagtail 2.x (원본)
    from wagtail.core.models import Page, PageViewRestriction, Site
from wagtail.documents import get_document_model
from wagtail.embeds.finders.base import EmbedFinder
from wagtail.images import get_image_model
from taggit.models import Tag

from bakerydemo.base.models import FormPage, GalleryPage, HomePage, StandardPage
from bakerydemo.blog.models import BlogIndexPage, BlogPage
from bakerydemo.breads.models import (BreadIngredient, BreadPage, BreadsIndexPage,
                                      BreadType, Country)
from bakerydemo.locations.models import (LocationOperatingHours, LocationPage,
                                         LocationsIndexPage)

from . import visible as V

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECTED_DIR = os.path.join(HERE, "expected")
FIXTURES_DIR = os.path.join(settings.PROJECT_DIR, "base", "fixtures")
FIXTURE = os.path.join(FIXTURES_DIR, "bakerydemo.json")
FIXED = datetime(2022, 4, 1, 12, 0, tzinfo=dt_timezone.utc)

# 원본 서버와 같은 media(예제 이미지)를 임시 폴더에 복사해 쓴다. 실제 media/ 는 건드리지 않는다.
MEDIA_TMP = tempfile.mkdtemp(prefix="bakerydemo-test-media-")
shutil.copytree(os.path.join(FIXTURES_DIR, "media"), MEDIA_TMP, dirs_exist_ok=True)
atexit.register(shutil.rmtree, MEDIA_TMP, ignore_errors=True)


class FakeEmbedFinder(EmbedFinder):
    """임베드 블록이 네트워크로 나가지 않게 하는 가짜 oEmbed."""

    def __init__(self, **options):
        pass

    def accept(self, url):
        return True

    def find_embed(self, url, max_width=None, max_height=None, **kwargs):
        return {
            "title": "Fake bakery video", "author_name": "Tester",
            "provider_name": "FakeTube", "type": "video", "thumbnail_url": "",
            "width": 640, "height": 360,
            "html": '<iframe title="Fake bakery video" '
                    'src="https://video.example.com/embed/bread"></iframe>',
        }


OVERRIDES = dict(
    MEDIA_ROOT=MEDIA_TMP,
    WAGTAILEMBEDS_FINDERS=[{"class": "tests.support.FakeEmbedFinder"}],
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
keep_settings = override_settings(**OVERRIDES)

# keep.md 의 줄 — 기대값 파일에 함께 남겨, 실패 메시지가 기능 이름으로 읽히게 한다.
FEATURES = {
    "k01": "★ 메뉴: 홈과 위 메뉴로 모든 화면에 간다. 좁은 화면에서는 ☰ 단추로 메뉴가 열린다.",
    "k02": "상단 메뉴에 show_in_menus 페이지가 1단과 하위 드롭다운으로 나온다.",
    "k03": "빵부스러기 경로가 홈부터 현재 페이지까지 나오고, 링크가 열린다.",
    "k04": "푸터 문구 스니펫이 모든 페이지에 나온다.",
    "k05": "헤더 검색창이 /search/?q= 로 보낸다.",
    "k06": "CSS · JS · favicon이 로드되고, 이미지 렌디션 URL이 열린다.",
    "k07": "없는 URL은 사이트 디자인의 404 페이지로 응답한다.",
    "k08": "초안 · 비공개 페이지는 공개 사이트와 메뉴에 보이지 않는다. (원본: 비밀번호 페이지는 메뉴에 보인다 — 지금 동작을 지킨다)",
    "k09": "홈: 히어로(이미지 · 문구 · 버튼), 본문, 추천 섹션 1~3이 나온다.",
    "k10": "일반 페이지: StreamField 블록(제목 · 문단 · 이미지 · 인용 · 임베드)이 모두 렌더링된다.",
    "k11": "갤러리: 선택한 컬렉션의 이미지가 그리드로 나온다.",
    "k12": "★ 글 목록의 순서가 그대로다(날짜 내림차순, 초안 제외).",
    "k13": "★ 태그를 누르면 그 태그의 글만 남는다(/blog/tags/<slug>/).",
    "k14": "없는 태그로 들어오면 블로그 목록으로 302 이동하고 안내 메시지가 뜬다.",
    "k15": "글 상세에 제목 · 작성자 · 날짜 · 대표 이미지 · 본문 · 태그 링크가 나온다.",
    "k16": "⚠ 태그 목록 화면은 헤더 제목 · 소개가 비어 나오고 정렬이 없다(현재 동작).",
    "k17": "★ 빵마다 원산지와 종류가 보인다.",
    "k18": "빵 상세에 재료 목록 · 이미지 · 본문이 나온다.",
    "k19": "빵 목록은 한 쪽에 12개다. 잘못된 page 값(문자, 0, 범위 밖)에도 500 오류 없이 첫 쪽이나 마지막 쪽을 보여 준다.",
    "k20": "⚠ 한 쪽뿐이어도 쪽 링크가 나오고, 링크가 ?page=&page=N 형태다(현재 동작).",
    "k21": "★ 영업시간과 영업 상태 문구가 보인다.",
    "k22": "매장 목록에 매장들이 나열되고, 상세에 주소와 지도 좌표가 나온다.",
    "k23": "⚠ 영업 상태 판정의 현재 결함: 화 · 목요일은 늘 닫힘, 휴무 설정 무시, 자정을 넘는 영업은 늘 닫힘, 같은 요일 행이 둘이면 500, 시간대를 보지 않음.",
    "k24": "★ 검색하면 맞는 글 · 빵 · 매장이 나온다.",
    "k25": "결과 없음 · 빈 검색어에 각각 안내가 나온다.",
    "k26": "검색어가 검색 통계(Query hit)로 기록된다.",
    "k27": "⚠ 결과는 10개씩 나뉘지만 쪽 이동 링크가 없다. 기본 DB 백엔드에서는 블로그 · 빵 · 매장 페이지만 검색된다(현재 동작).",
    "k28": "★ 문의를 보내면 감사 화면이 뜬다.",
    "k29": "제출 내용이 폼 제출 기록으로 저장된다.",
    "k30": "필수 항목을 비우고 내면 같은 화면으로 돌아온다.",
    "k31": "⚠ 오류 문구는 subject 필드만 표시되고, page.intro 는 늘 비어 있다(현재 동작).",
    "k32": "★ /api/v2/pages/ 응답의 항목 이름과 값이 그대로다.",
    "k33": "/api/v2/pages/<id>/ 상세와 ?type= · ?fields= · ?search= · ?child_of= 필터가 같게 동작한다.",
    "k34": "/api/v2/images/, /api/v2/documents/ 목록 · 상세가 같은 형태로 나온다.",
    "k35": "⚠ 모델에 api_fields 가 없어서 커스텀 필드는 노출되지 않는다. 절대 URL에는 Site 설정의 127.0.0.1:8000 이 들어간다(현재 동작).",
    "k36": "/sitemap.xml 이 공개 페이지만 담은 유효한 XML로 나온다.",
    "k37": "/documents/<id>/<파일명> 다운로드가 된다.",
    "k38": "★ DB의 페이지와 이미지가 그대로다(페이지 수 · 트리 · slug · URL, 이미지 수 · 파일, StreamField 본문).",
}
BUGS = {"k16", "k20", "k23", "k27", "k31", "k35"}


# ---------------------------------------------------------------- 데이터

def _stamp(*pages):
    """새로 만든 페이지의 발행 시각을 고정한다(사이트맵 · API 값이 실행마다 같게)."""
    fields = {f: FIXED for f in ("first_published_at", "last_published_at",
                                 "latest_revision_created_at")
              if any(x.name == f for x in Page._meta.get_fields())}
    for i, p in enumerate(pages):
        Page.objects.filter(pk=p.pk).update(
            **{k: v - timedelta(minutes=i) for k, v in fields.items()})


def _body(*blocks):
    return json.dumps([{"type": t, "value": v} for t, v in blocks])


def build_data():
    """원본 서버와 같은 예제 데이터 + keep.md 줄 끝 값을 담는 데이터."""
    # load_initial_data 와 같은 순서: 기본 Site · 환영 페이지를 지우고 fixture 를 넣고 색인한다.
    Site.objects.filter(hostname="localhost").delete()
    Page.objects.filter(title="Welcome to your new Wagtail site!").delete()
    call_command("loaddata", FIXTURE, verbosity=0)

    img = get_image_model().objects.order_by("pk").first()
    home = HomePage.objects.get()
    about = Page.objects.filter(depth=3, title="About").first().specific
    made = []

    # k08 초안 · 비공개
    draft = StandardPage(title="Secret Draft", slug="secret-draft", introduction="Draft page.",
                         show_in_menus=True, live=False)
    home.add_child(instance=draft)
    private = StandardPage(title="Members Only", slug="members-only",
                           introduction="Private page.", show_in_menus=True)
    home.add_child(instance=private)
    PageViewRestriction.objects.create(page=private, restriction_type="password",
                                       password="letmein")
    # k02 하위 드롭다운
    team = StandardPage(title="Our Team", slug="our-team", introduction="The people who bake.",
                        show_in_menus=True)
    about.add_child(instance=team)
    # k10 블록 5종(임베드는 가짜 finder)
    blocks = StandardPage(
        title="All Blocks", slug="all-blocks", introduction="Every block type.", image=img,
        body=_body(
            ("heading_block", {"heading_text": "Block heading", "size": "h2"}),
            ("paragraph_block", "<p>Block paragraph with <b>bold</b> text.</p>"),
            ("image_block", {"image": img.pk, "caption": "Block caption",
                             "attribution": "Block attribution"}),
            ("block_quote", {"text": "Block quote text", "attribute_name": "Quote Author"}),
            ("embed_block", "https://video.example.com/watch?v=bread"),
        ))
    home.add_child(instance=blocks)
    made += [draft, private, team, blocks]

    # k12 · k13 초안 블로그 글(날짜가 가장 늦고, 기존 태그도 붙인다)
    blog_index = BlogIndexPage.objects.get()
    post = BlogPage(title="Draft Post", slug="draft-post", introduction="Not yet published.",
                    date_published=date(2030, 1, 1), live=False)
    blog_index.add_child(instance=post)
    post.tags.add("fermentation")
    post.save()
    made.append(post)

    # k18 재료가 있는 빵 · k19 k20 빵 13개 추가(합 24, 2쪽) · k24 k27 검색 결과 19개
    breads = BreadsIndexPage.objects.get()
    country = Country.objects.order_by("pk").first()
    btype = BreadType.objects.order_by("pk").first()
    for i in range(1, 14):
        b = BreadPage(title="Test Bread %02d" % i, slug="test-bread-%02d" % i,
                      introduction="Test bread number %d." % i, origin=country,
                      bread_type=btype, image=img,
                      body=_body(("paragraph_block", "<p>Body of test bread %d.</p>" % i)))
        breads.add_child(instance=b)
        made.append(b)
    first = BreadPage.objects.get(slug="test-bread-01")
    first.ingredients.set([BreadIngredient.objects.create(name="Test Flour"),
                           BreadIngredient.objects.create(name="Test Salt")])
    first.save()

    # k23 영업 판정 경계 · 결함
    locs = LocationsIndexPage.objects.get()
    edge = LocationPage(title="Test Hours Bakery", slug="test-hours-bakery",
                        introduction="Opening hour edge cases.",
                        address="1 Test Street\nTestville", lat_long="10.5, -20.25")
    locs.add_child(instance=edge)
    for n, (day, o, c, closed) in enumerate([
            ("MON", time(8), time(18), False), ("TUES", time(8), time(18), False),
            ("WED", time(8), time(18), True), ("THUR", time(8), time(18), False),
            ("SAT", time(22), time(2), False)]):
        LocationOperatingHours.objects.create(location=edge, day=day, opening_time=o,
                                              closing_time=c, closed=closed, sort_order=n)
    dup = LocationPage(title="Duplicate Hours Bakery", slug="duplicate-hours-bakery",
                       address="2 Test Street", lat_long="11.0, -21.0")
    locs.add_child(instance=dup)
    for n in range(2):
        LocationOperatingHours.objects.create(location=dup, day="MON", opening_time=time(8),
                                              closing_time=time(18), closed=False, sort_order=n)
    made += [edge, dup]

    # k34 · k37 문서
    doc = get_document_model()(title="Price List")
    doc.file.save("price-list.txt", ContentFile(b"Bread 3.00\nCake 5.00\n"), save=True)

    # k29 관리자 화면에서 제출 기록을 보는 계정
    get_user_model().objects.create_superuser("keeper", "keeper@example.com", "keeper-pw")

    _stamp(*made)
    call_command("update_index", verbosity=0)


@contextmanager
def frozen(naive_now):
    """매장 영업 판정(locations.models 의 datetime.now)을 고정한다."""
    import datetime as _dt

    class FrozenDateTime(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return naive_now if tz is None else naive_now.replace(tzinfo=tz)

    with mock.patch("bakerydemo.locations.models.datetime", FrozenDateTime):
        yield


def normalize(obj):
    return json.loads(json.dumps(obj, ensure_ascii=False, default=str))


# ---------------------------------------------------------------- 테스트

MON = datetime(2026, 12, 7)  # 월요일


class KeepCases:
    """기대값 비교(test_keep.py)와 기대값 뜨기(capture_expected.py)가 함께 쓰는 관찰 코드."""

    maxDiff = None

    @classmethod
    def setUpTestData(cls):
        build_data()

    def setUp(self):
        # 매장 화면을 지나가는 모든 테스트가 실제 시계에 기대지 않게, 기본 시각을 일요일 10:00 으로 고정한다.
        # (영업 상태를 보는 테스트는 그 안에서 시각을 다시 고정한다.)
        freeze = frozen(datetime(2026, 12, 13, 10, 0))
        freeze.__enter__()
        self.addCleanup(freeze.__exit__, None, None, None)

    def expect(self, key, observed):  # pragma: no cover - 하위 클래스가 정한다
        raise NotImplementedError

    # -------- 도우미
    def view(self, path, **kw):
        r = self.client.get(path, **kw)
        out = {"status": r.status_code}
        if r.status_code == 200 and "html" in r.get("Content-Type", ""):
            out.update(V.page_view(r.content))
        return out

    def body_text(self, content):
        root = V.parse(content)
        return V.chunks(root.find("body") or root)

    def url(self, slug):
        return Page.objects.get(slug=slug).url

    def api(self, path):
        r = self.client.get(path)
        try:
            return {"status": r.status_code, "json": json.loads(r.content)}
        except ValueError:
            return {"status": r.status_code, "text": r.content.decode("utf-8", "replace")[:300]}

    def api_all(self, path):
        sep = "&" if "?" in path else "?"
        items, offset, meta = [], 0, None
        while True:
            r = self.api("%s%slimit=20&offset=%d" % (path, sep, offset))
            if r["status"] != 200:
                return r
            meta = meta or r["json"]["meta"]
            items += r["json"]["items"]
            offset += 20
            if offset >= meta["total_count"]:
                return {"status": 200, "meta": meta, "items": items}

    @staticmethod
    def nested_links(node, depth=0):
        out = []
        for c in node.children:
            if isinstance(c, V.Node):
                if c.tag == "a" and "href" in c.attrs:
                    out.append([depth, V.text(c) or c.attrs.get("aria-label", ""), c.attrs["href"]])
                out += KeepCases.nested_links(c, depth + (1 if c.tag in ("ul", "ol") else 0))
        return out

    def post_links(self, view, prefix):
        seen, out = set(), []
        for label, href in view.get("links", []):
            if href.startswith(prefix) and href.rstrip("/") != prefix.rstrip("/") \
                    and "/tags/" not in href and href not in seen:
                seen.add(href)
                out.append([label, href])
        return out

    def search_results(self, q, page=None):
        params = {"q": q}
        if page:
            params["page"] = page
        v = self.view("/search/", data=params)
        hrefs = {p.url for p in Page.objects.live()}
        return {"status": v["status"],
                "results": [l for l in v.get("links", []) if l[1] in hrefs],
                "page_links": [l for l in v.get("links", []) if "page=" in l[1]]}

    # -------- 1. 공통 · 메뉴
    def test_k01_menu_reaches_every_page(self):
        seen, queue, reached = set(), ["/"], []
        skip = ("/admin", "/django-admin", "/documents", "/media", "/static", "/api")
        while queue:
            path = queue.pop(0)
            if path in seen:
                continue
            seen.add(path)
            r = self.client.get(path)
            reached.append([path, r.status_code])
            if r.status_code == 200 and "html" in r.get("Content-Type", ""):
                for _, href in V.links(V.parse(r.content)):
                    h = href.split("#")[0]
                    if h.startswith("/") and not h.startswith(skip) and "?" not in h:
                        queue.append(h)
        home = V.parse(self.client.get("/").content)
        toggles = []
        for b in home.find_all("button"):
            target = (b.attrs.get("data-target") or b.attrs.get("data-bs-target")
                      or b.attrs.get("aria-controls") or "").lstrip("#")
            if not target:
                continue
            menu = home.find(id=target)
            toggles.append({"label": V.text(b), "aria_label": b.attrs.get("aria-label", ""),
                            "opens": V.links(menu) if menu else None})
        self.expect("k01", {"reached": sorted(reached), "toggle": toggles})

    def test_k02_top_menu_and_dropdown(self):
        out = {}
        for path in ["/", self.url("about"), self.url("our-team")]:
            root = V.parse(self.client.get(path).content)
            nav = root.find("nav", id="main-navigation") or root.find("nav", role="navigation")
            out[path] = self.nested_links(nav) if nav else None
        self.expect("k02", out)

    def test_k03_breadcrumbs(self):
        out = {}
        for slug in ["our-team", "wild-yeast", "test-bread-01", "test-hours-bakery"]:
            path = Page.objects.filter(slug=slug).first().url
            root = V.parse(self.client.get(path).content)
            nav = root.find("nav", aria_label="breadcrumb")
            links = V.links(nav) if nav else []
            out[path] = {"text": V.chunks(nav) if nav else None, "links": links,
                         "link_status": [self.client.get(h).status_code for _, h in links]}
        self.expect("k03", out)

    def test_k04_footer_text(self):
        out = {}
        for path in ["/", self.url("blog"), self.url("test-bread-01"), "/search/?q=bread",
                     "/no-such-page/"]:
            root = V.parse(self.client.get(path).content)
            foot = root.find("footer")
            out[path] = V.chunks(foot) if foot else None
        self.expect("k04", out)

    def test_k05_header_search_form(self):
        root = V.parse(self.client.get("/").content)
        form = root.find("form", role="search")
        action = form.attrs.get("action")
        inputs = [i.attrs.get("name") for i in form.find_all("input") if i.attrs.get("name")]
        r = self.client.get(action, {inputs[0]: "bread"}, follow=True)
        hrefs = {p.url for p in Page.objects.live()}
        self.expect("k05", {
            "action": action, "method": form.attrs.get("method"), "inputs": inputs,
            "redirects": [[u, s] for u, s in r.redirect_chain], "final_status": r.status_code,
            "results": [l for l in V.links(V.main(r.content)) if l[1] in hrefs]})

    def test_k06_static_and_renditions(self):
        root = V.parse(self.client.get("/").content)
        refs = [n.attrs["href"] for n in root.find_all("link") if "href" in n.attrs] + \
               [n.attrs["src"] for n in root.find_all("script") if "src" in n.attrs]
        static = [r[len(settings.STATIC_URL):] for r in refs if r.startswith(settings.STATIC_URL)]
        own = sorted(p for p in static if p.startswith(("css/", "js/", "img/")))
        renditions = {}
        for path in ["/", self.url("blog"), self.url("breads"), self.url("all-blocks")]:
            html = self.client.get(path).content.decode("utf-8")
            files = sorted(set(re.findall(r"%s([^'\"\)\s]+)" % re.escape(settings.MEDIA_URL), html)))
            renditions[path] = {"count": len(files), "all_exist": all(
                os.path.exists(os.path.join(MEDIA_TMP, f)) for f in files)}
        self.expect("k06", {
            "own_static": [[p, finders.find(p) is not None] for p in own],
            "all_static_found": all(finders.find(p) is not None for p in static),
            "favicon_status": self.client.get("/favicon.ico").status_code,
            "renditions": renditions})

    def test_k07_not_found_page(self):
        r = self.client.get("/no-such-page/")
        self.expect("k07", {"status": r.status_code, "text": self.body_text(r.content)})

    def test_k08_draft_and_private_hidden(self):
        home = V.parse(self.client.get("/").content)
        nav = home.find("nav", id="main-navigation")
        menu_titles = [l[0] for l in V.links(nav)]
        sitemap = self.client.get("/sitemap.xml").content.decode("utf-8")
        out = {}
        for slug in ["secret-draft", "members-only"]:
            path = "/%s/" % slug
            title = Page.objects.get(slug=slug).title
            out[slug] = {"view": self.view(path), "in_menu": title in menu_titles,
                         "in_sitemap": path in sitemap,
                         "in_search": [l[0] for l in self.search_results(title)["results"]]}
        self.expect("k08", out)

    # -------- 2. 홈 · 일반 · 갤러리
    def test_k09_home(self):
        self.expect("k09", self.view("/"))

    def test_k10_stream_blocks(self):
        r = self.client.get(self.url("all-blocks"))
        main = V.main(r.content)
        out = {"status": r.status_code}
        out.update(V.page_view(r.content))
        out["embeds"] = [[f.attrs.get("title"), f.attrs.get("src")] for f in main.find_all("iframe")]
        self.expect("k10", out)

    def test_k11_gallery(self):
        self.expect("k11", self.view(GalleryPage.objects.get().url))

    # -------- 3. 블로그
    def test_k12_blog_order(self):
        blog = self.url("blog")
        v = self.view(blog)
        self.expect("k12", {"status": v["status"], "posts": self.post_links(v, blog)})

    def test_k13_tag_filter(self):
        blog = self.url("blog")
        out = {}
        for tag in Tag.objects.order_by("slug"):
            v = self.view("%stags/%s/" % (blog, tag.slug))
            out[tag.slug] = {"status": v["status"], "posts": self.post_links(v, blog)}
        self.expect("k13", out)

    def test_k14_unknown_tag_redirect(self):
        blog = self.url("blog")
        r = self.client.get("%stags/no-such-tag/" % blog)
        plain = self.body_text(self.client.get(blog).content)
        r2 = self.client.get("%stags/no-such-tag/" % blog, follow=True)
        self.expect("k14", {
            "status": r.status_code, "location": r.get("Location"),
            "redirects": [[u, s] for u, s in r2.redirect_chain], "final_status": r2.status_code,
            "message": [c for c in self.body_text(r2.content) if c not in plain]})

    def test_k15_blog_detail(self):
        self.expect("k15", self.view(self.url("wild-yeast")))

    def test_k16_tag_page_header_bug(self):
        """⚠ 원본 버그를 지킨다: 태그 화면의 헤더 제목 · 소개가 비고 정렬이 없다."""
        self.expect("k16", self.view("%stags/fermentation/" % self.url("blog")))

    # -------- 4. 빵
    def test_k17_bread_origin_type(self):
        breads = self.url("breads")
        out = {}
        for page in ["1", "2"]:
            v = self.view(breads, data={"page": page})
            out[page] = self.post_links(v, breads)
        self.expect("k17", out)

    def test_k18_bread_detail(self):
        self.expect("k18", self.view(self.url("test-bread-01")))

    def test_k19_bread_pages(self):
        breads = self.url("breads")
        out = {}
        for page in [None, "1", "2", "abc", "0", "999", ""]:
            v = self.view(breads, data={} if page is None else {"page": page})
            items = self.post_links(v, breads)
            out["<none>" if page is None else page] = {
                "status": v["status"], "count": len(items), "titles": [l[0] for l in items]}
        self.expect("k19", out)

    def test_k20_bread_page_links_bug(self):
        """⚠ 원본 버그를 지킨다: 한 쪽뿐이어도 쪽 링크가 나오고 ?page=&page=N 형태다."""
        breads = self.url("breads")

        def pager(params):
            main = V.main(self.client.get(breads, data=params).content)
            nav = main.find("nav", aria_label="Pagination")
            return {"text": V.chunks(nav), "links": V.links(nav)} if nav else None

        out = {"two_pages": {"1": pager({"page": "1"}), "2": pager({"page": "2"})}}
        Page.objects.filter(slug__startswith="test-bread-").update(live=False)
        out["one_page"] = pager({})
        self.expect("k20", out)

    # -------- 5. 매장
    def _location_pages(self):
        return LocationPage.objects.live().exclude(slug="duplicate-hours-bakery").order_by("path")

    def test_k21_location_hours_status(self):
        out = {}
        with frozen(MON.replace(hour=10)):
            for loc in self._location_pages():
                out[loc.slug] = self.view(loc.url)["text"]
        self.expect("k21", {"frozen_at": "2026-12-07 (Mon) 10:00", "pages": out})

    def test_k22_locations(self):
        index = self.url("locations")
        out = {"index": self.post_links(self.view(index), index), "detail": {}}
        with frozen(datetime(2026, 12, 13, 10, 0)):  # 일요일: 판정 결과와 무관하게 화면을 본다
            for loc in self._location_pages():
                r = self.client.get(loc.url)
                root = V.parse(r.content)
                addr = root.find("address")
                m = re.search(r"lat:\s*([^,\s]+),\s*lng:\s*([^\s}]+)", r.content.decode("utf-8"))
                out["detail"][loc.slug] = {"status": r.status_code,
                                           "address": V.chunks(addr) if addr else None,
                                           "map": list(m.groups()) if m else None}
        self.expect("k22", out)

    def test_k23_open_status_bugs(self):
        """⚠ 원본 버그를 지킨다: 화·목 닫힘, 휴무 무시, 자정 넘김 닫힘, 같은 요일 두 행 500, 시간대 무시."""
        client = Client(raise_request_exception=False)
        edge, dup = self.url("test-hours-bakery"), self.url("duplicate-hours-bakery")
        cases = [
            ("mon 07:59 (opens 08:00)", edge, datetime(2026, 12, 7, 7, 59), None),
            ("mon 08:00 opening exactly", edge, datetime(2026, 12, 7, 8, 0), None),
            ("mon 10:00", edge, datetime(2026, 12, 7, 10, 0), None),
            ("mon 18:00 closing exactly", edge, datetime(2026, 12, 7, 18, 0), None),
            ("mon 18:01 (closes 18:00)", edge, datetime(2026, 12, 7, 18, 1), None),
            ("tue 10:00 (TUES row)", edge, datetime(2026, 12, 8, 10, 0), None),
            ("wed 10:00 (closed flag)", edge, datetime(2026, 12, 9, 10, 0), None),
            ("thu 10:00 (THUR row)", edge, datetime(2026, 12, 10, 10, 0), None),
            ("sat 23:00 (22:00-02:00)", edge, datetime(2026, 12, 12, 23, 0), None),
            ("sun 01:00 (after midnight)", edge, datetime(2026, 12, 13, 1, 0), None),
            ("sun 10:00 (no row)", edge, datetime(2026, 12, 13, 10, 0), None),
            ("mon 10:00 TIME_ZONE=Asia/Seoul", edge, datetime(2026, 12, 7, 10, 0), "Asia/Seoul"),
            ("mon 10:00 two MON rows", dup, datetime(2026, 12, 7, 10, 0), None),
        ]
        out = []
        for label, path, now, tz in cases:
            with frozen(now), override_settings(**({"TIME_ZONE": tz} if tz else {})):
                r = client.get(path)
            status = [c for c in self.body_text(r.content) if "currently" in c] \
                if r.status_code == 200 else None
            out.append([label, r.status_code, status])
        self.expect("k23", out)

    # -------- 6. 검색
    def test_k24_search_results(self):
        self.expect("k24", {q: self.search_results(q)["results"] for q in
                            ["bread", "baguette", "sourdough", "yeast", "hof", "test hours",
                             "london", "tea"]})

    def test_k25_search_empty(self):
        self.expect("k25", {"no_hit": self.view("/search/", data={"q": "zzzznohit"}),
                            "empty_q": self.view("/search/", data={"q": ""}),
                            "no_q": self.view("/search/")})

    def test_k26_search_hits_recorded(self):
        try:
            from wagtail.contrib.search_promotions.models import Query
        except ImportError:  # Wagtail < 5 (원본)
            from wagtail.search.models import Query
        before = Query.get("croissant").hits
        self.client.get("/search/", {"q": "croissant"})
        self.client.get("/search/", {"q": "croissant"})
        self.expect("k26", {"hits_before": before, "hits_after_two_searches": Query.get("croissant").hits})

    def test_k27_search_paging_bug(self):
        """⚠ 원본 버그를 지킨다: 10개씩 나누지만 쪽 이동 링크가 없다. 블로그 · 빵 · 매장만 검색된다."""
        out = {}
        for page in [None, "2", "999", "abc"]:
            r = self.search_results("bread", page)
            out["bread page=%s" % page] = {"status": r["status"], "count": len(r["results"]),
                                           "page_links": r["page_links"]}
        for q in ["about", "all blocks", "gallery", "contact"]:
            out[q] = [l[0] for l in self.search_results(q)["results"]]
        self.expect("k27", out)

    # -------- 7. 문의
    def _form_data(self, form_page):
        data = {}
        for f in form_page.get_form_fields():
            name = getattr(f, "clean_name", None)
            choices = [c.strip() for c in re.split(r"[\n,]", f.choices or "") if c.strip()]
            t = f.field_type
            if t == "email":
                v = "tester@example.com"
            elif t == "number":
                v = "3"
            elif t == "url":
                v = "https://example.com/"
            elif t == "date":
                v = "2022-04-01"
            elif t == "datetime":
                v = "2022-04-01 12:00"
            elif t == "checkbox":
                v = "on"
            elif t in ("dropdown", "radio", "checkboxes", "multiselect"):
                v = choices[0] if choices else ""
            else:
                v = "Test %s" % name
            data[name] = v
        return data

    def test_k28_contact_thank_you(self):
        fp = FormPage.objects.get()
        r = self.client.post(fp.url, self._form_data(fp))
        out = {"status": r.status_code}
        out.update(V.page_view(r.content))
        self.expect("k28", out)

    def test_k29_contact_submission_saved(self):
        fp = FormPage.objects.get()
        data = self._form_data(fp)
        self.client.post(fp.url, data)
        self.client.force_login(get_user_model().objects.get(username="keeper"))
        r = self.client.get("/admin/forms/submissions/%d/" % fp.pk)
        shown = " ".join(self.body_text(r.content))
        self.expect("k29", {"status": r.status_code,
                            "fields": sorted(data),
                            "values_shown": {k: (v in shown) for k, v in sorted(data.items())
                                             if v and v != "on"}})

    def test_k30_contact_required(self):
        fp = FormPage.objects.get()
        r = self.client.post(fp.url, {})
        out = {"status": r.status_code}
        out.update(V.page_view(r.content))
        self.expect("k30", out)

    def test_k31_contact_errors_bug(self):
        """⚠ 원본 버그를 지킨다: 오류 문구는 subject 필드만, page.intro 는 늘 비어 있다."""
        fp = FormPage.objects.get()
        required = [f.label for f in fp.get_form_fields() if f.required]
        text = V.chunks(V.main(self.client.post(fp.url, {}).content))
        self.expect("k31", {"required_fields": required,
                            "error_texts": [c for c in text if "required" in c.lower()]})

    # -------- 8. 외부 연동 API · 기타
    def test_k32_api_pages(self):
        self.expect("k32", self.api_all("/api/v2/pages/"))

    def test_k33_api_detail_filters(self):
        ids = {s: Page.objects.get(slug=s).pk for s in
               ["home", "wild-yeast", "test-bread-01", "test-hours-bakery"]}
        blog = Page.objects.get(slug="blog").pk
        out = {"detail:%s" % s: self.api("/api/v2/pages/%d/" % i) for s, i in ids.items()}
        out.update({
            "type=blog.BlogPage&fields=*": self.api_all("/api/v2/pages/?type=blog.BlogPage&fields=*"),
            "fields=title,slug": self.api_all("/api/v2/pages/?fields=title,slug"),
            "search=bread": self.api_all("/api/v2/pages/?search=bread"),
            "child_of=blog": self.api_all("/api/v2/pages/?child_of=%d" % blog),
            "limit=21": self.api("/api/v2/pages/?limit=21"),
            "missing id": self.api("/api/v2/pages/999999/"),
        })
        self.expect("k33", out)

    def test_k34_api_images_documents(self):
        img = get_image_model().objects.order_by("pk").first().pk
        doc = get_document_model().objects.order_by("pk").first().pk
        self.expect("k34", {
            "images": self.api_all("/api/v2/images/"),
            "image detail": self.api("/api/v2/images/%d/" % img),
            "documents": self.api_all("/api/v2/documents/"),
            "document detail": self.api("/api/v2/documents/%d/" % doc)})

    def test_k35_api_fields_bug(self):
        """⚠ 원본 버그를 지킨다: 커스텀 필드가 API에 없고, html_url 은 Site 설정(127.0.0.1:8000)을 쓴다."""
        out = {}
        for slug in ["wild-yeast", "test-bread-01", "test-hours-bakery", "home"]:
            j = self.api("/api/v2/pages/%d/?fields=*" % Page.objects.get(slug=slug).pk)
            body = j.get("json", {})
            out[slug] = {"status": j["status"], "keys": sorted(body),
                         "html_url": body.get("meta", {}).get("html_url")}
        self.expect("k35", out)

    def test_k36_sitemap(self):
        r = self.client.get("/sitemap.xml")
        body = b"".join(r.streaming_content) if r.streaming else r.content
        root = ET.fromstring(body)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [[u.findtext("s:loc", namespaces=ns), u.findtext("s:lastmod", namespaces=ns)]
                for u in root.findall("s:url", ns)]
        self.expect("k36", {"status": r.status_code, "urls": urls})

    def test_k37_document_download(self):
        doc = get_document_model().objects.get(title="Price List")
        r = self.client.get(doc.url)
        body = b"".join(r.streaming_content) if getattr(r, "streaming", False) else r.content
        self.expect("k37", {"url": doc.url, "status": r.status_code,
                            "content": body.decode("utf-8", "replace")})

    # -------- 9. 데이터
    def test_k38_data_unchanged(self):
        pages = [[p.url_path, p.title, p.slug, "%s.%s" % (p.content_type.app_label,
                                                          p.content_type.model), p.live]
                 for p in Page.objects.select_related("content_type").order_by("path")]
        images = []
        for i in get_image_model().objects.order_by("pk"):
            with i.file.open("rb") as fh:
                images.append([i.title, i.file.name, i.width, i.height,
                               hashlib.sha256(fh.read()).hexdigest()])
        screens = {}
        with frozen(MON.replace(hour=10)):
            for p in Page.objects.live().filter(depth__gt=1).exclude(
                    slug="duplicate-hours-bakery").order_by("path"):
                screens[p.url_path] = self.view(p.url).get("text")
        self.expect("k38", {"page_count": len(pages), "pages": pages,
                            "image_count": len(images), "images": images,
                            "screens": screens})
