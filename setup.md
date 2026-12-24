# aichat 실행 및 설정

## 설치

Python 3.12를 사용합니다. PowerShell에서 저장소 루트로 이동해 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`.env`가 아직 없다면 `.env.example`을 복사해 프로젝트 설정을 입력합니다.

| 변수 | 용도 |
| --- | --- |
| `SUPABASE_URL` | Supabase 프로젝트 URL |
| `SUPABASE_SERVICE_ROLE_KEY` | 서버의 DB 연결에 사용하는 비밀 키 |
| `SUPABASE_PUBLISHABLE_KEY` | Supabase Auth 로그인과 토큰 검증에 사용하는 Publishable 키 |
| `AICHAT_ADMIN_USER_IDS` | 관리자로 승인한 Supabase Auth 사용자 UID를 쉼표로 구분한 목록 |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | 웹 채팅에 사용할 Gemini 설정 |

## 데이터베이스와 계정

1. 빈 Supabase 프로젝트의 SQL Editor에서 [초기 스키마](sql/schema.sql)를 실행합니다. 이 스키마는 세 테이블의 RLS를 활성화하고 데이터 접근 권한을 서버의 `service_role`에 부여합니다. 기존 프로젝트에서는 테이블 정의와 직접 Data API 접근 권한을 확인한 뒤 적용합니다. [Supabase RLS 문서](https://supabase.com/docs/guides/database/postgres/row-level-security)
2. Supabase Auth에 이메일·비밀번호로 로그인할 계정을 준비합니다. 게시판·상품 변경을 허용할 사용자의 UID만 `AICHAT_ADMIN_USER_IDS`에 추가합니다. [Supabase 이메일 로그인 문서](https://supabase.com/docs/reference/python/auth-signinwithpassword)
3. 기존 채팅의 `user_id`가 임의 문자열인 경우, 기존 레코드는 그대로 보존됩니다. 로그인 후 과거 채팅을 이어 보려면 소유자를 확인한 뒤 해당 값을 Auth 사용자 UID에 연결하는 데이터 이관이 필요합니다.

게시판·상품은 공개 조회, 관리자 변경으로 운영합니다. 채팅은 로그인 계정의 대화 이력을 사용합니다. 채팅 호출 간격 제한은 사용자당 5초이며 프로세스별로 적용됩니다. 여러 워커나 인스턴스에서 공통 한도가 필요하면 배포 환경의 공유 제한 장치를 사용합니다.

## 실행과 검증

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.app.main:app --reload
py -m uvicorn src.app.main:app --reload
```

[홈](http://127.0.0.1:8000/)에서 로그인하고 [API 문서](http://127.0.0.1:8000/docs)에서 API를 확인할 수 있습니다. 배포 시작 명령도 `src.app.main:app`을 사용합니다.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s src/test -v
```

자동 테스트는 Supabase Auth, DB, Gemini를 대체합니다. 실제 테스트 프로젝트에서는 스키마 적용 후 일반 사용자와 관리자 계정으로 로그인해 채팅과 CRUD를 확인합니다.
