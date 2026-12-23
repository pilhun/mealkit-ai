begin;

-- 1. 밀키트 상품 정보를 저장할 테이블과 상품명 고유 인덱스
create table if not exists public.mk_kits (
    kit_id bigint generated always as identity primary key,
    name text not null,
    price int not null check (price >= 0),
    servings int not null check (servings between 1 and 6),
    cook_min int not null check (cook_min between 1 and 180),
    spicy int not null default 0 check (spicy between 0 and 3),
    tags text not null default '',
    ingredients text not null,
    allergens text not null default '',
    steps text not null,
    created_at timestamptz not null default now()
);

create unique index if not exists mk_kits_name_uidx on public.mk_kits (name);

-- 2. 추천·조리 답변을 저장할 테이블과 최근 기록 조회용 인덱스
create table if not exists public.mk_chats (
    id uuid primary key default gen_random_uuid(),
    user_id text not null,
    kit_id bigint references public.mk_kits (kit_id) on delete set null,
    type text not null check (type in ('추천', '조리')),
    question text not null,
    answer text not null,
    model text not null,
    helpful boolean,
    created_at timestamptz not null default now()
);

create index if not exists mk_chats_user_idx
    on public.mk_chats (user_id, created_at desc, id desc);
create index if not exists mk_chats_cook_history_idx
    on public.mk_chats (user_id, kit_id, created_at desc, id desc)
    where type = '조리';
create index if not exists mk_chats_kit_idx on public.mk_chats (kit_id);

-- 3. 앱 서버가 접근하도록 테이블과 상품 ID 시퀀스의 권한을 설정
alter table public.mk_kits enable row level security;
alter table public.mk_chats enable row level security;
revoke all on public.mk_kits, public.mk_chats from anon, authenticated;
grant select, insert, update, delete on public.mk_kits, public.mk_chats to service_role;
revoke all on sequence public.mk_kits_kit_id_seq from anon, authenticated;
grant usage on sequence public.mk_kits_kit_id_seq to service_role;

commit;
