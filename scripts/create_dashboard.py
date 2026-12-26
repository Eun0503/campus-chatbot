"""4주차: CloudWatch 대시보드(campus-chatbot-ops)를 만든다. 다시 실행하면 같은 이름으로 갱신된다."""
import json

import boto3

R, API, FN = "ap-northeast-2", "xhi2frncaj", "campus-chatbot-chat"
MODEL = "global.anthropic.claude-haiku-4-5-20251001-v1:0"
LOG = f"/aws/lambda/{FN}"


def m(title, x, y, metrics, period=60, **kw):
    return {"type": "metric", "x": x, "y": y, "width": 12, "height": 6,
            "properties": {"title": title, "region": R, "view": "timeSeries", "period": period, "metrics": metrics, **kw}}


api = lambda name, **o: ["AWS/ApiGateway", name, "ApiId", API, o]
fn = lambda name, **o: ["AWS/Lambda", name, "FunctionName", FN, o]
br = lambda name, **o: ["AWS/Bedrock", name, "ModelId", MODEL, o]
widgets = [
    m("API 요청 수와 오류 (API Gateway)", 0, 0, [api("Count", stat="Sum", label="전체 요청"), api("4xx", stat="Sum", label="4xx"),
                                          api("5xx", stat="Sum", label="5xx")]),
    m("API 응답 시간 (ms)", 12, 0, [api("Latency", stat="Average", label="평균"), api("Latency", stat="p95", label="p95"),
                                api("Latency", stat="Maximum", label="최대")]),
    m("Lambda 호출·오류·제한", 0, 6, [fn("Invocations", stat="Sum", label="호출"), fn("Errors", stat="Sum", label="오류"),
                                fn("Throttles", stat="Sum", label="제한")]),
    m("Bedrock Claude 토큰 사용량", 12, 6, [br("InputTokenCount", stat="Sum", label="입력 토큰"),
                                      br("OutputTokenCount", stat="Sum", label="출력 토큰")]),
    {"type": "log", "x": 0, "y": 12, "width": 24, "height": 6, "properties": {
        "title": "답변 결과별 건수와 단계별 평균 시간 (Lambda 로그)", "region": R, "view": "table",
        "query": f"SOURCE '{LOG}' | filter ispresent(searchMs) | stats count(*) as cnt, avg(latencyMs) as avg_total, "
                 "avg(searchMs) as avg_search, avg(llmMs) as avg_llm, max(latencyMs) as max_total by status"}},
]
r = boto3.client("cloudwatch", region_name=R).put_dashboard(DashboardName="campus-chatbot-ops",
                                                           DashboardBody=json.dumps({"widgets": widgets}, ensure_ascii=False))
print("대시보드 저장", r.get("DashboardValidationMessages"))
