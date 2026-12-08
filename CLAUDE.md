# bakerydemo 업그레이드 — 작업 규칙

목표: Wagtail 2.16 · Django 4.0 · Python 3.10 → Wagtail 8.1 · Django 6 · Python 3.12.
기준 문서: notes/keep.md(지킬 기능) · notes/problems.md(풀 문제와 확인법) · notes/gap.md(근거).

## 범위
- 이번 작업은 "버전 올리기"다. 기능 추가, 리팩터링, 디자인 변경은 하지 않는다.
- keep.md의 ⚠ 항목(화·목 영업 판정, 검색 쪽 이동 없음, 태그 화면 헤더 비어 있음 등)은
  사람이 정하기 전까지 현재 동작 그대로 둔다. 고치고 싶으면 먼저 묻는다.
- 비밀값 하드코딩(SECRET_KEY, Google Maps 키)처럼 업그레이드와 무관한 문제는
  발견하면 보고만 하고 고치지 않는다.

## 순서
- 한 번에 8.1로 가지 않는다. Wagtail LTS를 하나씩 거친다:
  2.16 → 4.1 → 5.2 → 6.x → (7.x) → 8.1. Django · Python은 각 단계의 지원 범위에 맞춘다.
- 단계마다: 의존성 변경 → 코드 수정 → migrate → 검사 통과 → 커밋. 다음 단계로 넘어가기 전에 멈추고 보고한다.
- 올리기 전에 레거시 기준값(본문 덤프, /api/v2/pages/ 응답, 블로그 순서, 검색 결과, 이미지 목록)을
  notes/baseline/ 에 떠 둔다. 이 파일은 이후 수정하지 않는다.

## 테스트
- keep.md의 ★ 기능 테스트가 통과하는 동안에만 다음 단계로 간다.
- 테스트가 실패하면 테스트를 고쳐서 통과시키지 않는다. 기대값이 틀렸다고 판단되면 멈추고 사람에게 묻는다.
- 시각에 의존하는 테스트(is_open)는 시각을 고정한다. 실제 서버 시계에 기대지 않는다.

## 데이터
- 개발 DB(bakerydemodb)와 media/는 직접 지우거나 덮어쓰지 않는다. 마이그레이션 실험은 복사본에서 한다.
- StreamField JSON 전환 마이그레이션 뒤에는 반드시 baseline 본문 덤프와 diff를 떠서 0건을 확인한다.
- 기존 마이그레이션 파일은 import 경로 수정(wagtail.core → wagtail.*) 외에는 손대지 않는다.

## 검사 명령 (저장소 루트, .venv\Scripts\python.exe)
- python manage.py check
- python manage.py makemigrations --check --dry-run
- python manage.py migrate
- python manage.py test bakerydemo -v 2
- rg "wagtail\.core|edit_handlers|StreamFieldPanel|ImageChooserPanel|SnippetChooserPanel|modeladmin" bakerydemo → 마지막 단계에서 0건

## 보고
- 단계마다: 바꾼 버전, 고친 problems.md 번호, 실행한 검사와 결과(실패면 출력 그대로), 남은 문제.
- 직접 돌려 확인한 것과 추측(릴리스 노트로 확인하지 않은 버전 변경 등)을 구분해 쓴다.
- 커밋은 단계 단위로 하고, push · PR은 요청받았을 때만 한다.
