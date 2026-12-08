"""레거시 기준값을 notes/baseline/ 에 뜬다. DB에는 쓰지 않는다(조회만).

실행(저장소 루트, 개발 서버가 BASE에서 떠 있어야 API · sitemap을 뜬다):
    .venv\\Scripts\\python.exe manage.py shell -c "exec(open('notes/baseline/capture_baseline.py', encoding='utf-8').read())"

- 검색은 /search/ 뷰를 부르지 않는다(뷰가 Query hit를 DB에 쓴다). 뷰와 같은 쿼리를 직접 돌린다.
- HTML 페이지는 렌더링하지 않는다(이미지 렌디션이 새로 생길 수 있다).
- 업그레이드 뒤에도 같은 스크립트를 OUT만 바꿔 돌려 diff 한다.
"""
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

import django
import wagtail
from django.core import serializers
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator

try:
    from wagtail.models import Page, Site  # Wagtail >= 3
except ImportError:
    from wagtail.core.models import Page, Site
from wagtail.images.models import Image
from wagtail.documents.models import Document
from taggit.models import Tag

from bakerydemo.base.models import FooterText
from bakerydemo.blog.models import BlogIndexPage, BlogPage
from bakerydemo.breads.models import BreadPage, BreadsIndexPage
from bakerydemo.locations.models import LocationPage

OUT = os.environ.get("BASELINE_OUT", os.path.join("notes", "baseline"))
BASE = os.environ.get("BASELINE_BASE_URL", "http://127.0.0.1:8040")
SEARCH_TERMS = ["bread", "london", "sourdough", "baguette", "tea", "zzzz-no-hit", ""]

os.makedirs(os.path.join(OUT, "api"), exist_ok=True)


def dump(name, data):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True, default=str)
    print("wrote", path)


