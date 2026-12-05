# ingot-auth: the archive

A part of [the design of the auth](README.md). The activity log and the
closed sessions grow without end ([the threats of the sessions](sessions.md#threats),
[profile.3.4](profile.md#profile-3-4)): an archive keeps them in slices of
time, so that a search reads one slice and the operator deletes the old ones
or keeps them in a cold store of its own (the user, 2026-12-01).

- Status: Built, but the export (3.1), out of the library
- Packages: ingot-auth (the storage facades, the memory and MongoDB
  storages, the operations, the CLI and gRPC)
- Date: 2026-12-01
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md)
  (slots), [0005](../../adr/0005-addons-ship-contract-tests.md) and
  [0010](../../adr/0010-keep-contracts-under-testing.md) (contracts),
  [0012](../../adr/0012-design-a-feature-before-building-it.md) (this
  process), [0015](../../adr/0015-keep-an-activity-log-in-each-addon.md)
  (the activity log),
  [0017](../../adr/0017-change-an-api-by-its-consumers.md) (an API
  changed in one release)

## The concept

- **An archive** is the records of one kind kept in slices: the log of
  activities, every record of it; the closed sessions, each moved there when
  it closes. The live part stays apart: the open sessions, hot and small, a
  request finding its token among them only; the log has none, its newest
  slice is where it writes.
- **A slice** holds the records of a span of time, `since` in, `until` out,
  by the moment of each, `when` of a record, `closed_at` of a session. Its
  uid is of its start, `202612010000`. The slices never overlap; they may
  leave a gap, a time nothing was written. Its storage keeps it as it does
  best: a collection of MongoDB, `auth_activities_202612010000`, a partition
  of a table of SQL, a list in memory.
- **The registry of the slices is the truth of their bounds**, never the
  names: a storage lists the slices it keeps with their bounds, so that
  slices of a day, a week, a month, a year live side by side, and a change of
  the slicing touches none of the old ones.
- **The slices are a unit** of the tree under each archive,
  `auth.activities.slices` and `auth.sessions.slices`, as the commands follow
  the tree (ADR 0020): its list, its deletion, a domain of permissions of
  its own, so that the right to delete stands apart.
- **The slicing is a strategy** in the slot `slicing` of the storage of each
  archive, which the application picks in the class of its storage, as it
  picks the lifetime of the sessions: by the
  day, the ISO week, the month, the year, or its own. It tells the period
  that holds a moment, aligned on the calendar in UTC; a slice is cut of it
  from the end of the last one if that is later. A change of the strategy in
  the code takes the next slice: the first of the new one may be a part of
  its period. No slicing by size, nothing automatic but the calendar (the
  user, 2026-12-01).
- **The storage cuts the slices itself, before a transaction begins**, no
  job of a schedule: `AuthStorage.begin()` prepares each archive, the slice
  of now and the next one once the last ends within `AHEAD` of the facade,
  a day, so that a transaction never meets a slice cut after it began
  (MongoDB refuses a write into a collection created after the start of its
  transaction). The registry known by the process, the check reads nothing;
  a slice missing, the registry read again, another process may have cut
  it, then cut: a node of any age, after a pause of any length, cuts before
  its transaction, the DDL in its request once a period at most. Two
  processes cutting the same slice at once: the second takes the first's. A
  write out of a transaction cuts its slice if it has to (the user,
  2026-12-02: the slicing of the unit moved to the storage, the first build
  meeting the conflict of MongoDB on every first transaction).
- **A search reads one slice**, the newest first; the next slice the caller
  asks, so that the cost of a call is bounded, and the depth is paid by who
  needs it: "no live sessions; search in the archive of November? further?"
  A query is data, a dataclass, that each storage turns into its own, a
  filter of MongoDB, a `WHERE` of SQL; the slice listed first is the newest
  that began, not one cut ahead. A search of the history may read a replica,
  a few seconds behind: the storage marks it so, its contrib decides, a
  secondary of MongoDB; never the reads of a caller, which a replica behind
  would cache stale again after it was forgotten.
- **A region keeps its own archive**, should the data of the profiles live in
  regions one day (an ADR of the ecosystem to come): its database, its
  registry of slices, nothing in the API; a search over every region is a
  report, off the masters.
- **What to do with the history is the operator's**: it exports a slice by
  the tools of its storage, the listing telling where it is, to a cold store
  of its own, a glacier, or not at all; then deletes it. The library has the
  operation and the command to delete, no schedule (the user, 2026-12-01). The
  oldest slice alone, and ended, so that the archive has one start; recorded
  in the log; granted by no group of the core, an auditor never erasing the
  trace it reads.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Ahead: cut ahead
    [*] --> Current: cut before a transaction, after a pause
    Ahead --> Current: its since passes
    Current --> Ended: its until passes
    Ended --> Ended: exported by the operator
    Ended --> [*]: deleted, the oldest
```

## Stories

### 1. The slices

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="archive-1-1"></a>1.1 | application | **I pick how the log and the closed sessions are sliced: by the day, the week, the month, the year, or my own way; a change of it takes the next slice.**<br>• The slot `slicing` of the storage of the archive, `BaseAuthSlicing`, its hooks the start of the period of a moment and its end: `AuthDailySlicing`, `AuthWeeklySlicing` (ISO, from Monday), `AuthMonthlySlicing`, `AuthYearlySlicing`. No default: `slicing = Slot(AuthMonthlySlicing)` of a class of `AuthMongoDbActivitiesStorage`.<br>• Given monthly slices, December and January cut, when the code moves to daily on the 15th of January, then January stays a month, the 1st of February is a day; when it moves on to weekly on the 3rd, the rest of the week from the 3rd is one slice, the next a whole week. | — | Implemented | unit |
| <a id="archive-1-2"></a>1.2 | author of a storage | **I keep a slice as my storage does best; the core tells me which slice a record goes to and when to cut one.**<br>• The facade of an archive, `BaseAuthArchiveStorage[RecordType, QueryType]`, final: `prepare()`, which `begin()` calls, `get_slices()`, `append()`, `find()`, `delete()`; the hooks of a storage: `_get_slices()` of the registry, kept or read again, `_count()`, `_add_slice()` never in the transaction of the caller and taking one cut meanwhile, `_append()`, `_find()` of a typed query, `_delete()`.<br>• The contract tests of an archive, run by every storage.<br>• MongoDB: a collection a slice, its indexes; the registry a collection, `auth_slices`, a unique index over the archive and `since`; `count` by `estimated_document_count()`, for a listing alone. | 1.1 | Implemented | unit |
| <a id="archive-1-3"></a>1.3 | operator | **I list the slices of the log or of the closed sessions, the newest first: their bounds, how many records, where the storage keeps each.**<br>• `op_list` of `auth.activities.slices` and of `auth.sessions.slices`, by their flag `CAN_LIST`, granted by `auth.activities.grp_auditors` and `auth.sessions.grp_admins`; `auth activities slices list`, `auth sessions slices list`; gRPC `ListSlices` of a service of each, `ingot_auth.api.activities.slices.v1`, `ingot_auth.api.sessions.slices.v1`.<br>• No `create`: the storage alone cuts them ([1.2](#archive-1-2)). | 1.2 | Implemented | `test_operator` |

### 2. The search

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="archive-2-1"></a>2.1 | operator | **I search the open sessions of a profile, the live ones.**<br>• `op_list` of `auth.sessions` reads the hot sessions alone: `auth sessions list <uid>`, its `--closed` gone ([2.2](#archive-2-2)). | — | Implemented | `test_operator` |
| <a id="archive-2-2"></a>2.2 | operator | **I search the closed sessions in one slice, of a profile or of all, the latest closed first; then the next slice, older, if I ask.**<br>• A session closing is moved from the hot ones into the slice of its `closed_at`, in the transaction of its closing, `AuthSessionsStorage.close()` by the hook `_take()` of the backend: a sign-out, a revocation, a sweep a page at a time; out of a transaction, the slice of its `closed_at` prepared first.<br>• `op_list_closed`, `AuthListClosedSessionsParameters(slice_uid=..., profile_uid=..., limit=...)`, the newest slice that began if none; `auth sessions list-closed [<uid>] --slice 202611010000`, a command of its own, as a command of ingots runs one operation; gRPC `ListClosedSessions`. A slice of nothing, `SLICE_NOT_FOUND`.<br>• It replaces the record of the sign-ins of [sessions.3.5](sessions.md#sessions-3-5), read slice by slice. | 1.3 | Implemented | `test_operator` |
| <a id="archive-2-3"></a>2.3 | operator | **I search the log in one slice, the newest first, by its filters as now; then the next slice, older, if I ask.**<br>• `AuthListActivitiesParameters` takes `slice_uid`, the newest that began if none; `since` and `until` filter within it; `auth activities list --slice …`. A breaking change of [activity.1.3](activity.md#activity-1-3), which read the whole log ([ADR 0017](../../adr/0017-change-an-api-by-its-consumers.md)). A slice of nothing, `SLICE_NOT_FOUND`. | 1.3 | Implemented | `test_operator` |

### 3. The history

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="archive-3-1"></a>3.1 | operator | **I export a slice to a cold store of mine by the tools of my storage, where the listing tells it is.**<br>• Out of the library: `location` of a slice, the collection of MongoDB, for `mongoexport`, `mongodump`. | 1.3 | Draft | — |
| <a id="archive-3-2"></a>3.2 | operator | **I delete the oldest slice of the log or of the closed sessions, once it ended; the log tells who deleted what.**<br>• `op_delete` of the unit of slices, `AuthDeleteSliceParameters(slice_uid=...)`, its flag `CAN_DELETE`, granted by no group of the core: root on the command line, `auth activities slices delete 202612010000`, or a group of the application; gives the slice deleted, its bounds and count.<br>• Refused, `SLICE_NOT_DELETABLE`: a slice not the oldest, or not ended.<br>• A record `delete` of the unit of slices, the uid of the slice, its bounds and count in the context, `AuthSliceDeleted`.<br>• gRPC `DeleteSlice` of each service `Slices`, `FAILED_PRECONDITION` for `SLICE_NOT_DELETABLE`; the storage drops the entry of the registry first, then the collection, so that no listing tells a slice whose records are gone. | 3.1 | Implemented | `test_operator` |

## Flows

A transaction, its slices cut before it begins:

```mermaid
sequenceDiagram
    participant Operation
    participant Storage as AuthStorage
    participant Archive as Archive facade
    participant Backend
    Operation->>Storage: transaction()
    Storage->>Archive: prepare(now)
    Archive->>Archive: the slice of now, from the registry kept
    alt none kept, or the last ends within AHEAD
        Archive->>Backend: the registry read again
        Archive->>Backend: _add_slice, no transaction, taken if cut meanwhile
    end
    Storage->>Backend: _begin()
    Operation->>Archive: append(when, record)
    Archive->>Backend: _append(slice, record), in the transaction
```

An operator searching the history, slice by slice:

```mermaid
sequenceDiagram
    participant Operator
    participant Sessions as auth.sessions
    participant Slices as auth.sessions.slices
    Operator->>Sessions: op_list(alice)
    Sessions-->>Operator: none open
    Operator->>Slices: op_list()
    Slices-->>Operator: 20261228, 20261221, ...
    Operator->>Sessions: op_list_closed(20261228, alice)
    Sessions-->>Operator: s1 closed revoked
    Operator->>Sessions: op_list_closed(20261221, alice), further
    Sessions-->>Operator: none
```

## API sketch

The application picks the slicing of each archive, in its storage:

```python
class AppActivitiesStorage(AuthMongoDbActivitiesStorage):
    slicing = Slot(AuthMonthlySlicing)


class AppClosedSessionsStorage(AuthMongoDbClosedSessionsStorage):
    slicing = Slot(AuthWeeklySlicing)


class AppSessionsStorage(AuthMongoDbSessionsStorage):
    closed = Slot(AppClosedSessionsStorage)


class AppStorage(AuthMongoDbStorage):
    sessions = Slot(AppSessionsStorage)
    activities = Slot(AppActivitiesStorage)
```

A storage keeps the slices, the facade cutting them:

```python
class AuthMongoDbActivitiesStorage(
    BaseAuthArchiveStorage[AuthActivityRecord, AuthActivityQuery]
):
    async def _add_slice(self, uid, since, until): ...  # a collection, no session
    async def _append(self, kept, record): ...  # in the session of the caller
    async def _find(self, kept, query): ...  # its filter, sorted, limited
    async def _delete(self, kept): ...  # drop the collection, then its entry
```

The operator:

```console
$ python -m app auth sessions list alice
$ python -m app auth sessions slices list
202612280000	2026-12-28T00:00:00+00:00	2027-01-04T00:00:00+00:00	1	auth_sessions_closed_202612280000
$ python -m app auth sessions list-closed alice --slice 202612280000
s1	alice	2026-12-30T00:00:00+00:00	2026-12-31T12:00:00+00:00	revoked
$ python -m app auth activities slices delete 202612010000
202612010000	2026-12-01T00:00:00+00:00	2027-01-01T00:00:00+00:00	1
```

The prototype [archive](archive/) runs it, the slicing in a unit as the
design had it before the build moved it to the storage: the slices cut on
the start and ahead, a record and a closed session each in its slice, the search slice by
slice, a change of the slicing, the deletion of the oldest, refused to an
auditor and to a slice not ended or not the oldest; mypy refuses a uid not a
string, a slice changed, the query of another archive.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Repudiation | An auditor, or one who stole its session, erases the trace of a change. | `CAN_DELETE` of `auth.activities.slices`, of no group of the core, never of the auditors; the oldest slice alone, ended; the deletion recorded in the log. |
| Information disclosure | A cold copy leaks the log or the sign-ins. | Out of the library: the export is the operator's, with its storage's own protection; the log keeps no secret ([activity](activity.md#threats)). |
| Denial of service | A search reads the whole history. | One slice a call; the next asked by the caller. |
| Denial of service | The hot sessions grow with the history. | The closed ones moved out on closing: the hot collection is as large as the open sessions. |

## Pre-mortem

- *A transaction failed on a slice cut under it.* Cut before it begins, by
  the storage, whatever the age of the node or the pause.
- *A slice is too large or too small.* The slicing changed in the code,
  from the next slice; the old ones as they were.
- *Processes of skewed clocks cut slices of their own.* The registry is
  one, its `since` unique; a slice starts no earlier than the last one ends.
- *An admin UI deletes the history by mistake.* Its group never has
  `CAN_DELETE` unless the application grants it; the oldest alone.

## Alternatives

- **A TTL index**, the records expiring: no export first, a delete one by
  one, heavy on large logs; and the history gone for all, where the operator
  decides (the user, 2026-12-01).
- **A time series collection of MongoDB**: no write in a transaction of
  several documents, where the log is written with its change (ADR 0015).
- **Slices by their names**, the period computed from the name of a
  collection: a change of the slicing loses the old ones.
- **A job of a schedule in the library**: what to do with the history is
  the operator's (the user, 2026-12-01).
- **One collection, an index on the time**, a sweep deleting: the same cost
  as a TTL, a search of the whole history in one call.

## Open questions

1. <a id="archive-q1"></a>A page within a slice: `until`, the moment of the
   last record found, may cut between records of the same moment; a cursor
   of the moment and the uid?
2. <a id="archive-q2"></a>The bounds in the time zone of the operator, a day
   of Minsk, rather than UTC?
3. <a id="archive-q3"></a>The records of the sign-ups
   ([profile.3.4](profile.md#profile-3-4)): an archive too, or kept with the
   profile?
4. <a id="archive-q4"></a>The search of the closed sessions by the moment
   they opened, not closed: a session of a month lies in the slice of its
   closing.

## Slices

1. The archive of the log: the facade, the strategies, the storages in
   memory and in MongoDB, their contract; `ListSlices`, `ListActivities` by
   a slice, their commands; the game reading a slice. Built by
   ingot-auth#125.
2. The archive of the closed sessions: the hot ones apart, the move on
   closing, `ListClosedSessions`, the commands. Built by ingot-auth#126.
3. The deletion: `op_delete` of both units of slices, its commands, its
   record. Built by ingot-auth#127.
