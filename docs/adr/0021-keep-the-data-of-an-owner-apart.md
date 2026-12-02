# 0021. Keep the data of an owner apart, ready for regions

- Status: Proposed
- Domains: design, storage
- Date: 2026-12-01
- Deciders: Aliaksandr Karotki
- Supersedes / Superseded by: —

> In the context of **addons keeping their data in one database, a master
> and its replicas**, facing **a move one day to the data of each owner in a
> region of its own, or in shards, which the identifiers, the bounds of the
> transactions and the access to the storage make costly to do late**, we
> decided for **a few rules kept from the start: the data of an owner or
> global, a transaction of one owner, the region in the token and at the
> gateway alone**, and against **waiting for the need, and a distributed
> database now**, to achieve **a move that is mostly one of the
> infrastructure**, accepting **a little more ceremony: the owner told to
> a transaction, the operations across owners in steps**.

## Context

The addons keep their data in one database each, MongoDB for ingot-auth,
by their storages, a facade of the core and a backend of a contrib. One day
an application may need the data of its users near them, in a jurisdiction,
or a region failing over; or a database too large for one master. Building
for regions now is premature; but the identifiers, the bounds of the
transactions, the access to the database cost much to change once data and
consumers exist. A draft of the user (2026-10-11, out of this repository)
listed the cheap rules that keep the move open; this record takes them for
the ecosystem, while no consumer is out of it (0017).

The model kept in mind, not built: each **owner** of data, a user, an
organization, has a **home region**; its data is written only to the
master of that region, so that no write conflicts across regions; a
request reaching another region is proxied whole to the home one by a
gateway: the boundary between the regions is the API, never a connection to
a database.

## Decision drivers

- The rules cost next to nothing now, in the code and in the reviews.
- The standards of the auth stay first: identifiers that tell nothing.
- The code of the operations does not change when the storage moves.
- What can be checked is checked by the contract tests, not by reading.

## Considered options

1. Nothing until a region is needed.
2. A distributed database now, CockroachDB, YugabyteDB, sharded MongoDB.
3. Cheap rules now, the move left to the infrastructure.

## Decision

Option 3:

- **Identifiers made by the code**, without a sequence of the database nor
  a coordination: random, 128 bits, as the uids are. Not ordered by time,
  as UUIDv7 would be: an identifier a client sees tells nothing, not even
  when a profile signed up; a storage may add a key of its own inside.
- **The data of an owner, or global**: each storage of an addon is one or
  the other, told in its documentation. The data of an owner is keyed by the
  uid of its owner, each record holding it, its children too; global is what
  belongs to no owner: the registries, the uniqueness of an identifier, an
  email, a nickname, and one day the catalog of the owners and their
  regions. An addon names its owner: the profile for ingot-auth. An addon
  of the infrastructure, a queue, a mailer, a cache, has no owner: its data
  is of the region of its process, a job enqueued where its request runs,
  the home region of its owner.
- **A storage a process, its region of the deployment**: a slot, as now,
  never a function of a region; the configs of the environment connect a
  process to the databases of its region and to the global one. The code
  chooses no region.
- **A transaction of one owner, or of the global data**:
  `storage.transaction(owner=uid)`, or global; nothing it chooses now, the
  database is one; a backend picks the database by it one day, and the
  memory storage of the contract tests refuses a write of another owner in
  it, as the row level security of SQL would.
- **Across owners, or an owner and the global data, in steps**: an
  operation that needs both runs a step in each, each idempotent, never one
  transaction: a sign-up reserves the identifier, global, then creates the
  profile, its owner. Where the code runs both in one transaction today, it
  is a debt named in the design of the addon.
- **The activity log is of the owner of the entity changed** (0015): its
  record is written in the transaction of the change, in the database of
  that owner, the global data in the global one; no field of the owner in
  it, the transaction tells. Written with its change, it is the outbox of
  the change.
- **The region in the token and at the gateway alone**: the home region of
  the profile opens its session and writes itself into the token,
  `<version>.<region>.<secret>`, the only region now; a client keeps the
  token as it is, as before. The gateway routes a request by the region of
  its token, never by a search of the databases; a region changed by a
  client finds no session there, refused as any token unknown, the secret
  the proof, the region a hint. A storage never routes across regions, nor
  does a handler by the address of a client.
- **A job over every owner takes a partition**: a sweep, the deletion of a
  slice; one partition now.
- **A read of the history and the reports may go to a replica**, marked so
  by the facade, the backend deciding; never a read whose result a cache
  keeps, which a replica behind would cache stale again after it was
  forgotten.
- **Time in UTC, the servers stateless**, configured by the environment.
- **Checked, not read**: the contract tests refuse a write of another owner
  in a transaction; the examples of the first addon taking the rules,
  ingot-auth, run a scenario of two regions (0016): two databases, a server
  each, a gateway routing by the token, so that a handler broken by the data
  apart fails there, not on the move (the user, 2026-12-02).

Not done now: regions, a master in each, a gateway, a catalog of the
regions, a replication of several masters, a distributed database. A real
trigger asks for them: users too far, a law of the place of the data, a
region failing over.

## Consequences

### Positive

- A move to regions, or to shards in a region, is mostly the infrastructure
  and the backends of the storages; the operations stay.
- The bounds of the data of an owner are the bounds of its isolation:
  checked by the contract tests, they guard the users from one another.

### Negative

- The owner told to every transaction; the global data behind facades of
  its own.
- The operations across owners in steps, idempotent, harder than one
  transaction.
- A report over every owner goes by a replica, or a store of analytics one
  day, not by the master.
- The format of the token is a contract with the layer of routing, which
  mypy does not hold: kept by a test of its format, changed by a new
  version alone, as a change without one signs every user out (the user,
  2026-12-02).

## Links

- The archive of ingot-auth, a region keeping its own:
  [docs/design/auth/archive.md](../design/auth/archive.md).
- The activity log: [0015](0015-keep-an-activity-log-in-each-addon.md).
