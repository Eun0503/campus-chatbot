"""질문 처리 Lambda (학사 길잡이 3주차 MVP)

POST /chat  {"question": "...", "category": "haksa|scholarship|graduation" (선택), "sessionId": "..." (선택)}
흐름: ② 질문 확인 → ③ 관련 문서 검색(Knowledge Bases) → ④ 근거 확인(점수 기준)
      → ⑤ Claude 답변 생성 → ⑥ 답변 + 출처 반환, DynamoDB에 기록
GET /hello 는 2주차 연결 확인용으로 남겨 둔다.
"""
import json
import os
import re
import time
import uuid
from datetime import datetime, timedelta, timezone

import boto3

KST = timezone(timedelta(hours=9))
KB_ID = os.environ.get("KB_ID", "")
MODEL_ID = os.environ.get("MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0")
TABLE = os.environ.get("TABLE", "campus-chatbot-chat-history")
MIN_SCORE = float(os.environ.get("MIN_SCORE", "0.62"))
TOP_K = int(os.environ.get("TOP_K", "8"))
CATEGORIES = {"haksa": "학사", "scholarship": "장학", "graduation": "졸업"}
NO_ANSWER = ("등록된 학사 문서에서 이 질문의 근거를 찾지 못했습니다. "
             "정확한 내용은 학과 사무실이나 학부 홈페이지 학사공지(https://computer.cnu.ac.kr/computer/notice/bachelor.do)를 확인해 주세요.")

kb = boto3.client("bedrock-agent-runtime")
llm = boto3.client("bedrock-runtime")
table = boto3.resource("dynamodb").Table(TABLE)

SYSTEM_PROMPT = """너는 충남대학교 컴퓨터인공지능학부 학생을 돕는 '학사 길잡이' 챗봇이다.
규칙:
1. 아래 [문서]에 있는 내용만 사용해서 한국어로 답한다. 문서에 없는 내용은 추측하지 않는다.
2. 답의 근거가 된 문장 끝에 [1], [2]처럼 문서 번호를 붙인다.
3. 문서에서 답을 찾을 수 없으면 정확히 "문서에서 확인되지 않습니다."라고만 답한다.
4. 날짜, 학점, 기간 같은 숫자는 문서에 적힌 그대로 쓴다. 숫자를 서로 더하거나 빼서 새 숫자(예: 교양+전공 총학점)를 만들지 않는다.
   총 졸업학점처럼 문서에 합계가 직접 적혀 있지 않으면 "총 학점은 문서에서 확인되지 않습니다"라고 말하고, 문서에 있는 항목별 기준만 그대로 나열한다.
5. 입학 연도, 학과(전공), 학기에 따라 기준이 다른 문서가 섞여 있으면 어느 기준인지 구분해서 말한다.
   질문에 입학 연도나 학과가 나오면 그 연도·학과 문서를 기준으로 답하고, 다른 연도·학과 문서 내용은 "참고로 OO 내규에는"처럼 출처를 밝혀 구분한다.
   특정 과목, 학년, 대상에게만 해당하는 날짜나 조건은 그 대상을 함께 밝히고, 전체에 해당하는 것처럼 일반화하지 않는다.
6. 마크다운 기호(**, #, - 목록)를 쓰지 말고 평범한 문장으로 3~6문장 이내로 답한다.
7. 기간의 마지막 날을 [오늘 날짜]와 비교한다. 마지막 날이 오늘보다 앞일 때만 이미 끝난 기간이라고 알린다.
   마지막 날이 오늘이거나 오늘보다 뒤면 아직 끝나지 않은 기간이므로 끝났다고 말하지 않는다. 1차, 2차처럼 기간이 여러 개면 각각 따로 비교한다."""


