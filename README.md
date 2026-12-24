# 🍲 오끼(오늘의 끼니) — 밀키트 AI 추천·조리 도우미

> 인원·시간·입맛을 말하면 AI가 **가게에 있는 밀키트 중에서만** 골라 주고, 조리 중 궁금한 점에도 답해 주는 생성형 AI 서비스입니다.
> KT Cloud TECH UP 생성형AI 5기 · 3차 취업 준비 역량 테스트 개인 과제 (2026-12-23 ~ 2027-01-04)
>
> 🌐 배포 주소: https://mealkit-ai.onrender.com/ui/mealkit  
> 📘 API 문서(Swagger): https://mealkit-ai.onrender.com/docs  
> ⏱ 무료 서버라 한동안 접속이 없으면 잠듭니다. 첫 접속 때 50초쯤 기다려 주세요.

![대표 화면](docs/images/main.png)

---

## 1. 만든 사람

| 이름 | GitHub | 한 일 |
|---|---|---|
| 전필훈 | [pilhun](https://github.com/pilhun) | 주제 기획, 밀키트 DB 설계, 추천·조리 AI API, 로그인 연동, 화면, 시험, 배포 |

AI 채팅·게시판·상품(item) 관리는 수업(생성형AI 04 응용 앱)에서 함께 만든 기능을 바탕으로 했고, **밀키트 기능은 이 과제를 위해 새로 만들었습니다.**

## 2. 주요 기능

| 기능 | 설명 | 누가 |
|---|---|---|
| 🛒 밀키트 목록 | 비슷한 음식 사진·이름·가격·인분·조리 시간·매운맛·태그·알레르기 표시 | 누구나 (로그인 없이) |
| 📊 한눈에 비교 | 상품별 조리 시간·가격 막대그래프 (막대 색 = 매운맛) | 누구나 |
| 🤖 AI 추천 | 인원·시간·매운맛·좋아하는 것·빼고 싶은 재료로 DB에서 먼저 거른 뒤, AI가 그 안에서만 2개 추천 + 이유. Gemini(기본)와 GPT 중 선택 | 누구나 (로그인 없이) |
| 👩‍🍳 조리 도우미 | 고른 밀키트의 조리 순서에 근거해 답변, **최근 대화 3개를 기억**. Gemini(기본)와 GPT 중 선택 | 누구나 (로그인 없이) |
| 📣 홍보 문구 만들기 | 상품을 눌러 연 창에서 버튼을 누르면 등록된 상품 정보로 인스타그램용·당근용 문구 작성, 복사 버튼 | 관리자 |
| 🗂 상품 관리 | 밀키트 등록·조회·수정·삭제 | 관리자 |
| 📜 대화 기록 | 사용자별 추천·조리 기록 조회·삭제 | 관리자 |
| 🧺 장바구니 | 추천·상품 카드에서 **담기**, 수량 조절, "OOO원 더 담으면 무료배송" 안내 (3만 원 이상 무료) | 누구나 |
| 🙋 회원가입·로그인 | 한 창에서 가입/로그인, **가입 즉시 로그인** (인증 메일 없음) | 누구나 |
| 💳 주문 (모의 결제) | 주문서(받는 분 별명·요청사항) → 모의 결제 → 주문 완료. **실제 결제·배송 없음** | 회원 |
| 📦 내 주문 / 전체 주문 | 회원은 내 주문, 관리자는 전체 주문 목록 | 회원 / 관리자 |
| 📍 회사 소개 | 매장 안내 + 카카오맵 (키가 없으면 "카카오맵에서 보기" 링크로 대신) | 누구나 |
| 📣 홍보 문구 고도화 | 채널 3개(인스타·당근·블로그)·말투 3가지 선택, **자동 검수**(상품명·가격·금지 표현), 이력 저장, ⭐ 문구를 다음 생성의 예시로 사용 | 관리자 |
| 👍 답변 평가 + Few-shot | 조리 답변에 👍/👎, 👍 받은 답변 2개를 같은 상품의 프롬프트 예시로 사용 | 누구나 |
| 📎 가게 FAQ (RAG 맛보기) | 질문과 키워드가 맞는 가게 FAQ 2개를 답변 근거로 넣고 "참고한 자료" 표시. 관리자가 FAQ 추가·삭제 | 누구나 / 관리자 |
| 📷 완성 사진 평가 | 요리 사진 1장을 조리 순서와 비교해 3문장 평가 (Gemini 이미지 입력). **사진은 저장하지 않음** | 누구나 |
| 📊 관리자 대시보드 | 주문 수·모의 매출·👍 비율·검수 통과율, 인기 상품·AI 사용 막대 | 관리자 |
| 🎁 후기 공유 리워드 (시험판) | 구매한 회원이 **직접 쓴 소감**을 AI가 다듬음 → 첫 줄 `#광고` 표시 자동 → 게시 주소 제출 → 관리자 확인 후 모의 500P → 다음 주문 할인 | 회원 / 관리자 |
| 💬 수업 기능 | AI 채팅, 게시판, 상품 관리 | 수업 내용 기반 |

**안전장치**
- AI가 목록에 없는 상품을 지어내면 서버가 걸러냅니다 (목록 밖 id·중복 제거, JSON 형식 검사).
- 모든 AI 답변 끝에 "※ 알레르기가 있다면 성분표를 꼭 확인하세요." 문구를 서버가 붙입니다.
- 홍보 문구에 실제 상품 이름과 가격이 없으면 서버가 돌려보냅니다.
- 조리 순서에 없는 내용은 "모른다"고 답하도록 지시했습니다.
- 손님은 로그인 없이 쓰되 상품 등록·수정·삭제는 할 수 없습니다. 손님 대화는 브라우저별 번호(쿠키)로 나눠 저장합니다.
- 공개 서비스의 비용을 막기 위해 밀키트 AI 호출을 전체 1분 20회, 하루 300회로 제한합니다. (서버를 다시 켜면 횟수가 초기화됩니다)
- 주문 금액은 화면 값이 아니라 **서버가 DB 가격으로 다시 계산**합니다. 주문 당시 가격을 주문 상품 표에 따로 저장합니다.
- 결제는 시연용 **모의 결제**이고, 주소·전화번호는 받지 않습니다. 회원가입은 시간당 30건으로 제한합니다.
- 사진 평가는 사진을 저장하지 않고, 브라우저에서 크기를 줄여 보냅니다(사진 속 위치 정보도 빠짐).
- 후기 리워드: 포인트도 경제적 대가이므로 공정위 「추천·보증 심사지침」에 맞춰 글 **첫 줄에 광고 표시**를 서버가 강제합니다. 손님이 지워도 다시 넣고, 관리자는 실제 게시물의 표시를 확인했다고 체크해야 승인할 수 있습니다.
- 후기 리워드: AI가 손님 소감에 없는 말을 덧붙이지 못하도록, 소감보다 **문장이 늘면 경고하고 제출을 막습니다**. 같은 주문·상품은 한 번만 적립됩니다.
- 데이터는 모두 가상 가게 "오끼"의 가상 상품입니다. 포인트·결제는 모의입니다.

## 3. 사용 기술

| 구분 | 기술 |
|---|---|
| 🖥 Frontend | HTML · CSS · JavaScript (그래프도 CSS로 직접 그림) · 카카오맵 JavaScript SDK(회사 소개 지도) |
| ⚙️ Backend / 🤖 AI Service | Python 3.12 · FastAPI · Pydantic · Uvicorn |
| 🗄 DB · 로그인 | Supabase (PostgreSQL, Row Level Security, Supabase Auth) |
| 🧠 LLM | Google Gemini (기본, 사진 평가는 이미지 입력) · OpenAI GPT (선택) · 프롬프트 기법: JSON 출력 약속, Few-shot, RAG(키워드 검색) |
| 🔧 도구 · 배포 | VS Code · GitHub · Swagger(OpenAPI) · unittest · Render |

## 4. 시스템 흐름

```
[브라우저 /ui/mealkit]
      │  ① 목록 GET /mealkit/kits            (공개)
      │  ② 추천 POST /mealkit/recommend      (공개, 손님 쿠키)
      │  ③ 조리 POST /mealkit/cook           (공개, 손님 쿠키)
      │  ④ 홍보 문구 POST /mealkit/promo     (관리자 토큰)
      │  ⑤ 회원가입 POST /auth/signup → 주문 POST /mealkit/orders (회원 토큰, 모의 결제)
      │  ⑥ 내 주문 GET /mealkit/orders/me · 전체 주문 GET /mealkit/admin/orders
      │  ⑦ 홍보 문구 POST /mealkit/promo/v2 · 👍 POST /mealkit/chats/{id}/feedback · 사진 POST /mealkit/photo-check
      │  ⑧ 후기 공유 POST /mealkit/shares/draft → /submit → 관리자 승인 → 포인트
      ▼
[FastAPI 서버  src/app/main.py]
      │
      ├─▶ [Supabase DB]   mk_kits(상품) · mk_chats(대화 기록) · mk_orders(주문) · mk_order_items(주문 상품)
      │                   mk_promos(문구 이력) · mk_faqs(가게 FAQ) · mk_shares(후기 공유) · mk_points(포인트 장부)
      │      └ 조건으로 후보 거르기 / 최근 조리 대화 3개 읽기 / 기록 저장 / 주문 금액을 DB 가격으로 다시 계산
      │
      └─▶ [LLM Gemini·GPT]  후보 목록 + 조건 → JSON 추천
                            조리 순서 + 최근 대화 → 3문장 답변
                            상품 정보 → 인스타·당근 홍보 문구
```

## 5. 폴더 구조 (밀키트 관련)

| 위치 | 역할 |
|---|---|
| `sql/mealkit.sql` | 표 만들기 (mk_kits, mk_chats, 권한) |
| `sql/mealkit_seed.sql` | 가상 밀키트 10개 |
| `src/api/mealkit_prompt.py` | 추천·조리·홍보 문구 프롬프트, 알레르기 문구 |
| `src/db/mealkit.py` | 밀키트 DB 읽기·쓰기 |
| `src/model/MealkitModel.py` | 입력값 모양과 범위 검사 |
| `src/app/mealkit_app.py` | API 주소(라우터) |
| `src/web/mealkit.html`, `assets/mealkit.js`, `assets/mealkit.css` | 밀키트 화면 |
| `src/web/assets/kits/` | 상품 예시 사진 10장 (상품 이름과의 연결은 `mealkit.js`의 `kitPhotos`) |
| `src/web/assets/fonts/` | 제목 글꼴 "주아"와 이용 조건(SIL OFL 1.1) |
| `src/test/test_mealkit_api.py` | 자동 시험 |
| `sql/shop_orders.sql` | 주문 표 만들기 (mk_orders, mk_order_items, 권한) |
| `src/app/shop_app.py` · `src/db/shop.py` · `src/model/ShopModel.py` | 회원가입·주문 API, 주문 DB 읽기·쓰기, 주문 입력 검사 |
| `src/web/assets/shop.js` | 장바구니·주문서·내 주문·회사 소개 지도 화면 |
| `src/test/test_shop_api.py` | 회원가입·주문 자동 시험 |
| `sql/plus.sql` · `sql/share_reward.sql` | 확장 표 (문구 이력·FAQ / 후기 공유·포인트) |
| `src/app/plus_app.py` · `src/db/plus.py` · `src/api/plus_prompt.py` | 홍보 문구 고도화·피드백·FAQ·대시보드·사진 평가 |
| `src/app/reward_app.py` · `src/db/reward.py` | 후기 공유 리워드 (시험판) |
| `src/api/vision_api.py` | Gemini 사진 입력 호출 |
| `src/web/okki.html` · `assets/okki.js` · `assets/okki.css` | 한 페이지 새 화면 (이전 화면은 `mealkit.html`) |
| `src/test/test_plus_api.py` · `test_reward_api.py` | 확장 기능 자동 시험 |

## 6. 실행 방법

```powershell
# 1) 가상환경과 패키지
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) 환경 설정: .env.example을 .env로 복사한 뒤 값 입력 (값은 절대 커밋하지 않음)
copy .env.example .env

# 3) 서버 실행
.\.venv\Scripts\python.exe -m uvicorn src.app.main:app --reload
```

**DB 준비 (Supabase SQL Editor에서 순서대로)**
1. `sql/schema.sql` (수업 공통 표)
2. `sql/mealkit.sql` (밀키트 표)
3. `sql/mealkit_seed.sql` (가상 상품 10개, 다시 실행해도 중복 없음)
4. `sql/shop_orders.sql` (주문 표)
5. `sql/plus.sql` (홍보 문구 이력·가게 FAQ)
6. `sql/share_reward.sql` (후기 공유·포인트, 주문 표에 points_used 추가)

**카카오맵(선택)**: Kakao Developers 앱의 JavaScript 키를 `.env`의 `KAKAO_JS_KEY`에 넣고, JavaScript SDK 도메인에 `http://localhost:8000`, `http://127.0.0.1:8000`, 배포 주소를 등록한 뒤 카카오맵 사용 설정을 켭니다. 키가 없으면 지도 대신 "카카오맵에서 보기" 링크가 나옵니다.

**계정 준비**: 손님 계정은 필요 없습니다. Supabase Authentication → Users에 관리자 계정을 만들고, 그 UID를 `.env`의 `AICHAT_ADMIN_USER_IDS`에 넣습니다.

| 주소 | 용도 |
|---|---|
| http://127.0.0.1:8000/ui/mealkit | 한 페이지 밀키트 화면 (끼니 찾기 → 추천 → 메뉴 → 조리 도우미 → FAQ → 매장). 첫 주소 `/`도 여기로 연결 |
| http://127.0.0.1:8000/ui/mealkit-classic | 이전 화면 (메뉴별로 나뉜 화면) |
| http://127.0.0.1:8000/ui/home | 수업 때 만든 홈 (AI 채팅 · 게시판 · 상품 관리) |
| http://127.0.0.1:8000/docs | Swagger (API 시험) |

**Render 배포 (Free)**

| 항목 | 값 |
|---|---|
| 종류 | Web Service, Python, Free |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn src.app.main:app --host 0.0.0.0 --port $PORT` |
| Environment | `.env.example`에 있는 이름대로 값 입력 (저장소에는 값 없음) |

무료 플랜은 15분 동안 접속이 없으면 잠들고, 첫 접속 때 약 50초 기다립니다.

## 7. API 목록

| TAG | 방법 | 주소 | 권한 | 하는 일 |
|---|---|---|---|---|
| 밀키트 상품 | GET | `/mealkit/kits` | 공개 | 상품 목록 |
| 밀키트 상품 | GET | `/mealkit/kits/{kit_id}` | 관리자 | 상품 상세 |
| 밀키트 상품 | POST | `/mealkit/kits` | 관리자 | 상품 등록 (이름 중복 409) |
| 밀키트 상품 | PUT | `/mealkit/kits/{kit_id}` | 관리자 | 상품 수정 |
| 밀키트 상품 | DELETE | `/mealkit/kits/{kit_id}` | 관리자 | 상품 삭제 |
| 밀키트 AI | POST | `/mealkit/recommend` | 공개 | 조건에 맞는 밀키트 2개 추천 |
| 밀키트 AI | POST | `/mealkit/cook` | 공개 | 조리 질문 답변 (최근 대화 3개 기억) |
| 밀키트 AI | POST | `/mealkit/promo` | 관리자 | 인스타그램·당근 홍보 문구 만들기 |
| 밀키트 대화 기록 | GET | `/mealkit/chats/{user_id}` | 관리자 | 사용자별 기록 조회 |
| 밀키트 대화 기록 | DELETE | `/mealkit/chats/{user_id}` | 관리자 | 사용자별 기록 삭제 |
| Authentication | POST | `/auth/signup` | 공개 | 회원가입 (가입 즉시 로그인 토큰) |
| 밀키트 주문 | GET | `/mealkit/config` | 공개 | 배송비 규칙·지도 공개 키 |
| 밀키트 주문 | POST | `/mealkit/orders` | 회원 | 주문하기 (모의 결제, 금액 서버 계산) |
| 밀키트 주문 | GET | `/mealkit/orders/me` | 회원 | 내 주문 목록 |
| 밀키트 주문 | GET | `/mealkit/admin/orders` | 관리자 | 전체 주문 목록 |
| 밀키트 홍보 문구 | POST | `/mealkit/promo/v2` | 관리자 | 채널·말투 선택, 자동 검수, 이력 저장 |
| 밀키트 홍보 문구 | GET / PATCH | `/mealkit/promos`, `/mealkit/promos/{id}` | 관리자 | 이력 조회 / ⭐ 즐겨찾기 |
| 밀키트 AI | POST | `/mealkit/chats/{chat_id}/feedback` | 본인 | 조리 답변 👍/👎 |
| 밀키트 AI | POST | `/mealkit/photo-check` | 공개 | 완성 사진 평가 (저장 안 함) |
| 밀키트 FAQ | GET / POST / DELETE | `/mealkit/faqs`, `/mealkit/faqs/{id}` | 공개 / 관리자 | FAQ 목록 / 추가·삭제 |
| 밀키트 관리 | GET | `/mealkit/admin/stats` | 관리자 | 대시보드 숫자 |
| 고객 홍보 리워드 | GET | `/mealkit/points/me`, `/mealkit/shares/me` | 회원 | 내 포인트·내 후기 공유 |
| 고객 홍보 리워드 | POST | `/mealkit/shares/draft`, `/mealkit/shares/{id}/submit` | 회원 | 소감 다듬기 / 게시 주소 제출 |
| 고객 홍보 리워드 | GET / POST | `/mealkit/admin/shares`, `/mealkit/admin/shares/{id}/review` | 관리자 | 확인 목록 / 승인·반려 |

![Swagger](docs/images/swagger.png)

**오류 코드**: 401 로그인 필요 · 403 권한 없음 · 404 없는 상품 · 409 이름 중복 · 422 입력값 오류 · 429 AI 사용 한도 초과 · 502 AI 응답 오류 · 503 DB 연결 오류

## 8. 시연 시나리오 (동영상 순서)

| 순서 | 화면 | 하는 일 | 기대 결과 |
|---|---|---|---|
| 1 | 전체 메뉴 | 상품 목록 확인 → 분류 버튼(국물·안 매운맛 등) → 상품 눌러 자세히 보기 | 카드 10개, 알레르기 표시 |
| 2 | 끼니 찾기 | 2인 · 20분 · 안 매운 것 · 새우 빼고 → 내 끼니 찾기 | 조건에 맞는 상품 최대 2개 + 이유 + 알레르기 문구 (예: 우삼겹 숙주볶음, 아이용 순한 짜장. AI에 따라 달라질 수 있음) |
| 3 | 조리 톡 | 추천 카드 "이걸로 조리 질문" → "양파는 언제 넣어요?" | 조리 순서 근거 답변 |
| 4 | 조리 톡 | 이어서 "그다음은요?" | 앞 대화를 기억한 답변 |
| 5 | 홍보 문구 | 관리자 로그인 → 전체 메뉴에서 상품을 눌러 "📣 홍보 문구 만들기" | 인스타그램·당근 문구 2개 |
| 6 | 장바구니·주문 | 추천 카드 "🛒 담기" 2개 → 장바구니 → 주문하기 → 회원가입 → 받는 분 입력 → 모의 결제 | 주문 완료 번호, 무료배송 안내 |
| 7 | 내 주문 | 오른쪽 위 "내 주문" | 방금 주문 표시 (관리자는 전체 주문도) |
| 8 | 회사 소개 | 회사 소개 메뉴 | 매장 안내 + 지도 |
| 9 | Swagger | 관리자로 상품 추가 → 대화 기록 조회 | 200 / 기록 목록 |
| 10 | 조리 도우미 | "차돌박이 언제 넣어요?" → 👍 | 답변 아래 📎 가게 FAQ 근거, 👍 저장 |
| 11 | 조리 도우미 → 📷 사진 평가 | 완성 요리 사진 올리기 | 잘된 점·팁 3문장 + 안내 |
| 12 | 관리 → 홍보 문구 | 3채널·정중 → ⭐ → 다시 만들기 | 검수 통과 표시, "⭐ 예시를 참고했어요" |
| 13 | 내 주문 → 📣 후기 공유 → 관리 → 🎁 후기 공유 승인 → 다음 주문 | 소감 쓰기 → 다듬기 → 주소 제출 → 확인 체크 후 승인 → 포인트 사용 | 첫 줄 #광고, +500P, 결제 금액 할인 |

![추천 화면](docs/images/recommend.png)

## 9. 어려웠던 점과 해결 / 다음에 할 것

| 어려웠던 점 | 해결 |
|---|---|
| AI가 목록에 없는 상품을 추천할 수 있음 | DB에서 후보를 먼저 거르고, 응답의 kit_id를 서버가 다시 검사 |
| AI 응답이 JSON이 아닐 때 | 코드 블록으로 감싼 JSON은 풀어서 읽고, 그래도 아니면 502로 안내 |
| 새 표 저장이 권한 오류로 실패 | SQL에 `service_role` 권한(grant) 추가 |
| 대화가 길어지면 토큰 비용 증가 | 같은 사용자·같은 상품의 최근 3개만 프롬프트에 포함 |
| AI가 "덧붙이지 말라"는 지시에도 손님 소감에 없는 말("다음에 또 먹겠다")을 추가 | 지시만 믿지 않고 서버가 **문장 수를 비교**해 늘면 경고·제출 차단 |
| "상품 이름을 꼭 넣어라" 규칙 때문에 문장 끝에 이름이 어색하게 붙음 | 이름은 해시태그 자리로 분리, 검수도 해시태그 형태 인정 |
| FAQ는 찾았는데 내용이 비어 있어 "알 수 없다"는 답 | RAG 품질은 검색보다 **자료 품질**이 결정 → 가게 정보 입력을 중요 단계로 |
| 화면을 고쳤는데 브라우저가 예전 파일을 씀 | 화면 파일 주소에 버전 표시(`?v=`) |

**다음에 할 것**: 벡터 검색(pgvector) RAG로 교체 · 로그인·회원가입 창 분리 · FAQ 고치기 · 플랫폼별 상업 게시물 정책 확인 후 리워드 정식화 · 실제 결제(PG) 연동과 주문 상태 관리

## 10. 사진·글꼴 출처

제목 글꼴은 우아한형제들의 [주아(Jua)](https://fonts.google.com/specimen/Jua)이며 [SIL Open Font License 1.1](https://openfontlicense.org)로 이용합니다. 전문은 `src/web/assets/fonts/OFL-Jua.txt`에 있습니다.

이해를 돕기 위한 **비슷한 음식 사진**이며 실제 상품 사진이 아닙니다. 모두 Wikimedia Commons에서 받아 640×480으로 자르고 크기를 줄였습니다.

| 상품 | 파일 | 찍은 사람 | 원본 | 이용 조건 |
|---|---|---|---|---|
| 차돌 된장찌개 | `doenjang-jjigae.jpg` | 이동원 | [원본](https://commons.wikimedia.org/wiki/File:Doenjang-jjigae_4.jpg) | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 우삼겹 숙주볶음 | `beef-bean-sprouts.jpg` | naotakem | [원본](https://commons.wikimedia.org/wiki/File:Pork%2C_kimchee%2C_and_bean_sprout_stir_fry%2C_assorted_Korean_sides%2C_miso_soup_with_daikon_radish%2C_brown_rice_%E8%B1%9A%E3%83%92%E3%83%AC%E3%81%A8%E3%82%AD%E3%83%A0%E3%83%81%E3%81%A8%E3%82%82%E3%82%84%E3%81%97%E7%82%92%E3%82%81%E3%80%81%E9%9F%93%E5%9B%BD%E6%83%A3%E8%8F%9C%E3%80%81%E5%A4%A7%E6%A0%B9%E3%81%AE%E5%91%B3%E5%99%8C%E6%B1%81%E3%80%81%E7%8E%84%E7%B1%B3.jpg) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 아이용 순한 짜장 | `jajangmyeon.jpg` | KFoodaddict | [원본](https://commons.wikimedia.org/wiki/File:Jajangmyeon_by_KFoodaddict.jpg) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 해물 순두부찌개 | `sundubu-jjigae.jpg` | yummiec00kies | [원본](https://commons.wikimedia.org/wiki/File:Korean_stew-Sundubu_jjigae-01.jpg) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 매콤 닭갈비 | `dakgalbi.jpg` | Fumikas Sagisavas | [원본](https://commons.wikimedia.org/wiki/File:Chuncheon_sizzling_chicken_%28Dakgalbi%29.jpg) | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 버섯 들깨 칼국수 | `kalguksu.jpg` | jslander | [원본](https://commons.wikimedia.org/wiki/File:Korean.noodle-Kalguksu-01.jpg) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 연어 간장 덮밥 | `salmon-rice.jpg` | ノボホショコロトソ | [원본](https://commons.wikimedia.org/wiki/File:Salmon_don_of_Nakau_01.jpg) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| 소불고기 전골 | `bulgogi-jeongol.jpg` | hyun chun kim | [원본](https://commons.wikimedia.org/wiki/File:Bulgogi-jeongol_1.jpg) | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 비건 두부 스테이크 | `tofu-steak.jpg` | Masahiko Satoh | [원본](https://commons.wikimedia.org/wiki/File:%E8%B1%86%E8%85%90%E3%82%B9%E3%83%86%E3%83%BC%E3%82%AD_%2810725311003%29.jpg) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| 김치 볶음밥 | `kimchi-fried-rice.jpg` | Sharon Ang | [원본](https://commons.wikimedia.org/wiki/File:Kimchi_fried_rice.jpg) | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |

---
※ 이 프로젝트의 가게·상품·가격은 모두 교육용 가상 데이터입니다.
