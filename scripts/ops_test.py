"""4주차 운영 테스트: 실제 API에 요청을 보내고 결과를 JSON으로 저장한다.

python scripts/ops_test.py quality out.json   # 대표 질문 20개 (답변 품질 검토용)
python scripts/ops_test.py errors  out.json   # 잘못된 요청 (4xx 확인용)
python scripts/ops_test.py load    out.json   # 동시 요청 (응답 지연, 호출 제한 확인용)
"""
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://xhi2frncaj.execute-api.ap-northeast-2.amazonaws.com"
QUESTIONS = [  # (질문, 분야)
    ("국가장학금 1차 신청 기간이 언제야?", "scholarship"),
    ("국가근로장학금 서류 제출은 언제까지야?", "scholarship"),
    ("인송문화재단 장학금은 얼마 줘?", "scholarship"),
    ("성적우수 장학금 받으려면 평점이 얼마나 돼야 해?", "scholarship"),
    ("동기 계절학기 수강신청은 언제 해?", "haksa"),
    ("계절학기는 몇 학점까지 들을 수 있어?", "haksa"),
    ("계절학기 수강료 카드로 낼 수 있어?", "haksa"),
    ("계절학기 수강료 납부 기간 놓쳤는데 추가 납부 있어?", "haksa"),
    ("예비군 때문에 결석하면 출석인정에 뭐 내야 해?", "haksa"),
    ("출석을 얼마나 해야 F를 안 받아?", "haksa"),
    ("영어능력인정 신청은 언제까지야?", "haksa"),
    ("2026학번인데 토익 몇 점이면 대학영어 면제돼?", ""),
    ("졸업논문은 언제까지 내야 해?", "graduation"),
    ("졸업논문 낼 때 제출해야 하는 서류가 뭐야?", "graduation"),
    ("2026학번은 전공기초를 몇 학점 들어야 해?", "graduation"),
    ("2026학번 졸업하려면 총 몇 학점이야?", "graduation"),
    ("컴퓨터융합학부 내규에서 전공은 몇 학점 이상 들어야 해?", "graduation"),
    ("기숙사 신청은 언제 해?", ""),
    ("학생식당 오늘 메뉴 알려줘", ""),
    ("휴학 신청은 어떻게 해?", ""),
]


def call(path="/chat", body=None, raw=None, method="POST"):
    data = raw if raw is not None else (json.dumps(body, ensure_ascii=False).encode() if body is not None else None)
    req = urllib.request.Request(API + path, data=data, method=method, headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            code, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        code, text = e.code, e.read().decode("utf-8", "replace")
    try:
        text = json.loads(text)
    except ValueError:
        pass
    return {"code": code, "ms": int((time.time() - t) * 1000), "body": text}


def quality():
    out = []
    for q, c in QUESTIONS:
        out.append({"question": q, "category": c, **call(body={"question": q, "category": c, "sessionId": "week4-quality"})})
        time.sleep(1)
    return out


def errors():
    cases = [("빈 질문", dict(body={"question": ""})), ("500자 넘는 질문", dict(body={"question": "가" * 501})),
             ("JSON 형식 오류", dict(raw=b"{question")), ("없는 주소 호출", dict(path="/chats", body={"question": "테스트"}))]
    return [{"case": n, **call(**kw)} for n, kw in cases for _ in range(2)]


def load():
    """답변 가능한 질문을 동시 1 → 3 → 5명으로 보내고, 마지막에 연결 확인 주소(/hello)로 호출 제한을 확인한다."""
    out = []
    qs = [q for q in QUESTIONS[:17]]
    for workers, n in ((1, 10), (3, 15), (5, 25)):
        with ThreadPoolExecutor(workers) as ex:
            rs = list(ex.map(lambda i: call(body={"question": qs[i % len(qs)][0], "category": qs[i % len(qs)][1],
                                                  "sessionId": "week4-load"}), range(n)))
        out += [{"group": f"동시 {workers}명", "code": r["code"], "ms": r["ms"],
                 "status": r["body"].get("status") if isinstance(r["body"], dict) else None} for r in rs]
        time.sleep(5)
    with ThreadPoolExecutor(40) as ex:
        rs = list(ex.map(lambda i: call("/hello", method="GET"), range(120)))
    return out + [{"group": "순간 요청(/hello)", "code": r["code"], "ms": r["ms"]} for r in rs]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    rows = {"quality": quality, "errors": errors, "load": load}[sys.argv[1]]()
    json.dump({"started": started, "ended": time.strftime("%Y-%m-%d %H:%M:%S"), "rows": rows},
              open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(started, len(rows), "건 저장")
