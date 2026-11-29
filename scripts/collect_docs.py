"""학부 홈페이지(computer.cnu.ac.kr) 공개 게시글을 가져와 Knowledge Bases용 문서로 저장한다.

- 출력: data/docs/{분야}/{글번호}.md  + 같은 이름의 .md.metadata.json (제목, 분야, 게시일, 원문 링크)
- 수집 대상은 아래 ARTICLES 목록에 적어 둔 글만 (학과 공개 게시판, robots.txt 허용 범위)
- 원문은 저작권이 학교에 있으므로 data/ 폴더는 GitHub에 올리지 않는다 (.gitignore)
"""
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = "https://computer.cnu.ac.kr"
UA = "Mozilla/5.0 (student course project; campus-chatbot)"
OUT = Path(__file__).resolve().parent.parent / "data" / "docs"

# (분야, 게시판 경로, 글번호)
ARTICLES = [
    # 졸업 요건·교육과정
    ("graduation", "/computer/edu/requirements.do", 576000),
    ("graduation", "/computer/edu/requirements.do", 576049),
    ("graduation", "/computer/edu/requirements.do", 586423),
    ("graduation", "/computer/edu/requirements.do", 528333),
    ("graduation", "/computer/notice/bachelor.do", 600975),
    ("graduation", "/computer/notice/bachelor.do", 603050),
    # 학사 (수강신청, 출석, 영어능력인정)
    ("haksa", "/computer/notice/bachelor.do", 602526),
    ("haksa", "/computer/notice/bachelor.do", 603494),
    ("haksa", "/computer/notice/bachelor.do", 603493),
    ("haksa", "/computer/notice/bachelor.do", 604419),
    ("haksa", "/computer/notice/bachelor.do", 599533),
    ("haksa", "/computer/notice/bachelor.do", 596994),
    # 장학
    ("scholarship", "/computer/notice/bachelor.do", 604172),
    ("scholarship", "/computer/notice/bachelor.do", 604171),
    ("scholarship", "/computer/notice/bachelor.do", 601185),
]
PAGES = [
    # (분야, 경로, 파일 이름, 제목) - 게시판이 아닌 일반 안내 페이지 (페이지 제목이 학부 이름뿐이라 직접 지정)
    ("scholarship", "/computer/intro/scholarship02.do", "scholarship-system", "컴퓨터인공지능학부 장학제도 안내"),
]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="replace")


def to_text(fragment):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", fragment)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr|h[1-6])>", "\n", s)
    s = re.sub(r"(?i)<(td|th)[^>]*>", " | ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in s.splitlines()]
    out, blank = [], False
    for l in lines:
        if not l:
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(l)
            blank = False
    return "\n".join(out).strip()


def parse_article(page):
    box = page[page.find("bn-view-common01"):]
    title = to_text(re.search(r'class="b-title[^"]*"[^>]*>(.*?)</', box, re.S).group(1)) if re.search(r'class="b-title', box) else ""
    if not title:
        title = to_text(re.search(r"<title>(.*?)</title>", page, re.S).group(1)).split("|")[0].strip()
    date = re.search(r"(20\d\d[.\-]\d\d[.\-]\d\d)", box)
    body = re.search(r'class="fr-view"[^>]*>(.*?)<div class="b-(file|btn|attach)', box, re.S) or \
           re.search(r'class="fr-view"[^>]*>(.*)', box, re.S)
    return title, (date.group(1).replace(".", "-") if date else ""), to_text(body.group(1)) if body else ""


def save(cat, name, title, date, url, body):
    d = OUT / cat
    d.mkdir(parents=True, exist_ok=True)
    md = f"# {title}\n\n- 분야: {cat}\n- 게시일: {date or '미상'}\n- 원문: {url}\n- 출처: 충남대학교 컴퓨터인공지능학부 홈페이지\n\n{body}\n"
    (d / f"{name}.md").write_text(md, encoding="utf-8")
    # Knowledge Bases는 빈 문자열 값을 거부하므로(동기화 실패) 값이 있는 항목만 넣는다
    attrs = {k: v for k, v in {"title": title, "category": cat, "date": date, "url": url}.items() if v}
    meta = {"metadataAttributes": attrs}
    (d / f"{name}.md.metadata.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return len(body)


def main():
    for cat, path, no in ARTICLES:
        url = f"{BASE}{path}?mode=view&articleNo={no}"
        title, date, body = parse_article(fetch(url))
        n = save(cat, str(no), title, date, url, body)
        print(f"[{cat}] {no} {date} {title[:40]} ({n}자)")
        time.sleep(1)
    for cat, path, name, title in PAGES:
        url = BASE + path
        page = fetch(url)
        m = re.search(r'class="content"[^>]*>(.*?)<footer', page, re.S)
        body = to_text(m.group(1)) if m else ""
        n = save(cat, name, title, "", url, body)
        print(f"[{cat}] {name} {title[:40]} ({n}자)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
