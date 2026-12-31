# OpenTelemetry: the operations measured, the metrics of units

- Status: Proposed
- Packages: ingots (two steps of the runner open), ingot-otel (new),
  ingot-starlette and ingot-grpcio (the durations of the transports); the
  operations of the other addons are measured with no change of theirs
- Date: 2026-12-30
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md),
  [0008](../../adr/0008-move-dependents-along-the-tree.md),
  [0012](../../adr/0012-design-a-feature-before-building-it.md),
  [0014](../../adr/0014-name-a-class-by-its-kind-or-its-role.md); it calls
  for one of its own: who depends on OpenTelemetry, and the attributes a
  metric may have

## Problem

An operator of an application of ingots sees its logs alone: neither how
often an operation runs, fails and how long it takes, nor which step of a
request is slow. The operations are the natural place to measure, but the
methods of `OperationsRunner` are final and the facade sees no operation of a
group nor a subscriber of an event; `ingot-starlette` calls the runner past
the facade. And the author of a unit has no place to declare a metric of its
domain.

## Actors

- The author of an application: joins the addon, declares its metrics,
  chooses where they go.
- The author of an addon: writes operations, measured with nothing of theirs;
  may declare metrics of its domain.
- The operator: reads dashboards, alerts, traces, then the logs.

## Stories

| # | Actor | Story |
|---|---|---|
| 1 | author of an application | I add `OTelProject` to my bases, and every operation is measured and traced, those of groups and subscribers too |
| 2 | author of an application | I declare a metric in the unit of its domain, its attributes checked by mypy |
| 3 | author of an application | I choose the readers and the exporters by overriding a hook |
| 4 | operator | a log record holds the id of its trace, so that I go from one to the other |
| 5 | operator | a refused caller and a cancelled call are told apart from a failure |
| 6 | operator | Prometheus takes the metrics from `/metrics` |
| 7 | author of an addon | my operations are measured in the application that joins `OTelProject`, my package knowing nothing of it |
| 8 | author of an operation | I tell attributes of my own, the method of a sign-in, to its span and its duration, checked by mypy |
| 9 | operator | I see how long the requests of HTTP and the calls of gRPC take, by route or method and by status |

## Rules and examples

- Rule: an operation is observed once a run, whatever runs it. The outcome
  is `ok`, `failed`, `refused` or `cancelled`.
  - Example: `checkout`, allowed, runs `pay`, refused: `pay` is `refused`,
    `checkout` is `failed`.
- Rule: the duration is of the operation, not of the check of its caller; a
  run refused, or whose check failed, takes no time, and what the checker
  logs or runs is not in the trace of the operation.
- Rule: an operation neither run nor stopped by its own check is not
  observed: when `run_all_in_group` is refused one operation, that one is
  `refused`, the others leave no trace.
- Rule: a metric has two attributes for an operation, `ingots.operation.name`,
  its place, and `ingots.operation.class`: the operations of a group share
  their place.
- Rule: `error.type` is told of a run `failed` or `refused`, not of one
  `cancelled`: a cancellation is no error.
- Rule: telemetry tells the event, the log its details. A span holds the
  type of an error, never its text nor its traceback, which may hold the
  data of a user; the id of the trace, in the log, ties them.
- Rule: an operation may tell attributes of its own, `*OTelAttrs`, to its span
  and its duration: it inherits `OTelOperation` and gives them from its
  parameters in `_get_otel_attrs`. An addon does it in its contrib, for the
  few operations that have something of few values to tell, the slot declared
  again there; `ingots.operation.class` stays that of the operation of the
  core. The hook failing is a warning, never a failure of the operation.
  `OTelOperation` is an operation itself, of its parameters and result: mypy
  refuses to run one that tells others than the operation it extends.
  - Example: `method` of a sign-in, told by the client: one out of the
    catalogue of the addon is `other`, or a client makes series at will.
  - Example: an operation of an application extending that of a contrib is
    told by its own class, as one extending that of the core.
- Rule: an attribute of a metric is of few values, a `Literal`, a `StrEnum`
  or a `bool`, checked when the class is created: a series is kept for each
  set of values. A uid goes to the span or the log. Where the author of an
  addon knows them few and no type can tell them, `OTelBounded[str]`, or of
  `int`, is the promise, seen in a review; a plain `str` stays an error.
  - Example: `http.route`, `rpc.method` and the status of a response, of the
    semantic conventions, declared by the metrics of the transports.
- Rule: `error.type` of an operation is told by the addon, and refused among
  its own attributes; a metric of a unit declares it, nobody else tells it.
- Rule: the class of the attributes of a metric is named `*OTelAttrs`,
  `PaidOTelAttrs`: the auth has attributes of its own.
- Rule: a name or a value told to OpenTelemetry by the code of an addon is a
  constant or a `StrEnum`, never a string in place: those of the semantic
  conventions from `opentelemetry.semconv`, ours in `constants.py`. The name
  of a metric in its slot is its one place already.
- Rule: the name of a metric is given, `"shop.payments"`, not made of the
  place of its unit: dashboards are written against it, a unit moved keeps
  it.
