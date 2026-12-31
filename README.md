# ingots-libs

![Ingots logo](https://raw.githubusercontent.com/ak-ingots/logo-gen/main/final-pyramid@256.png)

Meta repository of the Ingots ecosystem: the catalogue of packages, the
principles they share, and commands over all of them. Package repositories
are cloned next to this file and stay independent: this repository ignores
them, their changes never show up here.

```
ingots-libs/          # this repository
├── repos.txt         # ecosystem repositories, dependencies first
├── Makefile          # clone / pull / status / check / prs / ci / dep-*
├── scripts/          # the routine: pr / ci / merged / release / tag
├── perf/             # the runner of the load of the stands of the addons
├── hooks/            # git hooks of every repository, set by `make hooks`
├── llms.txt          # entry point for AI agents
├── docs/adr/         # ecosystem-wide architecture decisions
├── logo-gen/         # independent repositories, cloned by `make clone`
└── ingots/
```

Ecosystem-wide decisions are recorded in [docs/adr](docs/adr/README.md).

## Catalogue

| Repository | Distributions | Depends on | Status |
|---|---|---|---|
| [logo-gen](https://github.com/ak-ingots/logo-gen) | — (tool, not published) | — | done: the ecosystem logo |
| [ingots](https://github.com/ak-ingots/ingots) | [`ingots`](https://pypi.org/project/ingots/) 0.43.0 | — | alpha: the PUER core, each entity knowing its place, its parents and its full name, the runner, the components, the operations, their permissions bound by the slots of their units, and their groups run all or each, the events, published after the commit of the transaction holding them, the settings, the logging and the command line of `ingots.defaults`, a domain of its own, completed by bash, the project of a test case as a fixture of `ingots.testing`, a project of scenarios run by its command `testing run`, the load of a project, a scenario its project, in `ingots.perf`, and the domain `ingots` of py-bootstrap, the generators of the parts of an application and of a whole addon |
| [ingot-settings](https://github.com/ak-ingots/ingot-settings) | [`ingot-settings`](https://pypi.org/project/ingot-settings/) 0.13.0 | `ingots` | pre-alpha: YAML files; next, loaders for cloud secret managers |
| [ingot-grpcio](https://github.com/ak-ingots/ingot-grpcio) | [`ingot-grpcio`](https://pypi.org/project/ingot-grpcio/) 0.24.0 | `ingots` | pre-alpha: the servers, the servicers running operations for their callers, the clients, the errors and the export of the services of grpcio; the duration of the calls told to OpenTelemetry, the extra `otel`; its cost under the load against grpcio alone, in `perf/echo`; the bootstraps `contract`, `servicer`, `error-policy` and `project` of py-bootstrap |
| [ingot-pymongo](https://github.com/ak-ingots/ingot-pymongo) | [`ingot-pymongo`](https://pypi.org/project/ingot-pymongo/) 0.23.0 | `ingots` | pre-alpha: the clients of MongoDB servers, as components, on PyMongo |
| [ingot-redis](https://github.com/ak-ingots/ingot-redis) | [`ingot-redis`](https://pypi.org/project/ingot-redis/) 0.11.0 | `ingots` | pre-alpha: the clients of Redis servers, as components, on redis-py |
| [ingot-mail](https://github.com/ak-ingots/ingot-mail) | [`ingot-mail`](https://pypi.org/project/ingot-mail/) 0.11.0 | `ingots` | pre-alpha, for the mail of applications: the mail of plain text with its headers, the mailer, its contract, the mailer in memory and the mailer of SMTP on aiosmtplib, STARTTLS by default; next, a mail of HTML, copies, attachments |
| [ingot-sql](https://github.com/ak-ingots/ingot-sql) | [`ingot-sql`](https://pypi.org/project/ingot-sql/) 0.18.0 | `ingots` | pre-alpha, for SQL databases, not an ORM: [the databases](docs/design/sql-databases/README.md), a backend picked once as `sql.databases.default`, its pool; transactions committed or rolled back on an error or a cancellation; never rows lost in silence; [statements](docs/design/sql-layer/README.md) of a text made once and bound to the values of each call, typed, `SqliteStatement[str, int]`; the rows streamed by `fetch_all`, `fetch_one`; the errors of any backend by kind, integrity, transient; SQLite on aiosqlite in its contrib; the contract of a backend; next, the builders of the typical statements and tables |
| [ingot-mysql](https://github.com/ak-ingots/ingot-mysql) | [`ingot-mysql`](https://pypi.org/project/ingot-mysql/) 0.11.0 | `ingots`, `ingot-sql` | pre-alpha: the database of MySQL on mysql-connector-python, the backend of ingot-sql, its contract passed against MySQL 8.4 |
| [ingot-postgresql](https://github.com/ak-ingots/ingot-postgresql) | [`ingot-postgresql`](https://pypi.org/project/ingot-postgresql/) 0.7.0 | `ingots`, `ingot-sql` | pre-alpha: the database of PostgreSQL on psycopg 3, the backend of ingot-sql, its contract passed against PostgreSQL 17 |
| [ingot-starlette](https://github.com/ak-ingots/ingot-starlette) | [`ingot-starlette`](https://pypi.org/project/ingot-starlette/) 0.11.0 | `ingots` | pre-alpha: the project inside the application of Starlette, configured by its lifespan; its subtrees, each with its middleware and errors: the API of JSON alone (406, 415), the WebSockets, a resource of a state for each connection, its caller told at the handshake, its origin checked, and the pages of HTML; the endpoints in slots, a tree of routes, beside what is written the Starlette way, the policies of the errors shared, a renderer of each subtree, problems of RFC 9457; the services of protobuf over HTTP, their methods transcoded to JSON by their annotations `google.api.http`, no grpcio, the extra `protobuf`; the duration of the requests told to OpenTelemetry, the extra `otel`; its cost under the load against Starlette alone, in `perf/demo`; the bootstraps `endpoint`, `error-policy` and `project` of py-bootstrap; next, the web transport of ingot-auth |
| [ingot-otel](https://github.com/ak-ingots/ingot-otel) | [`ingot-otel`](https://pypi.org/project/ingot-otel/) 0.2.0 | `ingots` | pre-alpha: [OpenTelemetry](docs/design/otel/README.md), each run of an operation measured and traced with no change of its addon, its outcome told, the id of its trace in the log records; the attributes of an operation of its own, of few values, checked by mypy; the metrics of a unit, `mt_*`, counters and histograms declared by slots, their buckets by configs; the exporters of OTLP as extras; next, `/metrics` for Prometheus |
| [ingot-auth](https://github.com/ak-ingots/ingot-auth) | [`ingot-auth`](https://pypi.org/project/ingot-auth/) 0.18.0 | `ingots`, `ingot-mail` | pre-alpha, for the sign-up, the sign-in and the sessions of the users of an application: the sign-up and the sign-in by methods in steps, a nickname and a password, hashed by scrypt or PBKDF2 and hashed again on a sign-in by another default, an email and a code sent in the background by the mailer of ingot-mail; the policies, the length of a password of OWASP by default, a leaked one refused by Pwned Passwords, the sessions, fixed or sliding, listed and revoked by their users, the place of each derived from its IP, the record of the sign-ins, the sign-out, the change of a password, the other sessions closed, every session of a profile revoked by an operator, the expired ones swept, the limit of the open sessions of a profile, evicting or refusing, the groups of the users in the units of their domains, the attributes as code, units in slots: of a profile, the name to show of the catalogue, its values in its document, and of the context of a flow, the device, the locale, the IP, kept as the user consented, the event of each step of a flow; the profile of the caller and its hash in every reply, the metadata, the activity log of every change of state, read by the auditors; the step-up of a protected operation, RFC 9470, the password and a PIN its kinds; the log and the closed sessions kept in slices of time, the oldest deleted by an operator; the region of the process in every token, a transaction of one owner, ADR 0021; the storage in memory and in MongoDB, the cache in memory and in Redis; its API in `ingot_auth.api`, served over gRPC and over HTTP and JSON on ingot-starlette, no grpcio; the method of a sign-in told to OpenTelemetry, the extra `otel`; the bootstraps `web` and `game` of py-bootstrap; the extras `game` and `web` of those stacks, run as the backend of a game and a site by their scenarios in `examples/`, the game loaded at the cut of a release in `perf/game`; [documented](https://ingots.readthedocs.io/projects/ingot-auth/); next, the sign-up in two steps of ADR 0021 and the second factors |
| [ingot-admin](https://github.com/ak-ingots/ingot-admin) | [`ingot-admin`](https://pypi.org/project/ingot-admin/) 0.1.0 | `ingots` | pre-alpha, the backend of an admin for the domains of an application: the skeleton, the project with its settings and logging; next, the domains of the admin and their generic API over gRPC and HTTP |

A new package: create the repository in
[ak-ingots](https://github.com/ak-ingots), add it to `repos.txt` (after its
dependencies), to this table and to `llms.txt`. An addon is named
`ingot-<name>`, in the singular: one ingot, an extension of the `ingots`
framework, not a framework of its own. The name is what the code of its
user is written against: a library the addon integrates, whose API the
user writes to (`ingot-grpcio`, `ingot-pymongo`), or the domain of an
abstraction of the addon's own (`ingot-settings`, `ingot-mail`). A name
already on the package indexes continues above its last version there,
as a version is published only once.

## Ideas

Packages not started yet, kept here until they get a repository. None at the
moment: `ingot-settings`, the first idea, has its repository.

## Working with the ecosystem

```sh
git clone https://github.com/ak-ingots/ingots-libs.git
cd ingots-libs
make clone      # missing repositories, via gh
make check      # lint + test everywhere, with the Buf CLI the ecosystem pins
make status     # what is changed or unpushed, across all repositories
```

Commits, pushes and releases are done in each repository separately.
