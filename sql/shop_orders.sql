-- 오끼 주문(모의 결제) 표 2개 · 12-24 추가 · 기존 표는 바꾸지 않습니다.
create table if not exists public.mk_orders (
  order_id   bigint generated always as identity primary key,
  user_id    text not null,
  receiver   text not null check (char_length(receiver) between 1 and 20),
  request    text not null default '' check (char_length(request) <= 100),
  subtotal   int not null check (subtotal >= 0),
  ship_fee   int not null check (ship_fee >= 0),
  total      int not null check (total >= 0),
  status     text not null default '결제완료(모의)',
  created_at timestamptz not null default now()
);
create table if not exists public.mk_order_items (
  id       bigint generated always as identity primary key,
  order_id bigint not null references public.mk_orders(order_id) on delete cascade,
  kit_id   bigint references public.mk_kits(kit_id) on delete set null,
  name     text not null,
  price    int not null check (price >= 0),
  qty      int not null check (qty between 1 and 10)
);
create index if not exists mk_orders_user_created on public.mk_orders (user_id, created_at desc);
create index if not exists mk_order_items_order on public.mk_order_items (order_id);
alter table public.mk_orders enable row level security;
alter table public.mk_order_items enable row level security;
revoke all on public.mk_orders, public.mk_order_items from anon, authenticated;
grant select, insert, update, delete on public.mk_orders, public.mk_order_items to service_role;
grant usage, select on all sequences in schema public to service_role;
