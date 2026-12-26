# campus-chatbot (학사 길잡이)

학사 공지, 학칙, 장학 안내, 졸업 요건 문서를 바탕으로 학생 질문에 답하고 출처를 보여 주는 RAG 챗봇입니다.
클라우드아키텍처 수업 과제로 만들었습니다.

> **운영 종료 (2026년 12월 26일):** 수업이 끝나 AWS 리소스를 정리했습니다. 웹 화면과 API는 더 이상 열리지 않고, 코드와 보고서만 남아 있습니다.

## 아키텍처

![학사 길잡이 AWS 아키텍처](docs/week1-planning/architecture.png)

주황 화살표는 질문·답변 흐름, 파란 화살표는 데이터 준비 흐름입니다.
자세한 설계는 [1주차 기획서](docs/week1-planning/planning.md)에 있습니다.

## 폴더 구조

```
frontend/         채팅 화면 (S3 + CloudFront로 배포)
lambda/chat/      질문 처리 Lambda (POST /chat: 검색 → 근거 확인 → Claude 답변 → 출처 반환)
lambda/collect/   문서 수집 Lambda (뼈대만 있음)
scripts/          문서 수집(collect_docs.py, 원문은 저장소에 올리지 않음), 운영 점검(ops_test.py), 대시보드 생성(create_dashboard.py)
docs/             주차별 과제 자료 (구성도 등)
```

## 진행 상황

- [x] 1주차: 서비스 기획 및 AWS 아키텍처 설계 ([기획서](docs/week1-planning/planning.md))
- [x] 2주차: AWS 환경 및 개발 환경 구성, 테스트 API 배포 ([보고서](docs/week2-setup/setup-report.md))
- [x] 3주차: RAG 챗봇 MVP (문서 검색 → 답변 생성 → 출처 표시) ([보고서](docs/week3-mvp/report.md), [디버깅 이력](docs/week3-mvp/debug-log.md))
- [x] 4주차: 서비스 모니터링 및 운영 결과 분석 ([보고서](docs/week4-operations/report.md))

문서 자동 수집(EventBridge)과 Cognito 로그인은 설계만 하고 구현하지 않았습니다.

## 2주차 AWS 구성 (서울 리전 ap-northeast-2)

| 구분 | 리소스 | 설명 |
|---|---|---|
| 웹 화면 | S3 `campus-chatbot-web-…` + CloudFront | 퍼블릭 액세스 차단, OAC로 CloudFront만 읽기 허용 |
| 문서 저장소 | S3 `campus-chatbot-docs-…` | 분야별 폴더(haksa, scholarship, graduation, calendar), 버전 관리 켬 |
| 대화 기록 | DynamoDB `campus-chatbot-chat-history` | 온디맨드, 키: sessionId + createdAt |
| API | API Gateway(HTTP API) `GET /hello` → Lambda `campus-chatbot-chat` | 연결 확인용 테스트 API |
| 권한 | IAM 역할 `campus-chatbot-chat-lambda-role` | 로그 기록 + DynamoDB 저장만 |
| 권한 | IAM 역할 `campus-chatbot-collect-lambda-role` | 로그 기록 + 문서 버킷 저장만 |
| 권한 | IAM 정책 `campus-chatbot-ta-upload-policy` | 조교용: 문서 버킷 목록 보기·업로드만 |

## 3주차 MVP 구성

| 구분 | 리소스 | 설명 |
|---|---|---|
| 검색 문서 | 학부 홈페이지 공개 문서 20개 | 학사공지·장학공지 16개, 졸업요건표·교육과정·학과 내규 PDF 4개 |
| RAG | Bedrock Knowledge Bases `campus-chatbot-kb` | Titan Text Embeddings V2(1024차원), 600토큰 단위 분할 |
| 벡터 저장소 | Amazon S3 Vectors `campus-chatbot-vectors-…` | 1주차 설계의 OpenSearch Serverless는 상시 요금이 나가서 S3 Vectors로 변경 |
| 답변 생성 | Bedrock Claude Haiku 4.5 (global 추론 프로필) | 최고 검색 점수가 기준(0.62)보다 낮거나 문서에 근거가 없으면 답변 불가 안내 |

## 4주차 운영 점검

- CloudWatch 대시보드로 요청 수, 오류, 응답 시간을 확인하고 대표 질문 20개의 답변을 원문과 비교했습니다.
- 검색 개수를 5개에서 8개로 늘리고 오늘 날짜를 함께 전달하도록 고쳐, 틀리거나 답하지 못한 질문이 3개에서 1개로 줄었습니다.
- 남은 문제: 2026학번 총 졸업학점 질문은 아직 맞게 답하지 못합니다.

## 개발 환경

- Claude Code (코드 작성 보조)
- Git + GitHub, GitHub CLI
- AWS CLI v2 (서울 리전 기본 설정)
- Python 3.13 (Lambda 런타임)
