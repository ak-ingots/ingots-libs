# 0022. Keep the callers with their domains, the framework's anonymous bare

- Status: Proposed
- Domains: design
- Date: 2026-12-04
- Deciders: Aliaksandr Karotki
- Supersedes / Superseded by: — (reverses the provider of the callers of
  ingots 0.33.2, `operations.callers`)

> In the context of **the callers every project of ingots has, the root and
> the anonymous one, given by the entity `operations.callers`**, facing
> **an anonymous caller rebuilt on every call by a hook only the auth needs,
> and a root any transport may take by mistake**, we decided for **an
> anonymous caller of the framework with no permissions, a constant; the
> root built by the commands of the operator alone; one caller of the auth,
> `auth.system`, of a call bearing no token and of the server**,
> and against **the provider kept, cached, the anonymous caller dropped, or
> two callers in the auth**,
> to achieve **each caller where it is used, the anonymous one cheap and
> safe by default**, accepting **a breaking release of ingots and the move
> of the transports and of the auth**.

## Context

ingots 0.33.2 replaced the constants `ROOT_CALLER` and `ANONYMOUS_CALLER`
by a `CallersProvider` in the slot `callers` of the operations: the root,
`ROOT`, and the anonymous caller, `get_anonymous()`, with what anyone may by
the hook `_get_anonymous_permissions()`, each subclass adding to `super()`.
The constant had ignored what an application gives anyone.

In use, three weeks later:

- Only the auth gives the anonymous caller something of its own: the group
  `grp_anonymous`, the toggles of the sign-up and the sign-in, the metadata.
  The other overrides, the demos of the transports and a test, open an echo
  to anyone, which an operation requiring nothing says plainly.
- `get_anonymous()` rebuilds the caller on every call of a transport; the
  load of the echo measured about 0.1 ms of CPU a call
  ([load](../design/load/README.md)). Caching it freezes the toggles of the
  auth: a sign-up closed at run time would stay open to the anonymous
  caller.
- `ROOT` is taken in one place, the commands of the command line, the
  operator's. As a constant of the provider any transport may take it.

## Decision drivers

- A caller lives where it is used: the anonymous one with the transports,
  the operator's with the commands, the auth's with the auth.
- What is missed fails closed: a caller forgotten runs as one without
  permissions, never as the root.
- Nothing computed on every call that the framework itself does not need.

## Considered options

1. Keep the provider, cache the anonymous caller: the toggles frozen at the
   first call, or a cache the auth invalidates.
2. Drop the anonymous caller: the transports give no caller, the public
   operations of the auth require nothing; its toggles, the refusal of a
   signed-in user to sign up again, the metadata closed by an application
   would move into the operations.
3. A bare anonymous caller in the framework, the root built by the
   commands, the anonymous caller with permissions in the auth.
4. As 3, the auth keeping one caller: its system caller is that of a call
   bearing no token too.

## Decision

Option 4.

- `ingots.defaults.operations` gives `Caller` and the constant `ANONYMOUS`,
  `Caller(uid="anonymous")`, with no permissions: it runs only the
  operations that require none. `CallersProvider` and the slot `callers` of
  `OperationsUnit` are removed.
- `OperationsUnit.create_metadata()` takes its arguments by keyword,
  `caller=` and `run_uid=`, the caller `ANONYMOUS` by default: a caller
  forgotten is refused, never let through. A job of the server does not
  rely on it: it has a caller of its own, as `auth.system`.
- A command running an operation runs as the operator, the root,
  `Caller(uid="cli", is_root=True)`, which
  `BaseOperationCommand._get_caller()` builds, no constant giving it; the
  commands of the addons too, the sweep of the sessions of the auth among
  them. One place for every command, a sign-in of the operator for one,
  comes with its first need.
- A transport gives `ANONYMOUS` by default, by its own hook, the caller of
  a request telling no one: ingot-grpcio, ingot-starlette, ingot-asgi.
- The auth has one caller of its own, `auth.system` of
  `AuthUnit.get_caller()`, with what the group `auth.grp_system` grants:
  the least a call of its API bearing no token needs, the flags of the
  sign-up and of the sign-in, the methods its toggles open, the reading of
  the metadata. A call bearing no token runs as it, and what the server
  does by itself, a session expiring. The group `auth.grp_anonymous` goes
  into `auth.grp_system`; the sweep, a command, runs as the root. The
  caller is built on each call, so that a toggle changed at run time
  reaches it. The step-up waives the root alone: a caller any client
  takes proves as any other.

## Consequences

### Positive

- The anonymous caller of the framework costs nothing on a call, and the
  question of its cache is gone; the auth builds its own, knowing its
  toggles.
- The auth has one caller and one group of the core for it, not two.
- The root is out of reach of a transport: only the commands build it.
- An operation open to anyone says so: it requires nothing.

### Negative

- A breaking release of ingots, 0.39.0, and the move of its dependents
  ([0008](0008-move-dependents-along-the-tree.md)): ingot-grpcio,
  ingot-starlette, ingot-asgi give `ANONYMOUS`, their demos open the echo
  by its operation; ingot-auth moves its callers into `AuthUnit`, its
  release breaking an application with a class of `auth.grp_anonymous`.
- The activity log tells a call bearing no token, a sign-up started, from
  a job of the server by its run, not by its caller: both are
  `auth.system`.
- `Caller.is_root` stays: code may still build a root by hand. It is a
  convention, not a lock; dropping it would need the permissions of every
  domain given to the operator.
- The constant `ANONYMOUS` comes back after `ANONYMOUS_CALLER` went in 0.34:
  then it ignored what an application gives anyone; now that is an
  operation requiring nothing, or the auth's caller.

## Links

- [0020](0020-keep-the-commands-in-the-domain-of-the-cli.md): the domain of
  the command line.
- [0008](0008-move-dependents-along-the-tree.md): the move of the
  dependents.
