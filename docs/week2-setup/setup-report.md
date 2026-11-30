# 2주차 AWS 환경 및 개발 환경 구성 보고서

> 클라우드아키텍처 2주차 과제로 제출한 보고서를 Markdown으로 옮긴 것입니다.

## 1. 사용한 AWS 서비스

1주차에 설계한 학사 길잡이 RAG 챗봇 아키텍처를 바탕으로, 서비스에 필요한 AWS 기본 환경과 개발 환경을 구성하고 테스트 API를 배포해 동작을 확인했다. 모든 리소스는 서울 리전(ap-northeast-2)에 만들었다.

| 구분 | 리소스 | 설정 내용 |
|---|---|---|
| 웹 화면 | S3 campus-chatbot-web + CloudFront | 채팅 화면 파일을 올리는 버킷. 퍼블릭 액세스를 막고 CloudFront(OAC)로만 보이게 함 |
| 문서 저장소 | S3 campus-chatbot-docs | 분야별 폴더(haksa, scholarship, graduation, calendar) 생성, 버전 관리 켬 |
| 대화 기록 | DynamoDB campus-chatbot-chat-history | 온디맨드 모드, 키는 sessionId + createdAt |
| API | API Gateway(HTTP API) + Lambda campus-chatbot-chat | GET /hello 테스트 API, Python 3.13 런타임 |
| 권한 | IAM 역할 2개, IAM 정책 1개 | 2번 항목 참고 |

OpenSearch Serverless와 Bedrock Knowledge Bases는 만들기만 해도 요금이 나가서, 실제로 문서 검색을 연결하는 주차에 만들기로 했다. 서울 리전 Bedrock에서 Claude 모델과 Titan 임베딩 V2를 쓸 수 있는 것은 미리 확인했다.

## 2. 접근 권한 및 개발 환경

### 기본 접근 권한 설정

- **IAM 역할: campus-chatbot-chat-lambda-role**
  질문 처리 Lambda용. CloudWatch Logs 기록과 대화 기록 테이블 저장(dynamodb:PutItem)만 허용
- **IAM 역할: campus-chatbot-collect-lambda-role**
  문서 수집 Lambda용. 로그 기록과 문서 버킷 저장(s3:PutObject)만 허용
- **IAM 정책: campus-chatbot-ta-upload-policy**
  조교용. 문서 버킷 목록 보기와 업로드만 허용 (조교 사용자는 실제 운영 때 만들고 이 정책을 붙일 예정)
- **웹 버킷 정책**
  지정한 CloudFront 배포만 읽을 수 있게 설정. S3 주소로 바로 접속하면 403이 나오는 것을 확인함

### 개발 환경 구성

| 도구 | 용도 |
|---|---|
| Claude Code | 코드 작성과 AWS 리소스 구성 보조 |
| Git, GitHub CLI | 소스 코드 버전 관리, GitHub 저장소 생성과 업로드 |
| AWS CLI v2 | 서울 리전을 기본으로 설정해 S3, Lambda, API Gateway 등을 생성 |
| Python 3.13 | Lambda 런타임 (질문 처리 함수 배포, 문서 수집 함수는 코드만 준비) |
| Chrome | 배포한 화면과 API 응답 확인 |

## 3. GitHub 저장소

- **주소: https://github.com/Eun0503/campus-chatbot**
  공개 저장소. README에 아키텍처 구성도와 이번 주 AWS 구성 내용을 정리함
- **폴더 구조**
  frontend(채팅 화면), lambda/chat(질문 처리), lambda/collect(문서 수집 뼈대), docs(주차별 자료)
![그림 1. GitHub 저장소 화면](images/week2-1.png)

*그림 1. GitHub 저장소 화면*

## 4. 기본 실행 확인 및 다음 단계

### 테스트 API 호출

https://xhi2frncaj.execute-api.ap-northeast-2.amazonaws.com/hello

![그림 2. API Gateway → Lambda 응답](images/week2-2.png)

*그림 2. API Gateway → Lambda 응답*

### CloudFront로 배포한 화면에서 API 호출

https://d92b9cbsfkgb2.cloudfront.net

![그림 3. 테스트 화면에서 버튼을 눌러 API 응답(HTTP 200)을 확인](images/week2-3.png)

*그림 3. 테스트 화면에서 버튼을 눌러 API 응답(HTTP 200)을 확인*

### 다음 단계

- 문서 수집 Lambda 구현 (공지 수집, HWP 텍스트 추출, 분야별 문서 정보 생성)과 EventBridge 하루 1회 실행 연결
- Bedrock Knowledge Bases와 OpenSearch Serverless 연결, 질문 처리 Lambda에 검색·답변 생성 추가
- Cognito 로그인 연결과 API 호출 제한 설정