- Rule: the author of a metric gives its buckets, whoever runs it narrows or
  widens them. An addon gives a config, `OTelBucketsConfig`, not a constant:
  its user cannot change its code. The slot takes the config itself, not its
  value, and reads it from the configs of the project when the unit first
  gives the metric, the settings read by then.
  - Example: an application declares the config again in its configs,
    `(*ShopConfigs.SHOP_PAYMENT_AMOUNT_BUCKETS.default, 1000)`; a deployment
    sets `APP_SHOP_PAYMENT_AMOUNT_BUCKETS=10,100`, which wins.
  - Example: the configs of the application do not join `ShopConfigs`, or
    have a config of another kind under the name: a `TypeError` naming the
    metric and the config.
  - All the processes of a service take the same: the quantiles of mixed
    buckets are wrong.
- Rule: a metric on a unit of a project without `OTelUnit` is a `TypeError`
  at its first access: silent, nobody would see it is not told. Before the
  project is configured it tells nothing, as the operations; the instrument
  taken then tells once it is.
- Rule: a unit joining two bases that have different metrics under one
  attribute is a `TypeError` when its class is created, and declares its own.
- Rule: a metric of a change is told by a subscriber of its event, not in
  its transaction: a rollback undoes the change, not the count.
- Rule: a transport tells the duration of what it answers in a contrib of its
  addon, under the names of the semantic conventions; its core never imports
  `ingot-otel`.
- Rule: a series is never of the making of a client: the route of a request
  is its template, `/api/orders/{uid}`, none where no route takes the path; a
  method out of the conventions is `_OTHER`; a call of a method the server
  does not have is not told.
- Rule: a request is timed to the end of its response, what runs in the
  background after it left out; a stream of gRPC to its end. A WebSocket is
  not told.
- Rule: `error.type` is told of a fault of the server alone, a status from 500
  or a code such as `INTERNAL`. A client gone is no fault: no status by HTTP,
  `CANCELLED` by gRPC; a call out of its deadline is `DEADLINE_EXCEEDED`, a
  fault, though grpcio cancels both alike.

## API sketch

The prototype is [units](units/), on stubs. Joining the addon:

```python
class AppOTelUnit(OTelUnit):
    @t.override
    def _iter_metric_readers(self) -> Iterable[MetricReader]:
        yield PeriodicExportingMetricReader(OTLPMetricExporter())


class AppProject(OTelProject, AuthProject):
    settings = Slot(AppSettingsUnit)
    logging = Slot(AppLoggingUnit)
    otel = Slot(AppOTelUnit)
```

`AppSettingsUnit` and `AppLoggingUnit` join those of the two addons, as with
any two.

A metric of a unit, `mt_` its prefix, as `op_` and `ev_` are theirs:

```python
class PaidOTelAttrs(t.TypedDict):
    method: PayMethod
    is_first: bool


class ShopUnit(Unit):
    ev_paid = Factories[BaseOperation[Paid, None]](CountPaidOperation)

    mt_paid = OTelCounterSlot("shop.payments", PaidOTelAttrs, unit="{payment}")
    mt_amount = OTelHistogramSlot(
        "shop.payment.amount", buckets=ShopConfigs.SHOP_PAYMENT_AMOUNT_BUCKETS
    )


# in CountPaidOperation, the subscriber
self.parent.mt_paid.add(1, {"method": PayMethod.CARD, "is_first": True})
```

Attributes of an operation, here in the contrib of an addon, `ingot-auth[otel]`:

```python
class AuthMethodOTelAttrs(t.TypedDict):
    method: AuthOTelMethod


class AuthOTelStartSignInOperation(
    OTelOperation[AuthStartSignInParameters, AuthSignInResult, AuthMethodOTelAttrs],
    AuthStartSignInOperation,
):
    OTEL_CLASS = AuthStartSignInOperation.__qualname__

    @t.override
    def _get_otel_attrs(self, parameters: AuthStartSignInParameters) -> AuthMethodOTelAttrs:
        return get_method_attrs(parameters.method)


class AuthOTelSignInUnit(AuthSignInUnit):
    op_start = Factory(AuthOTelStartSignInOperation)
```

`ingots` knows nothing of it. Its runner opens the two steps every operation
goes through, alone or in a group, and the runner of the addon surrounds
them:

```python
class OTelOperationsRunner(OperationsRunner):
    @t.override
    async def _check(self, operation, metadata):
        try:
            await super()._check(operation, metadata)
        except BaseException:
            with self._observe(operation, metadata):  # it will not run
                raise

    @t.override
    async def _run_operation(self, operation, parameters, metadata):
        with self._observe(operation, metadata):
            return await super()._run_operation(operation, parameters, metadata)
```

By mypy: the attributes of a metric, none forgotten nor made up in a dict
written in the call; a variable of a wider typed dict passes, its other keys
told. At the creation of a class: the types of the attributes. At run time:
nothing.

## Dependencies

- `ingots` keeps none.
- `ingot-otel` takes `opentelemetry-sdk`; the exporters are extras.
- An addon whose operations are measured takes nothing. What an addon tells
  of its own is its contrib, `ingot_auth/contrib/otel/`, under the extra
  `otel`: units inheriting its own, with the operations telling attributes,
  and later the metrics of its domain and their subscribers. The rest of the
  addon never imports it; an application opts in twice, by the extra and by
  its bases.

