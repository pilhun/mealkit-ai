-- 오끼 확장 기능 표 (12-24): 홍보 문구 이력, 가게 FAQ(RAG 맛보기)
-- 기존 표(mk_kits, mk_chats, mk_orders, mk_order_items)는 바꾸지 않습니다. 다시 실행해도 안전합니다.
begin;

-- 1. 홍보 문구 이력: 만든 문구와 자동 검수 결과, 즐겨찾기(다음 생성 때 예시로 사용)
create table if not exists public.mk_promos (
    id bigint generated always as identity primary key,
    kit_id bigint references public.mk_kits (kit_id) on delete set null,
    channel text not null check (channel in ('instagram', 'daangn', 'blog')),
    tone text not null check (tone in ('친근', '정중', '재치')),
    body text not null check (char_length(body) between 1 and 3000),
    passed boolean not null,
    issues text not null default '',
    favorite boolean not null default false,
    model text not null,
    created_by text not null,
    created_at timestamptz not null default now()
);
create index if not exists mk_promos_kit_idx on public.mk_promos (kit_id, created_at desc);
create index if not exists mk_promos_fav_idx on public.mk_promos (channel, created_at desc) where favorite;

-- 2. 가게 FAQ: 조리 답변의 근거 자료 (kit_id가 비어 있으면 모든 상품 공통)
create table if not exists public.mk_faqs (
    id bigint generated always as identity primary key,
    kit_id bigint references public.mk_kits (kit_id) on delete cascade,
    question text not null check (char_length(question) between 1 and 200),
    answer text not null check (char_length(answer) between 1 and 1000),
    keywords text not null default '',
    created_at timestamptz not null default now()
);
create unique index if not exists mk_faqs_question_uidx on public.mk_faqs (question);

-- 3. 서버(service_role)만 읽고 쓰도록 권한 설정
alter table public.mk_promos enable row level security;
alter table public.mk_faqs enable row level security;
revoke all on public.mk_promos, public.mk_faqs from anon, authenticated;
grant select, insert, update, delete on public.mk_promos, public.mk_faqs to service_role;
grant usage, select on all sequences in schema public to service_role;

-- 4. 가상 가게 '오끼'의 FAQ (교육용 가상 정책)
insert into public.mk_faqs (kit_id, question, answer, keywords) values
 (null, '밀키트는 어떻게 보관하나요?', '받으신 뒤 바로 냉장(0~5℃) 보관하고, 받은 날부터 2일 안에 조리하는 것을 권합니다. (가상 가게 안내)', '보관,냉장,냉동,유통기한,며칠'),
 (null, '냉동 보관해도 되나요?', '오끼 밀키트는 냉장용으로 만들었습니다. 냉동하면 채소 식감이 달라질 수 있어 권하지 않습니다. (가상 가게 안내)', '냉동,얼려,보관'),
 (null, '알레르기 재료는 어디서 확인하나요?', '상품 카드와 포장 성분표에 알레르기 표시가 있습니다. 같은 시설에서 다른 재료도 다루므로 알레르기가 있다면 꼭 성분표를 확인하세요.', '알레르기,성분,땅콩,새우,우유'),
 (null, '양을 늘리고 싶어요', '같은 밀키트를 2개 담아 함께 조리하면 됩니다. 물이나 육수는 포장 안내량의 1.8배 정도로 시작해 맛을 보며 맞추세요. (가상 가게 안내)', '양,늘리,2배,곱빼기,많이'),
 (null, '싱거울 때나 짤 때는요?', '싱거우면 동봉 소스를 조금씩 더 넣고, 짜면 물이나 육수를 한 국자씩 더해 맛을 맞추세요.', '싱거,짜,간,소금,맛'),
 ((select kit_id from mk_kits where name='차돌 된장찌개'), '차돌박이는 언제 넣나요?', '된장을 푼 뒤 끓어오를 때 넣으세요. 너무 일찍 넣으면 질겨질 수 있습니다.', '차돌,고기,언제,넣'),
 ((select kit_id from mk_kits where name='해물 순두부찌개'), '해물은 해동해야 하나요?', '냉장 상태 그대로 넣어도 됩니다. 새우 색이 붉게 바뀌고 바지락 입이 벌어지면 익은 것입니다.', '해물,새우,바지락,해동,익'),
 ((select kit_id from mk_kits where name='매콤 닭갈비'), '닭고기가 다 익었는지 어떻게 알아요?', '가장 두꺼운 부분을 잘라 속이 분홍빛 없이 하얗고 맑은 육즙이 나오면 익은 것입니다.', '닭,익,확인,분홍'),
 ((select kit_id from mk_kits where name='버섯 들깨 칼국수'), '면이 자꾸 붙어요', '면을 넣기 전 겉의 덧가루를 털고, 넣은 뒤 1분 정도 젓가락으로 저어 주세요.', '면,붙,칼국수,덧가루'),
 ((select kit_id from mk_kits where name='김치 볶음밥'), '볶음밥이 질척해요', '밥은 식은 밥이나 데운 즉석밥을 쓰고, 센 불에서 넓게 펴서 볶으면 덜 질척합니다.', '질척,밥,눅눅,볶음'),
 ((select kit_id from mk_kits where name='아이용 순한 짜장'), '아이가 먹기에 맵지 않나요?', '고춧가루가 들어가지 않은 순한 맛입니다. 춘장 양을 줄이면 더 순하게 드실 수 있습니다.', '아이,맵,순한,춘장'),
 ((select kit_id from mk_kits where name='연어 간장 덮밥'), '연어를 덜 익혀도 되나요?', '이 밀키트의 연어는 익혀 먹는 용도입니다. 조리 순서대로 속까지 익혀 드세요.', '연어,덜,익,날')
on conflict (question) do nothing;

commit;