def resp(status, body):
    return {"statusCode": status,
            "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps(body, ensure_ascii=False)}


def mask(text):
    """질문에 들어간 학번(9~10자리 숫자), 휴대폰 번호를 가린다."""
    text = re.sub(r"01[016789][-\s]?\d{3,4}[-\s]?\d{4}", "[전화번호]", text)
    return re.sub(r"\b\d{9,10}\b", "[학번]", text)


def search(question, category):
    cfg = {"numberOfResults": TOP_K}
    if category in CATEGORIES:
        cfg["filter"] = {"equals": {"key": "category", "value": category}}
    res = kb.retrieve(knowledgeBaseId=KB_ID, retrievalQuery={"text": question},
                      retrievalConfiguration={"vectorSearchConfiguration": cfg})
    chunks = []
    for r in res.get("retrievalResults", []):
        m = r.get("metadata", {})
        chunks.append({"score": round(r.get("score", 0.0), 3), "text": r["content"]["text"],
                       "title": m.get("title", "제목 없음"), "category": m.get("category", ""),
                       "date": m.get("date", ""), "url": m.get("url", "")})
    return chunks


def generate(question, docs):
    ctx = "\n\n".join(f"[{i}] 제목: {d['title']} (게시일: {d['date'] or '미상'})\n{d['text']}"
                      for i, d in enumerate(docs, 1))
    out = llm.converse(
        modelId=MODEL_ID,
        system=[{"text": SYSTEM_PROMPT}],
        messages=[{"role": "user", "content": [{"text": f"[오늘 날짜]\n{datetime.now(KST):%Y-%m-%d}\n\n[문서]\n{ctx}\n\n[질문]\n{question}"}]}],
        inferenceConfig={"maxTokens": 600, "temperature": 0},
    )
    return out["output"]["message"]["content"][0]["text"].strip(), out.get("usage", {})


def log(item):
    try:
        table.put_item(Item=item)
    except Exception as e:  # 기록 실패가 답변을 막지 않게 한다
        print("log failed:", e)


def chat(event):
    started = time.time()
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return resp(400, {"error": "요청 형식이 올바르지 않습니다."})
    question = (body.get("question") or "").strip()
    category = body.get("category") or ""
    session_id = body.get("sessionId") or str(uuid.uuid4())

    # ② 질문 확인
    if not question:
        return resp(400, {"error": "질문을 입력해 주세요."})
    if len(question) > 500:
        return resp(400, {"error": "질문은 500자 이내로 입력해 주세요."})
    question = mask(question)

    # ③ 관련 문서 검색
    t = time.time()
    chunks = search(question, category)
    search_ms, llm_ms, usage = int((time.time() - t) * 1000), 0, {}  # 4주차: 단계별 시간 기록
    top = chunks[0]["score"] if chunks else 0.0
    # ④ 근거 확인: 가장 높은 점수가 기준보다 낮으면 생성하지 않는다
    #   (4주차: 조각마다 기준을 적용하면 정답이 있는 조각이 0.606점으로 빠지는 경우가 있어 최고 점수로만 판단)
    docs = chunks if top >= MIN_SCORE else []
    if not docs:
        answer, sources, status = NO_ANSWER, [], "no_evidence"
    else:
        # 같은 내용이면 최근 공지를 먼저 보도록 게시일 순으로 정렬
        docs.sort(key=lambda d: d["date"] or "", reverse=True)
        t = time.time()
        try:
            answer, usage = generate(question, docs)  # ⑤ 답변 생성
            llm_ms = int((time.time() - t) * 1000)
        except Exception as e:
            # 모델 호출 실패(권한, 사용량 제한 등) 시 500 대신 안내 메시지를 돌려준다
            print(json.dumps({"status": "llm_error", "error": f"{type(e).__name__}: {e}"[:300]}, ensure_ascii=False))
            log({"sessionId": session_id, "createdAt": datetime.now(KST).isoformat(), "question": question,
                 "category": category or "all", "status": "llm_error", "topScore": str(top),
                 "expireAt": int((datetime.now(KST) + timedelta(days=180)).timestamp())})
            return resp(503, {"error": "답변을 만드는 중 문제가 생겼습니다. 잠시 후 다시 시도해 주세요.",
                              "status": "llm_error", "sessionId": session_id})
        # 답변이 "문서에서 확인되지 않습니다."로 시작할 때만 답변 불가로 본다
        # (중간에 "총 학점은 문서에서 확인되지 않습니다"처럼 일부만 말한 정상 답변은 그대로 둔다)
        if answer.strip().startswith("문서에서 확인되지 않습니다"):
            answer, sources, status = NO_ANSWER, [], "no_answer"
        else:
            cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
            picked = [(i, d) for i, d in enumerate(docs, 1) if not cited or i in cited]
            by_doc, sources = {}, []
            for i, d in picked:  # 같은 문서의 여러 조각은 출처 하나로 합치고, 인용 번호는 모두 남긴다
                key = d["url"] or d["title"]
                if key in by_doc:
                    by_doc[key]["ns"].append(i)
                    continue
                by_doc[key] = {"n": i, "ns": [i], "title": d["title"], "category": CATEGORIES.get(d["category"], d["category"]),
                               "date": d["date"], "url": d["url"], "snippet": d["text"][:160]}
                sources.append(by_doc[key])
            status = "answered"

    latency = int((time.time() - started) * 1000)
    now = datetime.now(KST)
    log({"sessionId": session_id, "createdAt": now.isoformat(), "question": question,
         "category": category or "all", "answer": answer, "status": status,
         "topScore": str(top), "sources": [s["title"] for s in sources], "latencyMs": latency,
         "expireAt": int((now + timedelta(days=180)).timestamp())})
    print(json.dumps({"status": status, "topScore": top, "latencyMs": latency, "searchMs": search_ms, "llmMs": llm_ms,
                      "inputTokens": usage.get("inputTokens", 0), "outputTokens": usage.get("outputTokens", 0),
                      "category": category or "all"}))
    return resp(200, {"answer": answer, "sources": sources, "status": status, "sessionId": session_id})


def hello():
    return resp(200, {"service": "학사 길잡이", "message": "API Gateway + Lambda 연결 확인",
                      "stage": os.environ.get("STAGE", "dev"),
                      "time": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")})


def handler(event, context):
    route = event.get("routeKey", "")
    if route == "POST /chat":
        return chat(event)
    return hello()