The unit owns its providers and sets them as those of the process too, where
the libraries on the API look for them. It shuts down last, order 9, so that
the last spans of the other components are sent; the last export has 5
seconds, in threads of its own, then it is dropped and logged: with the
collector away the SDK alone held the shutdown for 14.

The configs are the standard variables the SDK reads, `OTEL_TRACES_SAMPLER`,
`OTEL_EXPORTER_OTLP_ENDPOINT`, with no prefix of the application; ours is the
name of the service alone, `APP_OTEL_SERVICE_NAME`.

## Where the metrics go

- **Pushed**, by OTLP, the default: the application is a client, of gRPC or
  HTTP, of a collector, a service of the infrastructure. The application
  opens no port, and several workers are no trouble, each an instance of its
  own. Prometheus takes them from the collector.
- **Pulled**, by the extra `prometheus`: a component of the project serves
  `/metrics`, by HTTP alone, as Prometheus asks for them; an application of
  gRPC alone has it too. For one process: the workers of a server would
  fight for the port, each knowing its own metrics only.

## Cost

An empty operation, on the dev host, not quiet: 4.4 us before, 5.1 with the
steps of the runner open and no addon; with the addon some 29 with the
metrics and 55 with the traces, exporting nothing, both measured on the
first draft.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Information disclosure | the data of a user in a span | the type of an error alone; no parameters |
| Information disclosure | `/metrics` open to anyone | an HTTP server of its own, a component, never a route of the API; on `127.0.0.1` unless a config tells another host; who reaches it is for the network |
| Denial of service | a series for each value of a request | attributes of few values, checked at the creation of the class |
| Denial of service | the collector is away | the exporters send in their thread, drop what does not fit; the shutdown waits 5 seconds |

## Alternatives

- A hook `_observe` in the runner of `ingots`, a context manager around each
  run, built and taken back: the base then guards itself against an override
  that swallows an exception, and knows of a thing it does not do.
- `run` and the groups themselves open to an override: an addon copies the
  flow of the groups, and may lose the check of the caller.
- A general hook of ingots, for a library too: a copy of the API of
  OpenTelemetry.
- `ingot-metrics` and `ingot-prometheus`: one SDK, one resource, one context
  for all; Prometheus is one exporter.
- The name of a metric from the full name of its unit: a refactoring breaks
  the dashboards.

## Out of this design

Each of a design of its own, on what this one builds:

- the libraries of the addons: the statements of SQL and the pool of a
  database, the clients of Redis and MongoDB, the mail;
- the spans of the transports, gRPC and Starlette, one trace through several
  services; the calls of a client of gRPC;
- the metrics of the domain of `ingot-auth`.

Not taken at all: the Baggage, which sends data to every service called; the
errors as events of a span, the log having them; the logs sent by
OpenTelemetry, the infrastructure collecting ours.

## Open questions

1. Two projects in a process, in tests: the providers of the process are set
   once. Proposed: the first sets them, each measures by its own.
2. Two operations whose duration misleads: a sign-in of `ingot-auth`, held to
   a floor of time (`sign_in/timings.py`), tells the floor; an operation of a
   stream of `ingot-starlette` ends as its stream is given, before it is
   read. Proposed: told by the docs, solved in the designs of theirs.
3. The contrib of `ingot-auth` is on trial: a method of an application is
   `other`, and each operation telling an attribute is declared again in a
   unit. Proposed: kept until its use tells more.
4. An error the domain expects, a nickname taken, is `failed` as a defect is:
   an alert on `failed` alone rings for it. Proposed: the alerts tell them by
   `error.type`; an outcome of its own if it proves not enough.

## Slices

The order of the work: what each slice gives of the stories, and what it
waits for.

| Slice | What | Stories | After | Status |
|---|---|---|---|---|
| 1 | `ingots`: the steps `_check` and `_run_operation` of the runner open, tried by `ingot-otel` on a checkout before a release | ground for 1, 5, 7 | | Built, ingots 0.43.0 |
| 2 | `ingot-otel`: the unit, the runner, the id of the trace in the logs, OTLP; tried on the operations of `ingot-auth` | 1, 3, 4, 5, 7 | 1 | Built, ingot-otel 0.1.0 |
| 3 | `ingot-otel`: `OTelOperation`; `ingot-auth[otel]`: the `method` of the starts and of the mails of a code | 8 | 2 | Built, ingot-otel 0.1.0, ingot-auth 0.17.0 |
| 4 | `ingot-otel`: the slots of a counter and a histogram, the config of the buckets | 2 | 2 | Built, ingot-otel 0.2.0 |
| 5 | `ingot-starlette[otel]`, `ingot-grpcio[otel]`: the duration of the requests and the calls | 9 | 4 | Built, ingot-starlette 0.11.0, ingot-grpcio 0.24.0 |
| 6 | `ingot-otel[prometheus]`: the server of `/metrics` | 6 | 2 | Planned |
