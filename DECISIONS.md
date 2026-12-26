# Decisions

Significant decisions in this project, newest last. Each entry records the situation,
the options considered, who decided, and why.

## 2026-12-09: Multi-tenant RAG platform design

**Context:** The earlier version answered guest messages for a single fictional company.
The goal is a portfolio project that shows measured retrieval quality and proper security,
testing and tenant isolation.

**Options:** The options for each part of the system (data generation, database and search,
presentation, language, models, vector index, scalability test) are listed in the design.

**Decision:** The owner approved the design in
[`docs/superpowers/specs/2026-12-09-rag-alusta-design.md`](docs/superpowers/specs/2026-12-09-rag-alusta-design.md)
(section "Toteutustavat ja valinnat" holds the decision table). It was extended on 2026-12-11
(ablation study, per-stage latency, three-level automatic answering) and on 2026-12-16
(vector index comparison and scalability test).

**Rationale:** See the decision table in the design.

**Consequences:** The work is split into 8 phases. Each phase gets its own implementation plan
in `docs/superpowers/plans/` before it is built.

## 2026-12-16: Database access with psycopg and plain SQL, own migration runner

**Context:** The application needs PostgreSQL access, schema migrations and row-level security.

**Options:**
a) psycopg 3 with plain SQL, migrations as numbered SQL files run by a small own runner
b) SQLAlchemy Core with Alembic migrations
c) SQLAlchemy ORM with Alembic migrations

**Decision:** a, decided by the owner.

**Rationale:** The schema has only a few tables. Row-level security policies and the
vector and full-text search queries are SQL in any case, so an abstraction layer would add
little. With plain SQL every query is visible and can be explained line by line.

**Consequences:** The migration runner is our own code and needs its own tests (failed
migration rolls back, running twice or concurrently is safe). Queries are written by hand,
always with parameters, never with string formatting.

## 2026-12-16: Legacy single-tenant code removed, preserved as tag legacy-v0

**Context:** The old single-tenant version (`avustaja/`) does not fit the new design, and
it was written almost entirely by an AI assistant. The owner wanted a controlled restart.

**Options:**
a) remove the old code and preserve the last version as a git tag
b) move the old code to a `legacy/` folder
c) keep the old and new code side by side

**Decision:** a, decided by the owner. The last old version is commit `359335e`, tagged
`legacy-v0`.

**Rationale:** The repository then contains only code that belongs to the new design, and
the old version stays available in git history.

**Consequences:** Ideas taken from the old version (alert keywords, source citation checks,
the evaluation base, the `LLMUnavailable` error pattern, atomic status transitions, protocols
and fakes in tests) are rewritten in the new structure when their phase comes.

## 2026-12-16: Embedding model bge-m3

**Context:** Retrieval needs a local multilingual embedding model that works well in Finnish.

**Options:** Four models were measured with the old version's knowledge base
(80 questions, 73 of which have a correct source in the knowledge base):

| Model | hit@1 | hit@4 | MRR |
|---|---|---|---|
| multilingual-e5-small | 64.4 % | 84.9 % | 0.736 |
| multilingual-e5-base | 74.0 % | 90.4 % | 0.823 |
| multilingual-e5-large | 87.7 % | 95.9 % | 0.922 |
| **BAAI/bge-m3** | **89.0 %** | **98.6 %** | **0.931** |

**Decision:** BAAI/bge-m3, approved by the owner as part of the design.

**Rationale:** Best on all three metrics. It is free and runs locally.

**Consequences:** The measurement used the old knowledge base (tag `legacy-v0`), not the
new data set, so it is re-checked in phase 3. The model is slow on CPU, which matters for
latency (phase 6). Score thresholds are model-specific and must be recalibrated if the model
changes.

## 2026-12-16: Vector index HNSW, compared against brute force and IVFFlat

**Context:** pgvector can search without an index (exact brute force) or with an approximate
index (HNSW or IVFFlat).

