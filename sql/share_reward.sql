-- 오끼 고객 홍보 리워드 시험판 (12-24): 후기 공유 → 관리자 확인 → 포인트 → 다음 주문 할인
-- 원칙: 실제 돈 없음(모의 포인트), 구매한 회원만, 첫 줄 광고 표시 자동 삽입, 관리자 확인 후 지급
-- 기존 표는 mk_orders에 points_used 칸 하나만 추가합니다(기본값 0이라 기존 주문에 영향 없음). 다시 실행해도 안전합니다.
begin;

-- 1. 후기 공유: 고객이 직접 쓴 소감 + AI가 다듬은 글 + 게시 링크 + 확인 상태
create table if not exists public.mk_shares (
    id bigint generated always as identity primary key,
    user_id text not null,
    order_id bigint not null references public.mk_orders (order_id) on delete cascade,
    kit_id bigint references public.mk_kits (kit_id) on delete set null,
    channel text not null check (channel in ('instagram', 'daangn', 'blog')),
    comment text not null check (char_length(comment) between 10 and 300),
    body text not null check (char_length(body) between 1 and 3000),
    url text not null default '' check (char_length(url) <= 300),
    status text not null default '초안' check (status in ('초안', '제출', '승인', '반려')),
    points int not null default 0 check (points >= 0),
    reviewed_by text not null default '',
    created_at timestamptz not null default now(),
    reviewed_at timestamptz
);
-- 같은 주문의 같은 상품은 한 번만 포인트를 받습니다(반복 적립 방지).
create unique index if not exists mk_shares_once_uidx on public.mk_shares (order_id, kit_id) where status in ('제출', '승인');
create index if not exists mk_shares_user_idx on public.mk_shares (user_id, created_at desc);
create index if not exists mk_shares_status_idx on public.mk_shares (status, created_at desc);

-- 2. 포인트 장부: 적립(+)과 사용(-)을 한 줄씩 기록합니다. 잔액 = 합계
create table if not exists public.mk_points (
    id bigint generated always as identity primary key,
    user_id text not null,
    amount int not null check (amount <> 0),
    reason text not null check (char_length(reason) between 1 and 100),
    share_id bigint references public.mk_shares (id) on delete set null,
    order_id bigint references public.mk_orders (order_id) on delete set null,
    created_at timestamptz not null default now()
);
create index if not exists mk_points_user_idx on public.mk_points (user_id, created_at desc);

-- 3. 주문에서 쓴 포인트 (기본 0)
alter table public.mk_orders add column if not exists points_used int not null default 0 check (points_used >= 0);

-- 4. 서버(service_role)만 읽고 쓰도록 권한 설정
alter table public.mk_shares enable row level security;
alter table public.mk_points enable row level security;
revoke all on public.mk_shares, public.mk_points from anon, authenticated;
grant select, insert, update, delete on public.mk_shares, public.mk_points to service_role;
grant usage, select on all sequences in schema public to service_role;

commit;
