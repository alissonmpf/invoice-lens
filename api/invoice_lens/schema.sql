create table if not exists invoices (
  key             char(44) primary key,
  number          integer not null,
  series          integer not null,
  issued_on       date not null,
  supplier_tax_id text not null,
  supplier_name   text not null,
  products        numeric(15, 2) not null,
  discount        numeric(15, 2) not null,
  freight         numeric(15, 2) not null,
  other           numeric(15, 2) not null,
  icms            numeric(15, 2) not null,
  icms_st         numeric(15, 2) not null,
  ipi             numeric(15, 2) not null,
  pis             numeric(15, 2) not null,
  cofins          numeric(15, 2) not null,
  ibs             numeric(15, 2) not null,
  cbs             numeric(15, 2) not null,
  total           numeric(15, 2) not null,
  issues          jsonb not null,
  imported_at     timestamptz not null default now()
);
create index if not exists invoices_issued_on on invoices (issued_on);

create table if not exists items (
  key         char(44) not null references invoices on delete cascade,
  line        integer not null,
  code        text not null,
  description text not null,
  ncm         text not null,
  cfop        text not null,
  unit        text not null,
  quantity    numeric not null,
  unit_price  numeric not null,
  total       numeric(15, 2) not null,
  discount    numeric(15, 2) not null,
  in_total    boolean not null,
  icms        numeric(15, 2) not null,
  ipi         numeric(15, 2) not null,
  pis         numeric(15, 2) not null,
  cofins      numeric(15, 2) not null,
  ibs         numeric(15, 2) not null,
  cbs         numeric(15, 2) not null,
  primary key (key, line)
);

-- One category per product, not per line: a product bought every month is classified once, and
-- correcting it corrects every invoice it appears on.
create table if not exists labels (
  description text not null,
  ncm         text not null,
  category    text not null,
  source      text not null check (source in ('rule', 'ai', 'user')),
  primary key (description, ncm)
);
