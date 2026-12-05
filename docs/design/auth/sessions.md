# ingot-auth: the sessions

A part of [the design of the auth](README.md). A sign-in proves who the user
is once; the session it opens stands for the proof after it. The client
keeps the token of the session and sends it with each call, the server
turns it into a caller, till the session ends: by time, by the limit, by a
sign-out ([sign-out](sign-out.md)). The session stays kept, closed, as the
record of the sign-in: when, by what method, from where.

What a session happened on is in its attributes, a registry of the
subdomain of the session: each a typed value with its source, who gives it
and so how far it is trusted:

- `transport`: from the call itself, the IP; a client never gives it;
- `client`: what the client says, its device, its version, not a fact;
- `provider`: of the method of the sign-in, once its token is checked;
- `derived`: the server derives it from the others, the country by the IP.

The presets of the sessions group the attributes a client gives, each bound
to its attributes as required or not, many to many.

## Domain

A session is open until it closes, for one of five reasons:

```mermaid
stateDiagram-v2
    [*] --> Open: SignedIn
    Open --> Open: SessionSeen (idle time restarts)
    Open --> Closed: SignedOut (SIGNED_OUT)
    Open --> Closed: SessionRevoked (REVOKED)
    Open --> Closed: SessionEvicted (EVICTED, over the limit)
    Open --> Closed: SessionExpired (EXPIRED_IDLE, EXPIRED_ABSOLUTE)
    Closed --> [*]
```

## Stories

