begin;

create table if not exists public.aichat (
    id uuid primary key default gen_random_uuid(),
    user_id text not null,
    question text not null,
    answer text not null,
    model text not null,
    created_at timestamptz not null default now()
);

create index if not exists aichat_user_history_idx
    on public.aichat (user_id, created_at desc, id desc);

create table if not exists public.board (
    id text primary key,
    title text not null,
    content text not null
);

create table if not exists public.item (
    id text primary key,
    name text not null,
    price integer not null check (price >= 0),
    rate numeric(5,2) not null check (rate >= 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

alter table public.aichat enable row level security;
alter table public.board enable row level security;
alter table public.item enable row level security;

revoke all on public.aichat, public.board, public.item from anon, authenticated;
grant select, insert, update, delete on public.aichat, public.board, public.item to service_role;

commit;