**Options:** a) no index, b) HNSW, c) IVFFlat (see the design's decision table).

**Decision:** b is used; a and c are compared against it. Decided by the owner.

**Rationale:** HNSW demonstrates how the search would scale. IVFFlat is compared for learning.
With this project's data size brute force may well be better, which is why the comparison
and a scalability test with synthetic data are part of phase 6.

**Consequences:** The comparison measures latency, recall against brute force, hit@5 and the
effect of tenant filtering. The conclusion goes into the README.

## 2026-12-16: Tenant isolation with Postgres RLS

**Context:** Several companies share one database. A bug in application code (a missing
`WHERE company_id = ...`) must not show one company's data to another.

**Options:** The design chose PostgreSQL row-level security (RLS) over filtering in
application code only (see the design's decision table).

**Decision:** Decided by the owner in the design; the details below were decided in the
phase 1 plan.

- Three roles. Migrations connect as the superuser, but create every table, view and
  function as `guest_rag_owner` (`SET LOCAL ROLE guest_rag_owner` at the top of the
  migration). The application connects as `app_user`, which owns nothing. Neither role is a
  superuser or can bypass RLS.
- Every table with a `company_id` column, and `companies` itself, has RLS enabled and
  forced. `FORCE` applies the policies to the table owner too. This only works because the
  owner is not a superuser: superusers always bypass RLS. The first version let the
  superuser own the tables; a review on 2026-12-17 showed that `FORCE` then did nothing and
  that a view owned by the superuser showed every company's rows to `app_user`.
- The current company is set per transaction with `set_config('app.company_id', id, true)`
  (the same as `SET LOCAL`) in `tenant_transaction()`. It ends with the transaction, so a
  reused connection cannot carry it over. Opening a tenant transaction inside another
  transaction is refused, because the setting would then last until the outer one ends.
- The policies use `NULLIF(current_setting('app.company_id', true), '')::bigint`. After a
  transaction that set the value ends, Postgres returns `''` instead of NULL; without NULLIF
  the cast would fail. With it, a query without a company returns no rows and an insert
  is rejected.
- Least privilege (migration 003): `app_user` may only read `companies`, and no role but
  `app_user` may connect to the database or create temporary tables in it (PostgreSQL
  grants both to every role by default).
- Guard tests fail if a tenant table lacks forced RLS or a policy that compares with
  `app.company_id`, or if a tenant table, view or `SECURITY DEFINER` function is owned by a
  role that bypasses RLS.

**Rationale:** The database enforces isolation even when application code forgets a filter.
Per-transaction settings fit connection pooling, where one connection serves many requests.

**Consequences:** Every migration that creates objects starts with
`SET LOCAL ROLE guest_rag_owner`, and every new tenant table needs `ENABLE` and
`FORCE ROW LEVEL SECURITY` and a policy (the guard tests check both).
RLS protects against application code that forgets a filter. It does not protect against
SQL injection: code running as `app_user` could change `app.company_id` itself. The first
line of defence is that all queries are parameterised, which the type checker enforces.
Shared tables leak global counts: ids come from shared sequences, and planner statistics
show total row counts. Avoiding that would need random ids (UUID) or a database per
company; it is accepted as a known limitation. All tenant queries must run inside
`tenant_transaction()`. The `app_user` password is set by the migration command from
`APP_DB_PASSWORD`, because a SQL file cannot read environment variables.

## 2026-12-26: Claude Sonnet 5.5 writes the data set

**Context:** A language model writes 63 Finnish texts once from the YAML data. A trial wrote the
same 6 texts with two models, at most three attempts each.

**Options:**

| | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|
| Accepted by the fact check | 4 of 6 | 5 of 6 |
| Accepted on the first attempt | 0 of 6 | 0 of 6 |
| Cost of the trial | $0.03 | $0.32 |
| Estimate for 63 texts | $0.35 | $3.40 |

**Decision:** Sonnet 5.5, chosen by the owner after the trial.

**Rationale:** Its Finnish was more natural. Haiku invented details that the check cannot see, such
as advice to book a sauna slot. The difference in cost is about $3, paid once. Haiku 5.5 is the
default model for answering, and results could look too good if the same model wrote the data and
answered from it.

**Consequences:** The trial is small, and the acceptance counts are not a fair comparison: the fact
check also rejected correct wordings, which was fixed afterwards. Sonnet made mistakes too
("take the dishes away" instead of washing them), so a person still reads a sample. Sonnet 5.5 is
also the comparison model for answering, so its results there must be read with the same caution.

**Result of the full run (2026-12-26):** 63 of 63 texts accepted, 46 of them on the first attempt.
Reading them all showed mistakes that the check had missed, and six texts were written again. One
of them said the opposite of the data (scented detergent instead of fragrance-free). The cause was
the prompt, which explained only the value `false` of that field; it now explains both, and the
check rejects texts that claim both. In total 91 calls and $1.05.

## 2026-12-26: Structured data first, texts from it

**Context:** The project needs Finnish texts to search, and correct answers to measure against.

**Options:** The design chose structured data that a model turns into texts over letting a model
invent the texts freely (see the design's decision table).

**Decision:** Decided by the owner in the design; the details were decided in the phase 2 plan.

- The YAML files are the source of truth. A property's rule for a topic replaces the company's
  whole rule for that topic; single fields are not merged.
- A property's text has only its own details and exceptions, and the company's text the common
  rules. The search must therefore find the right one of the two.
- Texts are checked by code, not by another model, so the result is the same on every run and CI
  can repeat it for free.

**Rationale:** The correct answer to a test question can be read from the YAML instead of being
judged by a person or a model.

**Consequences:** The check is strict about wording and still misses some mistakes (see the known
limitations in the README), so a person reads a sample. Changing the YAML means paying for new
texts.