def sha256(fieldfile):
    try:
        with fieldfile.open("rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception as e:  # 파일이 없으면 그 사실을 기준값으로 남긴다
        return "MISSING: %s" % e


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return None, str(e)


# 1. 메타
try:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
except Exception:
    commit = "unknown"
dump("meta.json", {
    "captured_at": datetime.now(timezone.utc).isoformat(),
    "git_commit": commit,
    "python": sys.version.split()[0],
    "django": django.__version__,
    "wagtail": wagtail.__version__,
    "counts": {
        "pages": Page.objects.count(),
        "pages_live": Page.objects.live().count(),
        "images": Image.objects.count(),
        "documents": Document.objects.count(),
        "tags": Tag.objects.count(),
        "sites": Site.objects.count(),
    },
    "pages_by_type": {
        ct: Page.objects.filter(content_type__model=ct.split(".")[1],
                                content_type__app_label=ct.split(".")[0]).count()
        for ct in sorted({"%s.%s" % (p.content_type.app_label, p.content_type.model)
                          for p in Page.objects.select_related("content_type")})
    },
    "sites": [{"hostname": s.hostname, "port": s.port, "root_page_id": s.root_page_id,
               "is_default": s.is_default_site} for s in Site.objects.all()],
})

# 2. 페이지 트리 (B1 · 데이터 그대로)
dump("pages.json", [{
    "id": p.id, "type": "%s.%s" % (p.content_type.app_label, p.content_type.model),
    "title": p.title, "slug": p.slug, "url_path": p.url_path, "path": p.path,
    "depth": p.depth, "live": p.live, "show_in_menus": p.show_in_menus,
    "first_published_at": p.first_published_at, "last_published_at": p.last_published_at,
    "locale": getattr(p, "locale_id", None),
} for p in Page.objects.select_related("content_type").order_by("path")])

# 3. 페이지 전체 필드 + StreamField 본문 (B1)
specific = [p.specific for p in Page.objects.order_by("path") if p.depth > 1]
dump("pages_fields.json", json.loads(serializers.serialize("json", specific)))
bodies = {}
for p in specific:
    body = getattr(p, "body", None)
    if body is not None and hasattr(body, "raw_data"):
        bodies[str(p.id)] = list(body.raw_data)
dump("bodies.json", bodies)

# 4. 이미지 · 문서 (B9 · B11)
dump("images.json", [{
    "id": i.id, "title": i.title, "file": i.file.name, "width": i.width, "height": i.height,
    "collection": i.collection.name, "focal_point": [i.focal_point_x, i.focal_point_y,
                                                     i.focal_point_width, i.focal_point_height],
    "sha256": sha256(i.file),
} for i in Image.objects.select_related("collection").order_by("id")])
dump("documents.json", [{
    "id": d.id, "title": d.title, "file": d.file.name, "sha256": sha256(d.file),
} for d in Document.objects.order_by("id")])

# 5. 블로그 순서 · 태그 (B2 · B3) — BlogIndexPage.get_context / tag_archive 와 같은 쿼리
blog = {}
for idx in BlogIndexPage.objects.all():
    posts = BlogPage.objects.descendant_of(idx).live().order_by("-date_published")
    tags = {}
    for t in idx.get_child_tags():
        tags[t.slug] = [p.title for p in idx.get_posts(tag=t)]
    blog[idx.url_path] = {
        "order": [{"id": p.id, "title": p.title, "date_published": p.date_published} for p in posts],
        "child_tags": [t.slug for t in idx.get_child_tags()],
        "posts_by_tag": tags,
    }
dump("blog.json", blog)

# 6. 검색 (B4) — search/views.py 와 같은 쿼리, Query.add_hit 는 부르지 않는다
search = {}
for q in SEARCH_TERMS:
    if q:
        ids = ([p.page_ptr.id for p in BlogPage.objects.live().search(q)]
               + [p.page_ptr.id for p in BreadPage.objects.live().search(q)]
               + [p.page_ptr.id for p in LocationPage.objects.live().search(q)])
        results = Page.objects.live().filter(id__in=ids)
    else:
        results = Page.objects.none()
    search[q or "<empty>"] = {
        "count": results.count(),
        "results_in_view_order": [{"id": p.id, "title": p.title} for p in results],
    }
dump("search.json", search)

# 7. 빵 목록 페이지 나누기 (B12) — BreadsIndexPage.paginate 와 같은 규칙
breads = {}
for idx in BreadsIndexPage.objects.all():
    items = list(idx.get_breads())
    pager = Paginator(items, 12)
    cases = {}
    for raw in ["1", "2", "abc", "0", "999"]:
        try:
            pg = pager.page(raw)
        except PageNotAnInteger:
            pg = pager.page(1)
        except EmptyPage:
            pg = pager.page(pager.num_pages)
        cases[raw] = {"number": pg.number, "titles": [b.title for b in pg.object_list]}
    breads[idx.url_path] = {
        "count": pager.count, "num_pages": pager.num_pages, "page_param": cases,
        "breads": [{"title": b.title, "origin": getattr(b.origin, "title", None),
                    "bread_type": getattr(b.bread_type, "title", None),
                    "ingredients": [i.name for i in b.ingredients.all()]} for b in items],
    }
dump("breads.json", breads)

# 8. 매장 (B6) — 영업 상태는 시각에 따라 달라서 입력값(영업시간)만 뜬다
dump("locations.json", [{
    "id": l.id, "title": l.title, "address": l.address, "lat_long": l.lat_long,
    "hours": [{"day": h.day, "opening_time": h.opening_time, "closing_time": h.closing_time,
               "closed": h.closed} for h in l.hours_of_operation.all()],
} for l in LocationPage.objects.order_by("path")])

# 9. 메뉴 · 푸터 (B7)
menus = {}
for site in Site.objects.all():
    root = site.root_page
    menus[str(site)] = [{
        "title": m.title, "url_path": m.url_path,
        "children": [c.title for c in m.get_children().live().in_menu()],
    } for m in root.get_children().live().in_menu()]
dump("menus.json", {"top_menu": menus,
                    "footer": [str(f.body) for f in FooterText.objects.all()]})

# 10. 외부 연동 API · sitemap (B8 · B10) — 개발 서버에서 HTTP로 뜬다
api = {}
# 기본 WAGTAILAPI_LIMIT_MAX 는 20 이라 20개씩 offset 으로 나눠 받는다.
for name, path in [
    ("pages_list", "/api/v2/pages/?"),
    ("pages_blog_all_fields", "/api/v2/pages/?type=blog.BlogPage&fields=*&"),
    ("pages_search_bread", "/api/v2/pages/?search=bread&"),
    ("images_list", "/api/v2/images/?"),
    ("documents_list", "/api/v2/documents/?"),
]:
    offset, chunks, statuses = 0, [], []
    while True:
        url = "%s%slimit=20&offset=%d" % (BASE, path, offset)
        status, body = get(url)
        statuses.append(status)
        try:
            data = json.loads(body)
        except Exception:
            api[name] = {"path": path, "status": statuses, "error": body[:500]}
            break
        chunks.append(data)
        offset += 20
        if offset >= data.get("meta", {}).get("total_count", 0):
            api[name] = {"path": path, "status": statuses}
            dump(os.path.join("api", name + ".json"), {
                "meta": chunks[0].get("meta"),
                "items": [i for c in chunks for i in c.get("items", [])],
            })
            break
# 한도를 넘는 요청의 응답(400)도 그대로 지켜야 할 동작이라 기준값으로 남긴다.
status, body = get(BASE + "/api/v2/pages/?limit=100")
api["pages_limit_over_max"] = {"status": status, "body": body[:500]}
for p in Page.objects.live().filter(depth__gt=1).order_by("id"):
    status, body = get("%s/api/v2/pages/%d/" % (BASE, p.id))
    key = "page_%d" % p.id
    api[key] = {"status": status}
    try:
        dump(os.path.join("api", key + ".json"), json.loads(body))
    except Exception:
        api[key]["error"] = body[:500]
dump("api_status.json", api)

status, body = get(BASE + "/sitemap.xml")
with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as f:
    f.write(body if status == 200 else "ERROR %s: %s" % (status, body))
print("wrote sitemap.xml", status)
print("done")