### 1. A session and its token

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="sessions-1-1"></a>1.1 | application | **I register the attributes a session keeps, each with its type and its source, and the presets a client gives them by; the client learns them from the metadata and gives their values with a sign-up.**<br>• An attribute keeps its type and its source once given: renaming keeps them, nothing changes them.<br>• The metadata gives a client the attributes whose source is the client, and the presets with their bindings; the others are not for it.<br>• A sign-up checks the values the client gives: an attribute unknown or not the client's, `AuthItemNotFoundError`; a value of another type, `AuthItemInvalidError`. They are kept in the record of the sign-up, as no session opens then.<br>• The values kept with a session come with it ([1.2](#sessions-1-2)).<br>• Superseded (the user, 2026-12-05): an attribute is code, a unit bound by a slot into a context, its place its domain; the registry, its presets and bindings go ([5.1](#sessions-5-1)). | — | Abandoned | unit |
| <a id="sessions-1-2"></a>1.2 | client | **A sign-in gives me a token, once, that I send with each call.**<br>• The token is random, 256 bits, given once at the sign-in; the server keeps its hash, never the token: sha256, the token being random, a slow hash buying nothing (the user, 2026-11-05: "а там посмотрим").<br>• The session has an id of its own, public, shown in the list of the sessions ([3.2](#sessions-3-2)); the id never authenticates.<br>• The session keeps the values of its attributes, those of the client checked as on a sign-up ([1.1](#sessions-1-1)). | [1.1](#sessions-1-1), [methods.4.1](methods/README.md#methods-4-1) | Implemented | `test_nickname` |
| <a id="sessions-1-3"></a>1.3 | transport | **I give the attributes of the transport, the IP, and the client cannot give them.**<br>• The values of the client are checked by the source of the attributes; the transport ones come from the servicer only ([Q1](#sessions-q1)).<br>• The start of a flow takes them by the names of their attributes, `transport_attr_values`, as a transport knows no ids, of an environment: the registry tells what is kept, under the ids, with the values of the client; a value of no attribute is dropped, the application keeping no IP until it registers `ip`; one of an attribute of another source or type is dropped too, with a warning, a mistake of the registry, not of the call (the user, 2026-11-13).<br>• A transport binds each name to the function reading its value from the call, its own headers (the user, 2026-11-13): over gRPC the hook `_get_transport_attr_values()` of `BaseAuthGrpcMethodServicer`, `ip` the IP of the peer; behind a proxy the application binds it to the header of its proxy; a strategy in a slot later, as for the token.<br>• They are of the start, kept by the attempt to the end of the flow.<br>• Example: given `ip` registered of the transport, when alice signs in by her nickname over gRPC, then her session keeps the IP of the call, which no `AttrValue` of the client could give.<br>• Changed (the user, 2026-12-05): an attribute of the source `transport` in a context, the client's value of it never taken ([5.1](#sessions-5-1)); no registry tells what is kept. | [1.2](#sessions-1-2), [methods.2.2](methods/README.md#methods-2-2) | Implemented | unit |

### 2. Working in a session

The token on every request, turned into a caller.

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="sessions-2-1"></a>2.1 | client | **I send the token with each call, and an expired or revoked one gives one error I can tell from the others, so I ask to sign in again.**<br>• Example: given a session expired, a call gets `UNAUTHENTICATED`, whatever the reason the session closed for; the reason of the error tells more, `SESSION_EXPIRED` with why it closed, `SESSION_NOT_FOUND` for a token of no open session. | [2.2](#sessions-2-2) | Implemented | `test_sessions`, the closed; unit, the expired |
| <a id="sessions-2-2"></a>2.2 | transport | **I turn the token of a request into a caller, or into the anonymous one with no token, in one call.**<br>• `authenticate(token)` finds the session by the hash of the token, in the cache, or in the storage on a miss; asks the strategy of the lifetime ([3.1](#sessions-3-1)) whether it expired, and closes it if so; gives its caller, `AuthCaller` with the uid, the id of the session and the permissions, from the cache, or formed by the access on a miss ([access.1.1](access.md#access-1-1)).<br>• A final method of `AuthSessions`, not an operation (the user, 2026-11-05): the simple first, an operation, with its logs and its run uid, can come later if a caller not yet one needs them.<br>• The caller has the uid of the profile and the permissions of the strategy of the access (the user, 2026-11-05); the session holds none, it stays a session (the user, 2026-11-08); how the operations of the sessions learn the session, an `AuthCaller(Caller)` with `session_id` or the token in their parameters, is the choice of the pull request that builds it: `AuthCaller(Caller)` with `session_id`.<br>• Over gRPC the token comes as `authorization: Bearer <token>`, read by `_get_caller()` of the servicers; the other ways a call bears a credential, a cookie of gRPC-Web, mTLS, a key of an API, wait for a strategy in a slot, an application overriding the hook till then (the user, 2026-11-11). | [1.2](#sessions-1-2), [3.1](#sessions-3-1), [access.1.1](access.md#access-1-1) | Implemented | unit |
| <a id="sessions-2-3"></a>2.3 | operation | **I read the uid of the caller from the metadata, and nothing else of the auth.**<br>• `metadata.caller.uid`, of the `Caller` of ingots. | [2.2](#sessions-2-2) | Implemented | unit |
| <a id="sessions-2-4"></a>2.4 | end user | **A change of my profile, a permission granted, a tag, shows on my next request, without signing in again.**<br>• The permissions are of the caller, formed after the sign-in and on a miss, and kept in the cache next to the session, by the same hash, apart from it, with the rest of the profile the client sees, its tags and its attributes ([profile.1.3](profile.md#profile-1-3)), never in the token nor in the storage: a request that hits the cache reads nothing more (the user, 2026-11-03, 2026-11-08).<br>• A change of any of them forgets the callers of the profile in the cache, by the hashes of its open sessions, after the storage commits, the sessions kept: the next request misses the caller and forms it again, signed in still. A change that must end the sessions, a block, a stolen account, revokes them instead ([sign-out.1.3](sign-out.md#sign-out-1-3), [sign-out.1.4](sign-out.md#sign-out-1-4)): no token, nothing to take from the cache.<br>• Example: given alice signed in on two devices, when she is granted a permission, then both see it on their next request, neither signs in again; when her sign-in by nickname is switched off, her sessions stay, as they are signed in already, unless the operator revokes them.<br>• The entries of the cache live a TTL, `AUTH_SESSION_CACHE_TTL`, a bound on a change that went past the operations, by hand in the database, or a process stopped between the commit and the forgetting.<br>• A cache of the memory is of one process: who runs more needs a shared one, `AuthRedisCache` under the extra `redis`, on ingot-redis, JSON of plain values, the state of an attempt given by its method (`dump_state()`, `load_state()`), built in ingot-auth 0.6.0.<br>• Built so far: the permissions, forgotten on a change of the memberships ([access.2.5](access.md#access-2-5)), by `forget_callers(uid)` of the sessions, the open ones found by `get_open(uid)` of their storage; the tags and the attributes come into the caller with [profile.1.3](profile.md#profile-1-3). | [2.2](#sessions-2-2), [access.1.1](access.md#access-1-1) | Implemented | `test_operator`, `test_processes` |

### 3. Managing the sessions

How long they live, how many, who sees them, what is kept of them.

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="sessions-3-1"></a>3.1 | application | **I set one of the strategies of the lifetime of the sessions the auth has, sliding, fixed, or both, or one of my own.**<br>• The strategy is an entity in the slot `lifetime` of the sessions: given a session and the time, it tells whether the session expired and why, and whether its time seen is to be written. The core has three:<br>&nbsp;&nbsp;◦ `AuthSlidingLifetime`: expires idle longer than its TTL (`EXPIRED_IDLE`);<br>&nbsp;&nbsp;◦ `AuthFixedLifetime`: expires open longer than its TTL (`EXPIRED_ABSOLUTE`);<br>&nbsp;&nbsp;◦ `AuthSlidingFixedLifetime`: both, whichever comes first.<br>• The TTLs are configs, tuned per environment: `AUTH_SESSION_IDLE_TTL` of the sliding strategies, `AUTH_SESSION_TTL` of the fixed ones; the strategy of both reads both. A strategy names the configs it reads in its docstring.<br>• The slot has no default: the base is abstract, so mypy flags the slot left unfilled, and the project fails to create.<br>• A sliding strategy writes the time a session was seen at most once per `AUTH_SESSION_TOUCH_INTERVAL`, not on every request; a fixed one never ([Q2](#sessions-q2)).<br>• Example: given the sliding one of 30 days, a client used daily stays signed in forever; given the fixed one of a day, the user signs in daily.<br>• Example: given a session idle too long, when its token comes, then the session closes with `EXPIRED_IDLE` and the request is refused.<br>• Example: an application of its own: a session of an operator, by a tag of the profile, lives an hour, the others a month.<br>• Built: the three, `is_touch_due()` of the strategy telling whether to write the time seen, `seen_at` of the session, by `touch()` of its storage, `AUTH_SESSION_IDLE_TTL` an hour by default and `AUTH_SESSION_TOUCH_INTERVAL` five minutes (the user, 2026-11-12), `AUTH_SESSION_TTL` 30 days: the bounds of NIST SP 800-63B-4, 30 days overall at AAL1, an hour idle at AAL2, the guide of the sessions advising sliding and fixed, as NIST and OWASP ask for an overall timeout always. A cached session past its lifetime is found again in the storage before it closes: another process may have seen it since, its own cache holding the time. | [1.2](#sessions-1-2) | Implemented | unit |
| <a id="sessions-3-2"></a>3.2 | end user | **I see my sessions, the device, the place and the time each was last seen, and which one is this one.**<br>• The list gives the public id of each session, never its token, and marks the one of the caller by the id in its `AuthCaller`.<br>• `ListOwnSessions` of the service `Sessions` of `ingot_auth.sessions.v1`; the flag `CAN_LIST_OWN` of `auth.sessions`, granted by `auth.grp_signed_in` (the user, 2026-11-15).<br>• The device is a value of an attribute of the client; the place, one of the source `derived`, given at the sign-in by the strategy in the slot `deriver` of the sessions from the values of the transport and of the client, the IP to a country (the user, 2026-11-15). `AuthNoSessionAttrsDeriver` of the core derives none; an application binds its own, on a base of GeoIP; the registry keeps the values of the attributes it has of the source, by their names, as those of the transport ([1.3](#sessions-1-3)).<br>• Example: given ann signed in on a phone from 192.0.2.1 and on a laptop, when she lists her sessions from the laptop, then she sees the phone in `PL` and the laptop marked current.<br>• The strategy runs at the start of a flow, the sign-up and the sign-in alike, so that the record of a sign-up keeps the place too; the application declares it, as it does the lifetime.<br>• Over gRPC, `AuthGrpcSessionsBinding` serves the service; the binding of the registries of the sessions is `AuthGrpcSessionRegistriesBinding`, as a binding is named by its service (the user, 2026-11-15). | [2.2](#sessions-2-2), [1.3](#sessions-1-3) | Implemented | `test_sessions` |
| <a id="sessions-3-3"></a>3.3 | application | **I set one of the strategies of the limit of the sessions of a profile the auth has, or one of my own, and my operator how many.**<br>• How many open sessions a profile keeps is the config `AUTH_SESSIONS_MAX`, 10 by default, at least 1, set by the operator of the application, not in the slot of the library ([Q5](#sessions-q5)); what a sign-in does over it is the strategy in the slot `limit` of the sessions:<br>&nbsp;&nbsp;◦ `AuthEvictOldestLimit`: signs out the one seen the longest ago (`EVICTED`): a game keeping one session a player, `AUTH_SESSIONS_MAX=1`, a later sign-in signing out an earlier one;<br>&nbsp;&nbsp;◦ `AuthRefuseLimit`: refuses the sign-in, `AuthSessionsLimitError`, over gRPC `RESOURCE_EXHAUSTED`, the reason `SESSIONS_LIMIT`: the user signs out of another first;<br>&nbsp;&nbsp;◦ `AuthNoLimit`: none, the config unread.<br>• No default, as every strategy: a starter picks one, the evicting one for the web, so that a user who lost a device is not locked out.<br>• `BaseAuthSessionsLimit`, final `make_room(uid, metadata)` over the hook `_make_room`, the protocol alone: the sign-in calls it in its transaction, before it opens the session. `AuthNoLimit` extends it reading none; `BaseAuthMaxSessionsLimit` holds the limit by the count, over the hook `_select_evicted(alive, excess)`, the open sessions by the time they opened, which the strategies of the eviction override, by the time seen, by the kind of the device, or refuse ([Q6](#sessions-q6)). The open sessions of the profile the lifetime ([3.1](#sessions-3-1)) tells expired take no room, left to their requests and the sweep to close, the one place each closes them ([Q6](#sessions-q6)); the storage gives the open ones in no order, the fastest it can, a strategy sorting them by its own sign; of the rest, those the hook picks are closed `EVICTED`, a record `evict` each, new to the actions, in the run of the sign-in, so the record of the sign-ins tells which one evicted it. The cache forgets them after the commit: their tokens refused at once, in any process.<br>• A lower limit set by the operator applies at the next sign-in of each profile, evicting down to it; till then the sessions over it stay open, the sweep ([3.4](#sessions-3-4)) closing the expired alone.<br>• A soft limit: two sign-ins of a profile at once may each find room and leave one session over, till its next sign-in; no lock for it.<br>• Example: given a game keeping one session a player, alice signed in on the laptop, when she signs in on the phone, then the session of the laptop is closed `EVICTED`, its next request refused `SESSION_NOT_FOUND`, and the operator sees `evicted` in the record of her sign-ins. | [1.2](#sessions-1-2) | Implemented | `test_sessions`, the eviction; unit, the refusal, no limit, the expired |
| <a id="sessions-3-4"></a>3.4 | operator | **I sweep the expired sessions, so that they are closed with their reason without waiting for a request.**<br>• `auth.sessions.op_sweep`, closing every open session the strategy of the lifetime ([3.1](#sessions-3-1)) tells expired, with its reason, `EXPIRED_IDLE` or `EXPIRED_ABSOLUTE`, as `authenticate()` closes one; gives how many. A record `expire` of each in the log, its reason in the context, in the run of the sweep, by its caller ([Q3](#sessions-q3)): an admin sweeping from an admin UI, over gRPC, is in each; a job of a schedule, on the command line, sweeps as the root of the commands ([Q3](#sessions-q3)).<br>• The storage gives the open sessions in pages, `get_all_open(after, limit)`, as the strategy alone knows what expired: no query by time in the storage ([Q4](#sessions-q4)); each page is closed in a transaction of its own, so a sweep stopped halfway keeps what it closed and the next one goes on.<br>• The flag `CAN_SWEEP` of `auth.sessions`, granted by `auth.sessions.grp_admins`; over gRPC `SweepSessions` of the service `Sessions`, telling how many; on the command line `auth sessions sweep`, run by a schedule of the application, cron or a job, as the root.<br>• Example: given a sliding lifetime of a day, and bob idle for two, when the operator sweeps, then bob's session is closed `EXPIRED_IDLE`, the log telling the operator, and his next request is refused as before. | [3.1](#sessions-3-1) | Implemented | `test_operator`, the run; unit, the expired swept |
| <a id="sessions-3-5"></a>3.5 | operator | **I see when and from where a profile signed in, the sessions closed included.**<br>• A session is kept after it closes, with its values, times, reason and who closed it: the record of the sign-in. Who closed it is the uid of the caller, `closed_by`, none when it expired.<br>• By the command line and over gRPC at once (the user, 2026-11-15): `auth sessions list <uid> --closed`, as the root, and `ListSessions(uid, closed)` of the service `Sessions`, which the internal server serves too; the flag `CAN_LIST` of `auth.sessions`, granted by `auth.sessions.grp_admins`.<br>• The operator sees no token nor its hash; a session of MongoDB closed before 0.3.0 tells no one who closed it. A storage keeps who closes, its contract checks it.<br>• Since the archive, the closed ones a slice at a time, `list-closed` ([archive.2.2](archive.md#archive-2-2)). | [1.2](#sessions-1-2) | Implemented | `test_operator` |
| <a id="sessions-3-6"></a>3.6 | another service | **It checks a token of a user by the auth, without its own sessions.** | [2.2](#sessions-2-2) | Draft | — |
| <a id="sessions-3-7"></a>3.7 | application | **Events of the sign-in and the sessions, for the analytics and the audit.** | [1.2](#sessions-1-2) | Accepted | `test_contexts`, the steps of the sign-in; the events of the sessions to come |
| <a id="sessions-3-8"></a>3.8 | end user | **I get a mail on what touches the safety of my profile, so that I act if it was not me.**<br>• The events of OWASP: the password changed or recovered ([password.1.4](methods/password.md#password-1-4), [3.1](methods/password.md#password-3-1)); an identifier bound, unbound, an email changed ([methods.5.1](methods/README.md#methods-5-1)); a factor turned on, off, changed; a second factor failed after the right password ([factors.1.5](methods/factors.md#factors-1-5)); a sign-in from a device not seen before, by the attributes of the session ([1.1](#sessions-1-1)). The first, the password changed; the others with their stories.<br>• Not a wrong password: no news, and a flood of mails. A mail tells the time, the device and the place, the attributes of the session that acted, and what to do if it was not the user; never a secret.<br>• Each is an event of its domain, a fact after its change, published to its subscribers ([events](../events/README.md)): `AuthPasswordChanged`, of the slot `ev_changed` of the password, the first. The mail is a subscriber the core declares, `AuthMailPasswordChangedOperation`, a mail to every email bound to the profile, built by a hook a subclass replaces, by the mailer of the project in the background after the commit, none when the change is rolled back: a mail is what the user needs, so the auth sends it unless the application says otherwise (the user, 2026-11-24: "письмо"). An application adds its subscribers, or drops the mail, by declaring the slot again. A profile with no email bound gets none. The closes of the other sessions and the record of the change are steps of the change, not subscribers: no application switches them off.<br>• Example: given alice with her email bound, when she changes her password, then a mail tells her when, from which device and place, and to recover her password if it was not her. | [1.1](#sessions-1-1) | Implemented | `test_password` |

### 4. A fresh proof

Moved to [the step-up](step-up.md): a protected operation takes a proof
with its call, a code asked by the call itself; a window after
the last proof is a strategy of the guard there, its own stories later
([step-up.Q4](step-up.md#open-questions))
(the user, 2026-11-25, 2026-11-28).

### 5. The contexts of the flows

Draft (the user, 2026-12-03, 2026-12-04). For the analytics, the sessions
of a sign-up and of a sign-in differ: the first tells where a user came
from, once, the other where a user came back from, each time. The practice
is that of Segment, Amplitude, Mixpanel, PostHog: an anonymous user
stitched to its profile, the first touch kept apart from the last, a funnel
of the events of the steps, the refusals with their reasons, apart from the
audit.

What a client gives a flow is a **context**: a container of attributes,
each a unit of a module of its own, autonomous, bound by a slot; its place,
`auth.sign_up.context.device`, is its domain, the name in the metadata. An
attribute has its kind, a scalar, its purpose, its check of a value, its
source, the client, the transport, or derived of the others. A flow has a
context, the sign-up and the sign-in each; a step of a method that asks
more has its own. A context is a unit in a slot of its place,
`context = Slot(AuthSignUpContext)`, made once with the project, as every
unit is: it describes what a client gives there, the metadata; in an
operation it takes the values of a request, valid or refused, into a dict
by the names of the attributes, which an attribute reads typed,
`context.device.get(values)`. Not a context made on each request by a
factory: a factory of ingots refuses a class with slots, and a dict is what
the attempt, the session and the event keep anyway. Declared in the code, as the groups are, no registry (the user,
2026-12-05): a client changes for a new attribute anyway. The attributes of
a profile are units alike ([profile.4](profile.md#4-the-attributes-of-a-profile)),
the base of both `ingot_auth/attrs/`. The prototype is [attrs/](attrs/),
its consumers an application and an imagined addon of the marketing,
`check_types.py` running them.

**The edge of the auth.** The entry every user passes, it draws every
concern of a product across it: the safety, the privacy, the analytics, the
scale (the user: "я до сих пор думал, что ауз-батарейка - одна из самых
простых"). Its part here is small, the heavy one the application's and its
addons', as the deletion of an old slice is the auth's and a cold store the
operator's:

| The auth's | Not the auth's: the application's, its addons' |
|---|---|
| the contexts of its flows and steps, what they read; the purpose of an attribute; the field `consent`; the values of a purpose not consented dropped | the attributes of their own, by a mixin of a context; the CMP, the consent management platform of the client, its banner, its texts |
| the event of each step, the values of its context, published after the commit | the listeners of the events: the store of the analytics, the touches, the attribution, the dashboards |

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="sessions-5-1"></a>5.1 | application | **I read what a client gives a flow, and a step of a method, from its context, typed, valid or refused at once.**<br>• A context, its attributes its slots: `device = Slot(AuthDeviceAttrUnit)`; the values of a request a dict by their names, read typed by the attribute, `context.device.get(values)`, `str` of one that must be given, a `BaseAuthRequiredAttrUnit`, else `str \| None` (mypy).<br>• `context.take()` takes the values of a request by their sources, the client's and the transport's, a derived one computed after by its attribute from the others, its parent narrowed, the country of the IP: one missing, of a wrong kind or failing its check refuses the step, `AuthContextInvalidError`, every attribute named; a name unknown passed by, as a newer client sends to an older server; an attribute of the transport sent by the client not taken.<br>• The attributes of the auth in `contexts/attrs/`, the device, the locale, the IP, the country; the containers in `sign_up/contexts.py`, `sign_in/contexts.py`, `methods/<name>/contexts.py`.<br>• `describe()` gives the metadata, what a client gives at each place, the attributes of the client alone. | [1.1](#sessions-1-1) | Implemented | `test_contexts`, the flows; the context of a step of a method and the country to come |
| <a id="sessions-5-2"></a>5.2 | application | **I tell why an attribute is collected, its purpose, so that what needs a consent is collected with one alone.**<br>• `AttrPurpose`, `necessary`, `functional`, `analytics`, `marketing`, the categories of a CMP, an axis beside the type and the source: an attribute of the analytics comes of the client, `utm_source`, of the transport, a referer, or is derived, a country.<br>• What it drives, in turn: what a client sends without a consent; what goes into the events and never into the hash of the profile nor the session profile; later its own retention, its part of an export of the GDPR.<br>• One that must be given is necessary, its base says so: no consent drops it. | [5.1](#sessions-5-1) | Implemented | `test_contexts`, the purposes |
| <a id="sessions-5-3"></a>5.3 | client | **I send the purposes my user consented to with a sign-up and a sign-in, and the server keeps no value of another.**<br>• `consent`, the purposes the CMP of the client tells, none but `necessary` if not given. `necessary` asks no consent: the sign-in, the safety, of the contract or the legitimate interest (GDPR art. 6(1)(b), (f)), a category no banner lets turn off; so no sign-up is refused for it.<br>• A refusal of the analytics or of the marketing refuses no sign-up, a consent then not freely given (art. 7(4), EDPB 05/2020 against cookie walls): their values are dropped, not refused, a client's mistake no user pays for.<br>• The consent kept, to prove it (art. 7(1)): in the record of the sign-up, in each session, as it changes; of a device while anonymous.<br>• Not legal advice: the texts and the jurisdictions are the application's; the auth gives the mechanism. | [5.2](#sessions-5-2) | Accepted | `test_contexts`, the values dropped; the consent kept to come |
| <a id="sessions-5-4"></a>5.4 | application | **I see the funnel of a sign-up and of a sign-in, step by step, the refusals with their reasons, a user anonymous before stitched to its profile.**<br>• A step done publishes its event, `AuthStepped`, the flow, the method, the step, the attempt, the profile once done, the values of its context, by `project.events` once committed; its listeners in the slot `ev_stepped` of the unit of the flow, `Factories` of operations, an application adding its own to those of its addons, `*Base.ev_stepped.classes`.<br>• A listener reads the values by their purposes, `context.select(values, ANALYTICS, MARKETING)`, knowing no name of them, or one by its attribute, `context.utm_source.get(values)`.<br>• `anonymous_id`, of the client, an attribute of the purpose `analytics`, so that the analytics stitches the history before to the profile.<br>• Not the activity log: it keeps the changes of state alone, never a refusal (ADR 0015); the analytics is a stream of its own. It holds [3.7](#sessions-3-7). | [5.1](#sessions-5-1), [3.7](#sessions-3-7) | Implemented | `test_contexts`, the steps, the refusals |
| <a id="sessions-5-5"></a>5.5 | author of an addon | **I add the attributes of my domain to the contexts of the auth, the tags of a link of the marketing, and listen to the steps, with no code of the auth changed.**<br>• Its attributes in modules of its own, `MarketingUtmSourceAttrUnit`; bound into a subclass of the context of a flow, `MarketingSignUpContext(AuthSignUpContext)`, `utm_source = Slot(...)`, declared again in the slot `context` of the flow, checked by its kind (ADR 0018): a context of the auth bound again where the addon bound its own refused by mypy.<br>• A listener reads the context of its flow by its project, narrowed by an annotation in its class, `project: "MarketingAuthProject"`, its slots typing the subclass; no generic of the context nor of the event (ADR 0004), no check on each event.<br>• The first touch is a listener of the sign-up done, the last of each sign-in; an application inherits the addon's units and adds its own attributes, the invite code of a friend, necessary as a service the user asked for. | [5.1](#sessions-5-1), [5.4](#sessions-5-4) | Draft | `attrs/check_types.py`, the touches and the payouts |

## Flows

A session has two keys. The hash of its token is the key of the way in: a
request brings the token, so the cache keys by its hash alone, and the
storage finds by it once, on a miss. The id is the key of the record: the
storage writes by it, and the user and the operator name a session by it,
as they never see a token. Closing by the id, the storage gives back the
hash, for the cache to forget it ([sign-out](sign-out.md#flows)).

An authenticated request; a miss of the cache goes to the storage, and a
session found expired closes there:

```mermaid
sequenceDiagram
    participant Client
    participant Servicer as gRPC servicer
    participant Sessions as auth sessions
    participant Cache as cache
    participant Storage as storage
    participant Operation
    Client->>Servicer: a call, authorization: Bearer token
    Servicer->>Sessions: authenticate(token)
    Sessions->>Cache: sessions.get(hash(token)), callers.get(hash(token))
    alt the session missed: new, or past its TTL
        Sessions->>Storage: sessions.find(hash(token))
        Sessions->>Cache: sessions.put(hash(token), session)
    end
    alt the caller missed: new, forgotten after a change, or past its TTL
        Sessions->>Sessions: caller = uid, session id, the permissions of the access by the uid
        Sessions->>Cache: callers.put(hash(token), caller)
    end
    alt expired
        Sessions->>Storage: sessions.close(session.id, EXPIRED_*)
        Sessions->>Cache: sessions.forget(hash(token)), callers.forget(hash(token))
        Sessions-->>Servicer: AuthSessionExpiredError
        Servicer-->>Client: UNAUTHENTICATED
    else open
        opt seen longer ago than the touch interval
            Sessions->>Storage: sessions.touch(session.id, now)
        end
        Sessions-->>Servicer: AuthCaller(uid, session_id, permissions)
        Servicer->>Operation: run(parameters, metadata(caller))
        Operation-->>Client: the result
    end
```

## API sketch

The code each actor writes. Not run yet: the prototype comes once the
stories are taken.

The application (stories [3.1](#sessions-3-1), [3.3](#sessions-3-3)): the
strategies of the sessions and their configs, in a subclass of the sessions;
the permissions are of the caller, by [the access](access.md#api-sketch):

```python
class AppConfigs(AuthConfigs):
    AUTH_SESSION_IDLE_TTL = IntConfig(30 * DAY)

class AppSessions(AuthSessions):  # the subdomain: its registries and the sessions
    lifetime = Slot(AuthSlidingLifetime)
    limit = Slot(AuthEvictOldestLimit)

class AppAuth(AuthUnit):
    sessions = Slot(AppSessions)
```

How many sessions it keeps is of its operator, not of the code: one a
player in a game, `APP_AUTH_SESSIONS_MAX=1` in its env, the prototype
[limit](limit/) running it.

The operation (story [2.3](#sessions-2-3)): nothing new, the uid is that of
the caller:

```python
class Buy(BaseOperation[BuyParameters, Receipt]):
    PERMISSIONS = Permissions(ShopPermissions.CAN_BUY)

    @t.override
    async def _run(self, parameters: BuyParameters, metadata: OperationMetadata) -> Receipt:
        uid = metadata.caller.uid
        ...
```

The transport (stories [1.3](#sessions-1-3), [2.2](#sessions-2-2)): the gRPC
contrib does it, an application's servicer inherits it. `GrpcServicer` of
ingot-grpcio runs an operation by `run_operation()` for the caller of its
asynchronous hook `_get_caller`, `ANONYMOUS` of ingots by default, with no
permissions; the auth's, `auth.system` of `auth.get_caller()`, given what
the group `auth.grp_system` grants (ADR 0022, ingot-auth 0.14.0).
A servicer open to anyone extends `GrpcServicer`
alone; the others extend the base of the contrib, which overrides the hook
alone:

```python
class BaseAuthGrpcServicer(GrpcServicer):
    @t.override
    async def _get_caller(self, context: Context) -> Caller:
        token = get_bearer_token(context.invocation_metadata())
        if token is None:
            return await super()._get_caller(context)
        return await self.project.auth.sessions.authenticate(token)
```

A servicer of a method gives the values of the attributes of the
transport (story [1.3](#sessions-1-3)), each name bound to its reader:

```python
class AppTransportAttrs(BaseAuthGrpcMethodServicer):
    @t.override
    def _get_transport_attr_values(self, context: Context) -> dict[str, AuthAttrValue | None]:
        # ip of the peer by default; behind a proxy, its header
        return super()._get_transport_attr_values(context) | {"ip": get_forwarded_ip(context)}
```

The client (stories [2.1](#sessions-2-1), [3.2](#sessions-3-2)):

```python
auth = [("authorization", f"Bearer {token}")]
await shop.Buy(request, metadata=auth)
# an expired token: grpc.StatusCode.UNAUTHENTICATED, sign in again
mine = await sessions.ListOwn(Empty(), metadata=auth)  # each with is_current
```

What the core gives, by package (ADR 0007):

- `ingot_auth/sessions/lifetimes.py`: `BaseAuthSessionLifetime`,
  final `check(session, now)` over the hooks `_expire()` and `_touch()`, and
  the three strategies; `limits.py` alike.
- `ingot_auth/sessions/`, the package `session/` renamed (the user,
  2026-11-05): `AuthSessions`, the unit of the subdomain, its registries
  `attrs` and `presets` as slots, with `authenticate()`,
  `op_list_own`, the revokes ([sign-out](sign-out.md#api-sketch)),
  `cmd_*`; `AuthSessionRecord` (id, uid, method, token hash, attr_values,
  opened, seen, closed, reason, closed by); the caller of a
  session, its form the pull request's (2.2); the errors `AuthSessionNotFoundError`,
  `AuthSessionExpiredError`.
- The storage `storage.sessions` and the cache `cache.sessions`, by
  business operations: `open`, `find`, `touch`, `close`, `close_all`,
  `list_open`, `list_expired`; `get`, `put`, `forget`. Their contracts under
  `testing/contracts`, the memory backends first.

What is checked where: mypy checks the strategies and the slots of the
sessions; the class creation checks each slot is a subclass of its base; the
run checks the token, the expiry and the permissions.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Spoofing | Session fixation: a token set by an attacker. | The token is made by the server at the sign-in, never taken from the client. |
| Spoofing | A stolen token. | Kept hashed by the server; idle and absolute limits; the user and the operator revoke; TLS by the transport. |
| Tampering | A client gives the IP, a transport attribute. | The values of the client are checked by the source of the attributes; the transport ones come from the servicer only. |
| Tampering | A token forged. | 256 random bits, nothing inside to forge, no signature to break. |
| Spoofing | A token stolen, then the profile taken over by a change of its credentials. | The change of a secret by the old one, a bind, an unbind, a factor proved every call ([step-up.1.3](step-up.md#step-up-1-3), [1.4](step-up.md#step-up-1-4)); the user told by mail ([3.8](#sessions-3-8)). |
| Repudiation | "I did not sign in from there." | A session is kept after it closes, with its values, times, reason and who closed it. |
| Information disclosure | A token in the logs, the cache, a dump. | `repr=False`, never logged; the cache and the storage key by the hash; no pickle. |
| Information disclosure | The sessions of another user. | `list_own` lists those of the caller; the others need `CAN_LIST_ANY`. |
| Denial of service | Sessions piling up. | `AUTH_SESSIONS_MAX`, the sweep; a retention of the closed ones later, with the GDPR. |
| Denial of service | The storage hit on every request. | The cache; the touch written once per interval. |
| Elevation of privilege | Permissions stale in a caller. | Of the caller, kept next to the session in the cache only, forgotten there by every change, after its commit, and bounded by the TTL of the cache; never in the token nor the storage. |

## Alternatives

- **JWT as the token.** Stateless, but a revocation needs a list of revoked
  tokens anyway, and the permissions inside go stale. No.
- **The session id as the token.** The id is shown in the list of the
  sessions; the token must never be. Two values.
- **Pickled sessions in Redis keyed by the token** (words). Pickle trusts the
  cache; the key leaks the token. A dataclass of plain values keyed by the hash.
- **Redis expiry events to close the sessions.** Not delivered for sure;
  the storage is the truth, closed lazily and by the sweep.
- **A pair of tokens, access and refresh.** Useful with stateless tokens;
  with a session looked up on every request one token is enough. Later, if
  story [3.6](#sessions-3-6) needs it.

## Questions

1. <a id="sessions-q1"></a>Answered: a field of the parameters of the
   start the client cannot reach, the servicer setting it,
   `transport_attr_values`, not the metadata of ingots (the user,
   2026-11-12: "точно А"). A value of the transport is of the attribute of
   its name, the registry keeping it under its id, the transport binding
   the name to the function reading it from the call (the user,
   2026-11-13, [1.3](#sessions-1-3)).
2. <a id="sessions-q2"></a>Answered: the idle limit precise to the touch
   interval is fine (the user, 2026-11-12).
3. <a id="sessions-q3"></a>Answered: by whoever sweeps (the user,
   2026-11-15): an admin from an admin UI is in each record, a job of a
   schedule sweeps as `auth.system`, its uid of the domain of the auth, its
   permissions what `auth.grp_system` grants, not those of the root (the
   user, 2026-11-16). Changed (the user, 2026-12-05, ADR 0022): a command
   runs as the root, the sweep too ("в клае же должен остаться
   рут-каллер"), `auth.system` the caller of a call bearing no token.
4. <a id="sessions-q4"></a>Answered: the open sessions read in pages, the
   strategy judging each; a query by time a strategy gives the storage
   later, when one needs it (the user, 2026-11-15).
5. <a id="sessions-q5"></a>Answered: how many sessions, the config
   `AUTH_SESSIONS_MAX`, not a parameter of the strategy in the slot (the
   user, 2026-11-18): "хардкод в слоте останется в либе, а конфиг
   количества можно в конечном апплике изменить. игры вон вообще допускают
   только 1 сессию и стратегию «более поздний логин логаутит более ранний»".
6. <a id="sessions-q6"></a>Answered: the base of the strategies the
   protocol alone, so that `AuthNoLimit` does no work of a limit, then
   `BaseAuthMaxSessionsLimit` with the count, the strategies of the
   eviction on it, by age, by a plain swap, by the device, each sorting by
   its own sign, the base none (the user, 2026-11-18, on the code of
   ingot-auth: "в ноу-лимитс классе сделанная работа не была бесполезной";
   the order by the time seen "годен только для стратегии закрыть самые
   старые"). The storage gives the open sessions in no order, a strategy
   sorting them ("пусть сторадж просто вернёт список открытых сессий"); the
   expired ones take no room and the limit closes none, so that no two
   places close them ("за закрытие экспайренных сессий отвечают другие
   сущности").
7. <a id="sessions-q7"></a>Open, a slice of its own, with the load of
   story 9: `get_alive()` and `get_expired()` of the storage next to
   `get_open()`, so that its API serves any consumer of the sessions by
   itself (the user, 2026-11-18); the strategy of the lifetime giving the
   storage its bounds by time, as [Q4](#sessions-q4) left for later, the
   sweep and the limit then reading what each needs.
8. <a id="sessions-q8"></a>Answered: the auth mails by default, not
   nothing as its strategies do (the user, 2026-11-24: "B — письмо"):
   telling the user of what touches its profile is the default of OWASP,
   and a mail the one way the auth has. The mail is a subscriber of the
   event, not a strategy in a slot `notifier`: a reaction to a fact, which
   never fails the change ([events](../events/README.md)).
9. <a id="sessions-q9"></a>Answered: the registry of the attributes of
   the sessions goes, its presets and its bindings too (the user,
   2026-12-05): an attribute is code, bound into a context; a session keeps
   the values of its context. The draft before, the attributes of the
   acquisition by the presets `sign_up` and `sign_in`, is superseded.
