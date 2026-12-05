# ingot-auth: the step-up

A part of [the design of the auth](README.md). A session stands for the
sign-in that opened it ([sessions](sessions.md)); some operations ask more:
that the one who sends the call is the user still, here and now, as a bank
asks a confirmation for a payment and words-project a confirmation password
for the dangerous actions of an admin (the user, 2026-11-24, 2026-11-25).

A protected operation takes its proof in a field of its request. A client
knows what to ask from three places:

1. the metadata of the auth: the kinds of the project, the first the
   default, whatever its guard, as an operation may be proved by another guard;
2. the profile: which of them the user has set up;
3. the request of the operation: protected when it has the field `proof`,
   which no other request has.

So a client asks the user for a proof with the form, and the call goes
once; and when the request has `proof`, the metadata kinds, and the
profile none of them, it tells the user before the call, at the form, to
set one up, rather than wait for the refusal. The proof is abstract here: a
kind of a proof is what a client gives, a dataclass, and its verifier, an
adapter in a slot of `auth.step_up` of the unit where its secret lives, a
method, a factor, which knows nothing of the step-up; the kinds get their
own stories ([Open questions](#open-questions)). What tells them apart, for the
mechanism:

| A kind, for example | Given at once | Used once | Bound to the call |
|---|---|---|---|
| a password | yes | no | no: it comes with the call it proves |
| a PIN | yes | no | no |
| a code of an authenticator app | yes | yes, a step of it | no |
| a code by mail, by SMS | no: the call asks it first | yes | yes: sent for that call |

A kind given at once goes with the call. A code is asked by the call
itself, `proof: {send_code: mail}`: the server sends it bound to that call,
the session, the operation, its parameters, and the client sends the same
call with the code. A window, "once in N minutes", is no kind: a strategy
of the guard, its own stories ([Q4](#open-questions)).

**The answers of the proofs are not failures: each tells that the
operation did not run, and what it needs.** An RPC has two outcomes, its
typed result or a status; a third, "not run, but this was done", it has
not, unless the response of every protected operation changes its shape.
So they go by the status, `PERMISSION_DENIED` of gRPC, 403 over HTTP, the
session kept, the reason and its details telling which; one wrapper of the
client handles them all, sends the same call again, the form never lost:

| Reason | What it tells | The client | Done by the server |
|---|---|---|---|
| `PROOF_REQUIRED` | no proof, or of a kind not accepted; `accepted`, the kinds of the guard | asks one of them the profile has set up, the same call with it | nothing |
| `PROOF_CODE_SENT` | a step: the code the call asked is sent; `kind` | asks the code, the same call with it | **sent a code**: never repeated by itself, as each repeat sends one more |
| `PROOF_REFUSED` | a wrong proof | asks again | a failure counted by the kind |
| `PROOF_EXPIRED` | a code too old, or tried out | asks a new code, `send_code` again | the code gone |
| `PROOF_NOT_CONFIGURED` | a proof of a kind the profile has not set up; `kind` | reads the profile again, leads to the setup ([1.6](#step-up-1-6)) | nothing |
| `SIGN_IN_REQUIRED` | the setup asks a fresh sign-in ([1.7](#step-up-1-7)) | signs in again | nothing |
| `PROOF_LOCKED` | a kind locked after its failures, a PIN; `kind` | leads to set it again, or to another kind ([3.3](#step-up-3-3)) | nothing |

A client that sends what does not fit is refused, and reads the metadata
and the profile again: the server takes the verifier of the type of the
proof at once, and asks none of the other kinds what the profile has set
up.

A monitoring counts them by the reason, not by the status: a
`PROOF_CODE_SENT` is the usual flow of a code, no alarm. As GitHub asks its
code of SMS, `401` with `X-GitHub-OTP: required; sms`, the SMS sent by the
refused call; we keep 401 for a token gone.

Step-up, as the industry and RFC 9470 call it: the assurance raised for
one call by a proof, of the user signed in already; not identity proofing,
the documents of a person, KYC, nor a proof of work, a CAPTCHA, that a
human calls and not a script, whose space is apart.

`auth.step_up` is the mechanism, not a container of the kinds: the guard of
the project, a strategy that tells whether a call is proved, and by what;
the kinds the project accepts, in one place; the base of a protected
operation; the errors; `Proof` of the contract.

## Domain

- Events: `ProofCodeSent`; a proof given or refused is not an event: a
  refusal fails the call, a wrong code is counted by its kind.
- Commands: a protected operation, by the end user, with its proof, with
  the ask of a code, or without; the setup of a kind, by the end user, its
  own story.

```mermaid
flowchart LR
    Operation["a protected operation<br/>BaseAuthProvedOperation._get_proof_guard()"] -->|by default| Default["auth.step_up.default<br/>a guard: open, every call, ..."]
    Operation -->|an exception| Own["another guard of auth.step_up<br/>in a slot of its own"]
    Default --> Kinds["the slots of verifiers of auth.step_up<br/>the kinds of the project, adapters"]
    Own --> Kinds
    Kinds --> Password["auth.methods.password"]
    Kinds --> Factor["a factor, a code sent, ...<br/>in its own space"]
```

A code asked by a call, the one state kept between the calls:

```mermaid
stateDiagram-v2
    [*] --> Sent: the call with send_code, bound to it
    Sent --> Used: the same call, the right code
    Sent --> Expired: MAX_ATTEMPTS wrong, or its life over
    Used --> [*]
    Expired --> [*]
    note right of Sent
        a wrong code under MAX_ATTEMPTS:
        still Sent, the user asked again
    end note
```

The PIN of a profile, a state kept in the storage:

```mermaid
stateDiagram-v2
    [*] --> NotSet
    NotSet --> Set: set, by a fresh sign-in or a proof it has
    Set --> Locked: MAX_FAILURES wrong in a row
    Locked --> Set: set again, by a fresh sign-in or another proof
    Set --> NotSet: deleted by it, or reset by an operator
    Locked --> NotSet: reset by an operator
    note right of Set
        changed by the old PIN, still Set;
        a right PIN resets the count of
        its failures
    end note
```

## Stories

### 1. The proof of an operation

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="step-up-1-1"></a>1.1 | application | **I protect an operation, and the project sets how it is proved, in one place.**<br>• A protected operation is a wrapper, `BaseAuthProvedOperation`, of an operation as it is, its body unmoved, of its hook `_get_wrapped_cls()`: its parameters, a dataclass, extend those of the wrapped with `proof: AuthProof \| None`, mypy refusing parameters without it, or a wrapped of other parameters or of another result; proved, then the wrapped runs, created at the place of the wrapper, its permissions its own, whatever runs it. The unit declares the wrapper alone.<br>• Declared wherever, no mixin asked of its unit: its guard is that of its hook `_get_proof_guard()`, by default the project's, `auth.step_up.default`, a slot, `AuthOpenGuard` by default: nothing asked, the field left empty.<br>• The kinds of the project are the slots of verifiers of its `AuthStepUpUnit`, `password` by default, in the order of preference, a kind a slot more: each a `BaseAuthProofVerifier`, an adapter of the unit where its secret lives, which knows nothing of the step-up; a guard accepts them all unless its hook `_get_proof_types()` narrows them, by their types.<br>• The root proves nothing, as it has no session nor secret, and who runs as it holds the application already ([1.8](#step-up-1-8)): waived by the base of the guard, not any caller without a session, so that a caller of a service of an application turns no protection off ([Q5](#open-questions)); `auth.system` proves as any other, a call bearing no token running as it (ADR 0022, 2026-12-05).<br>• Example: given a shop whose payment is protected, and a project that sets no proof, when alice pays with no proof, then she pays. | — | Implemented | unit |
| <a id="step-up-1-2"></a>1.2 | end user | **I give a proof with my call, asked with the form, and the call goes once.**<br>• The guard `AuthEveryCallGuard`: a proof of a kind the profile has set up, given at once, a password, a PIN, a code of an app, verified by its kind, then the operation runs.<br>• A wrong proof is refused by `PROOF_REFUSED`, `PERMISSION_DENIED` of gRPC, 403 over HTTP, the session kept: not 401, the token is good; the client asks again.<br>• The verifier is that of the exact type of the proof, taken at once, none of the other kinds asked.<br>• A call without a proof, or with one of a kind not accepted, a client that did not know, is refused by `PROOF_REQUIRED`, its details telling `accepted`, the kinds of the guard, as those of an operation proved otherwise are not in the metadata; no failure counted: a proof of another kind is no proof, not a wrong one; the client asks the user for one of them the profile has set up and sends the same call again.<br>• Example: given a project proving every call, when alice pays giving her password, then she pays; when a client of an old version pays with none, then it is refused, told what she can give, and the same payment goes with it. | [1.1](#step-up-1-1) | Implemented | `test_step_up` |
| <a id="step-up-1-3"></a>1.3 | application | **An operation is proved otherwise than the project, its guard beside the project's.**<br>• A guard in a slot of its own of `auth.step_up`, `by_password = Slot(AppPasswordGuard)`, accepting the password alone, or another strategy, and the hook `_get_proof_guard()` of the operation returning it: every guard of the project in one place, the exception seen in the code of the operation. A guard is a strategy, stateless: a second one costs nothing, the state of the kinds is in their spaces.<br>• The operations of the core that touch a credential or an identifier of the profile, a bind, an unbind ([methods.5.1](methods/README.md#methods-5-1)), a factor turned on, off, changed ([factors.1.6](methods/factors.md#factors-1-6)), are protected, their guard, `auth.step_up.credentials`, proving every call by default, as OWASP asks a re-authentication there; an application changes it the same way.<br>• Example: given a project accepting the password or a code by mail, and the deletion of a page by the password alone, when alice deletes a page giving a code, then she is refused, told the password is required. | [1.1](#step-up-1-1) | Draft | — |
| <a id="step-up-1-4"></a>1.4 | end user | **I change a secret by the old one, whatever the proof of the project.**<br>• The change of the password by the old password ([password.1.4](methods/password.md#password-1-4)), of a secret of a kind by the old one: the old secret is the proof the change takes, not a protected operation; with no proof in the project, they ask it still.<br>• Example: given a project proving every call, when alice changes her password giving the old one, then no other proof is asked. | [password.1.4](methods/password.md#password-1-4) | Implemented | `test_password` |
| <a id="step-up-1-5"></a>1.5 | client | **I know which proof to ask before my form is sent, and handle a refusal in one place.**<br>• An operation is protected when its request has the field `proof`: the contract tells it, not the metadata. The metadata ([auth.1.1](README.md#auth-1-1)) tells the kinds the project accepts, the keys of `auth.step_up.get_verifiers()`, in the order of preference, the first the default, whatever the guard of the project, as an operation may be proved by another guard; what a client sees of a profile tells which of them it has set up: the form asks the proof with its fields, and the call goes once; with none set up, the form tells the user to set one up before the call ([1.6](#step-up-1-6)).<br>• An operation proved otherwise ([1.3](#step-up-1-3)) is not in the metadata: the client asks the default, and `PROOF_REQUIRED` tells the kinds of its guard; an exception is rare, its refusal once.<br>• A refusal is an error, not a second shape of the answer: an RPC answers its result or an error, as ever, `ProofRequired`, `ProofCodeSent` in the details of the status of gRPC, of the body of the 403 over HTTP; a wrapper of the transport catches it, asks the user, sends the same call again, and the code that called gets its typed result. A protected operation unprotected before breaks no client: an old one gets an error it can tell.<br>• The contract: `ingot_auth.api.step_up.v1.Proof`, a `oneof` of the kinds and `send_code`, a field of the request of a protected operation alone, of the auth or of any addon or application, added when the operation is protected, a change that breaks nothing in proto3. The transport maps a field of the `oneof` to its dataclass and back, the one place that knows the names. | [1.2](#step-up-1-2) | Implemented | `test_step_up` |
| <a id="step-up-1-6"></a>1.6 | end user | **I have none of the proofs the project accepts, and I am led to set one up.**<br>• What a client sees of a profile: which kinds it has set up, never more; with the metadata, the kinds of the project, it leads the user to the setup before the call, at the form, so that no one is asked for a secret they have not.<br>• A proof of a kind the profile has not set up, a client that did not read the profile again, is refused by `PROOF_NOT_CONFIGURED`, its details telling the `kind`; the client reads the profile again and leads to the setup, then sends the call again.<br>• Example: given a project accepting the password and a code by mail, and bob signed up by Google, with neither, when he opens the form of a payment, then he is led to set one up; a client that sends his password all the same is refused, told the password is not set up. | [1.2](#step-up-1-2) | Implemented | `test_step_up` |
| <a id="step-up-1-7"></a>1.7 | end user | **I set up a proof by a fresh sign-in, as no proof is there to give.**<br>• The setup of a kind is protected by `AuthSignInGuard`: waived within `AUTH_STEP_UP_SIGN_IN_SECONDS` of the sign-in, by the password, by the provider again (`prompt=login` of OIDC); the sign-in the opening of the session, kept by it; past it, a proof the profile has, as every call; with none given, `SIGN_IN_REQUIRED`, the client knowing by the profile that it has none to give, signing the user in again, the session kept.<br>• So a stolen token sets up no proof of its own: it took a sign-in or a proof the thief has not.<br>• Example: given bob signed up by Google an hour ago, with no proof, when he sets one up, then he is asked to sign in again; he does, and sets it up. | [1.6](#step-up-1-6), [sessions.2.2](sessions.md#sessions-2-2) | Implemented | unit |
| <a id="step-up-1-8"></a>1.8 | operator | **I run the commands of the auth in the container of the application, and no proof is asked: the container is the trust.**<br>• Who holds the container holds the code, the configs, the storage: a proof asked there guards nothing, a line of Python goes round it. The command line in the container runs as `root` ([1.1](#step-up-1-1)), waived; what it does is recorded, by the caller, as ever ([activity.1.1](activity.md#activity-1-1)).<br>• A command line out of the container, on the laptop of an admin, calling the API, is a client as any ([1.5](#step-up-1-5)): its wrapper asks the proof and sends the call again, its user an end user.<br>• Example: given the project proving every call, when the operator removes bob from the admins on the command line of the container, then no proof is asked, and the record tells the operator did. | [1.1](#step-up-1-1) | Implemented | `test_step_up` |

### 2. A code asked by the call

A kind of a proof the server sends, a code by mail, by SMS: no code is
there before a call, and none is sent ahead, as no one knows yet what the
user will do, nor with what parameters; a code sent for every entity of a
list would prove any of them. The call itself asks it, so that the code is
bound to it, and the message tells what the user confirms, nothing else.

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="step-up-2-1"></a>2.1 | end user | **My call asks a code, it comes for that call, and proves it alone.**<br>• The call with `proof: AuthSendCodeProof(kind=...)`, the kind the profile has set up: the guard has the kind send its code, `BaseAuthSentProofVerifier.send()`, bound to the hash of the session, the full name of the operation and its parameters without the proof, computed by the server of the parameters, not of the request, the same over any transport; it answers `PROOF_CODE_SENT`, a step, not a failure, its details telling the kind.<br>• The message tells the operation, "the code to pay the order o4"; the same call with the code proves it, the kind finding the code by the hash computed again; a code of another call, of other parameters, is refused, `PROOF_REFUSED`.<br>• Example: given alice paying the order o4, when her call asks a code by mail, then a mail tells her it is for the payment of o4; the code pays o4, and refuses o5. | [1.2](#step-up-1-2) | Draft | — |
| <a id="step-up-2-2"></a>2.2 | end user | **A code too old, or tried out, I ask again.**<br>• A code past its life or its attempts is refused by `PROOF_EXPIRED`, so that the client asks a new one, the same call with `send_code`, not the same code again; a code used once is gone. How long a code lives, how many attempts, how many sends a profile has, are of its kind ([Q1](#open-questions)).<br>• Example: given a code sent ten minutes ago, its life five, when alice gives it, then she is told it expired, and asks a new one. | [2.1](#step-up-2-1) | Draft | — |

### 3. The PIN

A second secret of the profile, short, digits: a kind of a proof born of the
step-up, with no other owner, so that its unit is its verifier too,
`auth.step_up.pin`, no adapter: its secret, its policies, its operations, its
lock. Not a factor of a sign-in: of the same category as the password,
knowledge, it signs no one in and counts for no MFA. Kept as its hash by the
hashers of the password, salted and costly, as ten thousand PINs of four
digits are tried in no time once a hash leaks; being short, it holds by the
limit of its failures, counted by the profile, not by the session.

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="step-up-3-1"></a>3.1 | end user | **I set my PIN, apart from my password, and my profile tells it set up.**<br>• A project takes it in a slot of its step-up, `pin = Slot(AuthPinUnit)`; the core declares none, its metadata telling no PIN then.<br>• Digits alone, of the length its policies tell, 4 to 8 by default, `policies_set` of the PIN, as the password has its own ([password.2.1](methods/password.md#password-2-1)); the metadata tells them, in the kind `pin` of its `step_up`, so that a form checks before the call.<br>• Hashed by the hasher of its slot `hasher`, scrypt of the password by default ([password.1.6](methods/password.md#password-1-6)), verified in constant time; a hasher replaced verifies the old hashes no more, their users set their PINs again. Kept by the storage of the profiles, `pins`, with the count of its failures.<br>• `auth.grp_signed_in` grants the management of the own PIN, as the kinds of the project tell it, `get_signed_in_permissions()`: the group knows no slot of a project.<br>• Its setup is protected by `auth.step_up.setup`, `AuthSignInGuard` ([1.7](#step-up-1-7)): within minutes of the sign-in, else a proof the profile has; a PIN set again over one locked takes the same.<br>• The callers of the profile forgotten, its step-up in the profile changed, its hash too; recorded in the activity log ([activity.1.1](activity.md#activity-1-1)), the PIN never in it.<br>• Example: given bob signed up by the code of his email a minute ago, with no password, when he sets his PIN, then his profile tells `pin` set up, and a deletion asks it. | [1.7](#step-up-1-7) | Implemented | `test_step_up` |
| <a id="step-up-3-2"></a>3.2 | end user | **I change my PIN by the old one, or delete it by it.**<br>• The old PIN is the proof the change takes, as the old password is ([1.4](#step-up-1-4)): no guard of the project asked; a wrong one counted as a failure of a proof, a locked one refused.<br>• Deleted, the profile tells it no more; the callers forgotten; recorded.<br>• Example: given alice with a PIN, when she changes it giving the old one, then the next deletion takes the new one, and the old is refused. | [3.1](#step-up-3-1) | Implemented | unit |
| <a id="step-up-3-3"></a>3.3 | application | **A PIN guessed is locked after a few failures, so that its few digits hold.**<br>• The failures counted by the profile, in the storage, whatever the session or the client, `AUTH_STEP_UP_PIN_MAX_FAILURES`, 5 by default; over them the PIN is locked: a proof by it refused by `PROOF_LOCKED`, which a client tells from a wrong one, `PERMISSION_DENIED` still, the session kept.<br>• A right PIN resets the count; the lock recorded, and told by the profile, its kind `pin` locked, so that the client leads to set it again ([3.1](#step-up-3-1)) or to another kind.<br>• Example: given alice with a PIN, when five wrong PINs are given for her deletions, then the sixth, right, is refused as locked; she sets her PIN again after a sign-in, and proves by it. | [3.1](#step-up-3-1) | Implemented | unit |
| <a id="step-up-3-4"></a>3.4 | operator | **I reset the PIN of a profile, so that its user sets a new one.**<br>• By the flag `CAN_RESET` of `auth.step_up.pin`, granted by a group of the operators, over gRPC `ResetPin`, on the command line `auth step-up pin reset <uid>`, as `root`, its group of commands joined by the project with the PIN; the PIN dropped, never set by the operator; recorded, the callers forgotten.<br>• Example: given alice locked out of her PIN, when the operator resets it, then her profile tells no PIN, and she sets a new one. | [3.1](#step-up-3-1), [access.2.1](access.md#access-2-1) | Implemented | `test_step_up` |
| <a id="step-up-3-5"></a>3.5 | client | **I set, change and delete the PIN of my user, and prove by it, over gRPC and HTTP.**<br>• The kind of the contract: `PinProof { pin }`, the field `pin` of the `oneof` of `Proof`.<br>• The service `ingot_auth.api.step_up.pin.v1.Pin`: `SetOwnPin(pin, proof)`, `ChangeOwnPin(old, new)`, `DeleteOwnPin(pin)`, `ResetPin(profile_uid)`; over HTTP `POST /v1/ownPin:set`, `:change`, `:delete`, the operator's over gRPC alone.<br>• The metadata, its kind `pin` with its policy, the lengths; the profile, its kind `pin` set up, and whether it is locked.<br>• A PIN out of its policy refused by `PIN_INVALID`, `INVALID_ARGUMENT`, the policies broken told. | [3.1](#step-up-3-1)–[3.4](#step-up-3-4), [1.5](#step-up-1-5) | Implemented | `test_step_up` |

## Flows

A client, a web page, an app, a command line over the API, calls an
operation of the server, `PayOperation` of `shop.op_pay`; the transport
between them is left out: it maps a field of the `oneof` to its dataclass,
and an error of the proofs to `PERMISSION_DENIED`, 403, with its reason.
The guard asks, in its order: waived; has the profile a kind accepted; a
proof of a kind it has; right. Each answer a flow, the participants the
same in each.

Waived: open, `root`, or by a strategy of its own ([1.1](#step-up-1-1)):

```mermaid
sequenceDiagram
    participant Client
    participant Operation as PayOperation
    participant Guard as its guard
    Client->>Operation: Pay(o1)
    Operation->>Guard: prove(caller, binding, None)
    Note over Guard: waived: root, whatever the guard,<br/>any caller of AuthOpenGuard, or a strategy of its own
    Guard-->>Operation: waived
    Operation->>Operation: execute
    Operation-->>Client: paid
```

Given at once, a password, a PIN, a code of an app ([1.2](#step-up-1-2)):

```mermaid
sequenceDiagram
    participant Client
    participant Operation as PayOperation
    participant Guard as its guard
    participant Kind as a kind, in its space
    Note over Client: the request has proof, the PIN the default<br/>asks the PIN with the form
    Client->>Operation: Pay(o2, proof: {pin})
    Operation->>Guard: prove(caller, binding, proof)
    Guard->>Kind: verify(caller, proof, binding)
    Kind-->>Guard: right
    Operation->>Operation: execute
    Operation-->>Client: paid
```

Required, a client that did not know ([1.2](#step-up-1-2)):

```mermaid
sequenceDiagram
    participant Client
    participant Operation as PayOperation
    participant Guard as its guard
    Client->>Operation: Pay(o2)
    Operation->>Guard: prove(caller, binding, None)
    Guard-->>Client: 403 PROOF_REQUIRED, accepted: the kinds of the guard
    Note over Client: asks the user, the form kept
    Client->>Operation: Pay(o2, proof)
    Operation->>Operation: execute
    Operation-->>Client: paid
```

Refused ([1.2](#step-up-1-2)):

```mermaid
sequenceDiagram
    participant Client
    participant Operation as PayOperation
    participant Guard as its guard
    participant Kind as a kind, in its space
    Client->>Operation: Pay(o2, proof)
    Operation->>Guard: prove(caller, binding, proof)
    Guard->>Kind: verify(caller, proof, binding)
    Kind-->>Client: 403 PROOF_REFUSED, a failure counted
    Note over Client: asks again, the session kept
    Client->>Operation: Pay(o2, another proof)
    Operation->>Operation: execute
    Operation-->>Client: paid
```

None set up, then the setup by a fresh sign-in ([1.6](#step-up-1-6), [1.7](#step-up-1-7)):

```mermaid
sequenceDiagram
    participant Client
    participant Operation as PayOperation
    participant Guard as its guard
    participant Setup as the setup of a kind
    Note over Client: the profile has none of the kinds of the metadata<br/>leads to the setup, at the form
    Client->>Setup: set up a kind
    Setup-->>Client: 403 SIGN_IN_REQUIRED, no proof to give
    Note over Client: signs in again, by the provider
    Client->>Setup: set up a kind
    Setup-->>Client: set up
    Client->>Operation: Pay(o2, proof)
    Operation->>Guard: prove(caller, binding, proof)
    Guard-->>Operation: proved
    Operation->>Operation: execute
    Operation-->>Client: paid
```

A code asked by the call ([2.1](#step-up-2-1), [2.2](#step-up-2-2)):

```mermaid
sequenceDiagram
    participant Client
    participant Operation as DeleteTagOperation
    participant Guard as its guard
    participant Kind as a kind the server sends
    Note over Client: the request has proof, a code by mail the default
    Client->>Operation: DeleteTag(tag_uid=1, proof: {send_code: mail})
    Operation->>Guard: prove(caller, binding, send_code)
    Guard->>Kind: send(caller, binding, operation)
    Kind-->>Client: a mail: the code to delete the tag foo
    Guard-->>Client: 403 PROOF_CODE_SENT
    Note over Client: asks the code, the form kept
    Client->>Operation: DeleteTag(tag_uid=1, proof: {code})
    Operation->>Guard: prove(caller, binding, code)
    Guard->>Kind: verify(caller, code, binding)
    Kind-->>Guard: right, the code gone
    Operation->>Operation: execute
    Operation-->>Client: deleted
```

## API sketch

The prototype in [step-up/](step-up/) runs it, the password and a code by
mail as stand-ins of the kinds.

```python
# what a client gives: a kind given at once, or the ask of a code
@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthPasswordProof(AuthProof):
    password: str = dataclasses.field(repr=False)

@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthSendCodeProof(AuthProof):
    kind: type[AuthProof]  # AuthMailCodeProof

# a kind: an adapter of the unit where its secret lives, a slot of auth.step_up;
# a module a kind in step_up/verifiers/, its proof beside it
class BaseAuthProofVerifier[ProofType: AuthProof](Entity):
    def get_proof_type(self) -> type[ProofType]: ...
    async def is_configured(self, caller: Caller) -> bool: ...
    async def verify(self, caller: Caller, proof: ProofType, binding: str) -> None: ...

class BaseAuthSentProofVerifier[ProofType: AuthProof](BaseAuthProofVerifier[ProofType]):
    async def send(self, caller: Caller, binding: str, operation: str) -> None: ...

class AuthPasswordVerifier(BaseAuthProofVerifier[AuthPasswordProof]): ...  # of methods.password

# the guards, strategies
class BaseAuthProofGuard(Entity):
    async def prove(self, caller, operation, binding, proof) -> None: ...  # final: root, system
    async def _prove(self, caller, operation, binding, proof) -> None: ...  # the strategy

class AuthOpenGuard(BaseAuthProofGuard): ...       # the default, nothing asked
class AuthEveryCallGuard(BaseAuthProofGuard):      # a proof every call, by its type:
    # the verifier of the type at once, set up, verified; no other kind asked
    def _get_proof_types(self) -> tuple[type[AuthProof], ...]: ...  # the project's
class AuthSignInGuard(AuthEveryCallGuard): ...     # the setup of a kind

# the PIN: a kind born of the step-up, its unit its verifier, no adapter
class AuthPinUnit(BaseAuthProofVerifier[AuthPinProof], OperationsOwner, Unit):
    hasher = Slot(AuthScryptPasswordHasher)             # one of the password
    policies_set = AuthPinSetPolicies(AuthPinDigitsPolicy, AuthPinLengthPolicy)
    op_set_own = Factory(AuthProvedSetOwnPinOperation)  # by auth.step_up.setup
    op_change_own = Factory(AuthChangeOwnPinOperation)  # by the old PIN
    op_delete_own = Factory(AuthDeleteOwnPinOperation)  # by the PIN
    op_reset = Factory(AuthResetPinOperation)           # an operator, CAN_RESET

# the container of the feature: no logic of a check
class AuthStepUpUnit(Unit):
    default: Slot[BaseAuthProofGuard] = Slot(AuthOpenGuard)  # the guards
    setup = Slot(AuthSignInGuard)                            # the setup of a kind
    password = Slot(AuthPasswordVerifier)                    # the kinds, beside
    def get_verifiers(self) -> Mapping[type[AuthProof], BaseAuthProofVerifier[t.Any]]: ...
    def get_verifier[P: AuthProof](self, kind: type[P]) -> BaseAuthProofVerifier[P] | None: ...

# the project, in one place
class AppStepUpUnit(AuthStepUpUnit):
    default = Slot(AuthEveryCallGuard)
    code = Slot(AuthMailCodeVerifier)  # a kind more, the metadata tells it

class AppAuthUnit(AuthUnit):
    step_up = Slot(AppStepUpUnit)

# a protected operation: a wrapper of an operation as it is
class PayOperation(BaseOperation[PayParameters, str]):  # as it was, its body in _run
    ...

@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ProvedPayParameters(PayParameters):
    proof: AuthProof | None = None

class ProvedPayOperation(BaseAuthProvedOperation[ProvedPayParameters, str]):
    def _get_wrapped_cls(self) -> type[PayOperation]:  # mypy: its parameters, its result
        return PayOperation

class ShopUnit(Unit):
    op_pay = Factory(ProvedPayOperation)  # the wrapper alone

# an exception: a guard in a slot of auth.step_up, taken by the operation
class AppPasswordGuard(AuthEveryCallGuard):
    def _get_proof_types(self) -> tuple[type[AuthProof], ...]:
        return (AuthPasswordProof,)

class AppStepUpUnit(AuthStepUpUnit):  # the one above, its exceptions beside
    by_password = Slot(AppPasswordGuard)

class AppProvedDeletePageOperation(ProvedDeletePageOperation):
    project: "AppProject"

    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.project.auth.step_up.by_password

class AppCmsPagesUnit(CmsPagesUnit):
    op_delete = Factory(AppProvedDeletePageOperation)
```

```proto
// ingot_auth/api/step_up/v1/step_up.proto
message Proof {
  oneof kind {
    SendCode send_code = 1;     // the call asks a code of a kind
    /* a field a kind, of the auth or of a contrib */
  }
}
message SendCode { string kind = 1; } // a field of the oneof, a code
// in the details of PERMISSION_DENIED, the fields of the oneof
message ProofRequired { repeated string accepted = 1; }
message ProofCodeSent { string kind = 1; }
message ProofNotConfigured { string kind = 1; }

// a protected request, of any service
message DeleteTagRequest {
  string tag_uid = 1;
  ingot_auth.api.step_up.v1.Proof proof = 2;
}
```

What is checked where: by mypy, the default slot holding a guard, the
kinds of the project being verifiers, the parameters of a protected
operation carrying a proof and being a dataclass, a proof a dataclass, a
verifier reading the fields of its own proof only; at run time, before the
operation runs, the guard: waived, then the kinds the profile has, then the
kind of the proof, then the proof, by its kind. `t.Any` is the type
argument of the kinds of the project alone: the protocol is invariant in
its proof, and the check of the kind ties the two.

`AuthProof` is a base, empty, not a union: mypy does not narrow
`type[ProofType]` of a type variable bound by a union, and a base leaves
the kinds open, a kind of a contrib a subclass more.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Spoofing | A stolen token used for a payment, an admin's action. | The proof of the operation, a secret or a device the thief has not ([1.2](#step-up-1-2)) |
| Spoofing | A stolen token sets up a proof of its own, then proves with it. | The setup by a fresh sign-in or a proof the profile has ([1.7](#step-up-1-7)). |
| Spoofing | A code sent for one call used for another, a payment of 10 confirming one of 1000. | The binding of the session, the operation, the parameters ([2.1](#step-up-2-1)). |
| Spoofing | A short code guessed. | One use, a few attempts, a short life, `PROOF_EXPIRED` past them ([2.2](#step-up-2-2)); the limits of its kind. |
| Spoofing | A stolen token, then the profile taken over by a change of its credentials. | The change of a secret by the old one ([1.4](#step-up-1-4)); a bind, an unbind, a factor proved every call ([1.3](#step-up-1-3)); the user told by mail. |
| Elevation of privilege | An operation of an addon forgets to verify. | The proof verified by the wrapper before the wrapped runs, its `_run` final; parameters without a proof refused by mypy; the unit declaring the wrapper alone, no factory of the wrapped to call around it. |
| Elevation of privilege | A proof of another kind passing. | Its kind checked first: `PROOF_REQUIRED` with the kinds accepted, no secret compared. |
| Denial of service | Codes sent over and over to a user's mailbox. | A code only by a call of a protected operation, of a profile that set the kind up; its sends limited by its kind ([Q1](#open-questions)). |
| Information disclosure | A secret, a code in the logs. | `repr=False` on the proof, the proof in a field, never a header; a refusal tells the kinds, never the secret. |

## Pre-mortem

- Every addon protects its operations by its own means: the base of a
  protected operation and the contract's `Proof` are of the auth, small, the
  path of least resistance.
- Clients handle the refusal in every call: the refusal is an error of one
  shape, one wrapper of the transport handles it ([1.5](#step-up-1-5)).
- The project's proof is weakened by a unit that forgets the OWASP ones:
  the operations of the core on credentials prove every call unless the
  application says otherwise, in its code.

## Alternatives

- **A base of the operation, its body in `_run_proved`**, `_run` final:
  the body moved out of `_run` when an operation is protected; a wrapper
  of the operation as it is instead, created at its place by
  `create_entity` of ingots (the user, 2026-11-30).
- **A mixin first in the bases, its `_run` calling `super()`**: not final,
  so that a subclass overriding `_run`, or the mixin put after the
  operation, passes around the proof unseen.
- **The class of the wrapped as a `ClassVar`**: it holds no type
  variable, so mypy checks neither its parameters nor its result; a
  typed hook, `_get_wrapped_cls()`.
- **A call without a proof first, then the proof after the refusal**: a
  call more every time, the form waiting; the client asks the proof with
  the form, by its contract and the metadata, the refusal for a client
  that did not know.
- **A code sent after a refusal**, `SendProofCode(binding)`, the refused
  call kept pending by the server: a call more, a state more; the call
  itself asks the code.
- **A binding asked apart**, `POST /step-up/binding {class, uid}`: bound to
  an entity, not to the operation nor its parameters, a deletion and a
  change of the tag alike, a payment of 10 and of 1000 alike; no entity
  for a creation; the call itself, its parameters hashed (the user,
  2026-11-28).
- **Codes ahead**, one for each entity of a list: a code proving a group of
  calls; none before the call.
- **The second step as a call of its own**, `CompleteOperation(op_uid,
  proof)`, the parameters kept by the server: its answer untyped, the
  parameters stored; the same call again, its parameters bound by a hash.
- **A wrapper of a request**, `{data, proof}`: the shape of every protected
  request changed, an operation protected later breaking its clients, a
  `data` nested in the JSON; a flat field, the binding of the parameters
  but the proof.
- **A field of a proof in every message**: the feature tied to the whole
  API; a field added when an operation is protected breaks nothing.
- **The proof in a header**: none tells which operation asks it, and a
  secret in a header goes to the logs.
- **A 401 as RFC 9470 answers a step-up**: our clients take 401 for a token
  gone and sign out; 403, the session kept.
- **The kinds in slots of `auth.step_up`**, `auth.step_up.pin`: a container
  of the kinds, the password apart from its method; the kinds where their
  secrets live, `auth.step_up` referring to them (the user, 2026-11-28).
- **One kind of the project**, `default` a verifier: a profile without it,
  signed up by Google, has nothing to give; a guard over the kinds the
  project accepts, those the profile has asked.
- **One slot and configs naming the operations**: strings no one checks, a
  typo turning a protection off; slots, typed, instead (the user,
  2026-11-25).
- **One proof of a kind and a secret**, `AuthProof(kind=PIN, secret=...)`:
  a constant routing, the secret a string of any kind; a dataclass of each
  kind, the verifier typed by it (the user, 2026-11-26).

## Open questions

1. The kinds, each its own stories, as the PIN has ([3](#3-the-pin)): a
   code of an authenticator app, a code by mail or SMS
   ([factors](methods/factors.md)), the setup, the change, the lock of each;
   the mails of the changes of a PIN, as of the password.
2. A passkey, WebAuthn: its signature over a challenge the call asks,
   the binding in it; a kind the server sends whose "code" is a challenge.
3. A sign-in as a protected operation of its own: its second factor the
   same mechanism, `CreateSession` refused by `PROOF_REQUIRED`; the sign-in
   is built, so a direction, not this design.
4. The strategies of a guard beyond open and every call, each its own
   stories as the kinds: a window after the last proof of the session,
   `AuthFreshGuard`, a series of operations asked once, the proof binding
   no call; by the amount, by the risk of the call.
5. `root` telling which operator it is, rather than one `root`: for the
   record, not for a proof, as the container is the trust
   ([1.8](#step-up-1-8)); by a change of the API of the callers; a thought,
   not this design (the user, 2026-11-28).

## Slices

1. The proofs: `AuthProof`, `BaseAuthProofVerifier`, `AuthStepUpUnit`, the
   guards open and every call, `BaseAuthProvedOperation`,
   the errors, `Proof` of the contract and its mapping, the kinds in the
   metadata ([1.1](#step-up-1-1)–[1.6](#step-up-1-6)),
   the password a kind; its first consumer an operation of the game
   protected in a scenario. Built: ingot-auth #116, #117, #118; the
   deletions of the registries protected.
2. The setup of a kind and the PIN: `AuthSignInGuard`, the time of the
   sign-in the opening of the session ([1.7](#step-up-1-7)); `AuthPinUnit`,
   its storage, memory and MongoDB, its policies and lock, the error
   `PROOF_LOCKED` ([3.1](#step-up-3-1)–[3.4](#step-up-3-4)); then its
   contract and transports, the kind `pin` in the metadata and the profile
   ([3.5](#step-up-3-5)); then the game and the site set a PIN and prove by
   it. Built: ingot-auth #119, #120, #121.
3. A code asked by the call: `AuthSendCodeProof`, the binding,
   `PROOF_CODE_SENT`, `PROOF_EXPIRED` ([2.1](#step-up-2-1),
   [2.2](#step-up-2-2)), with its first kind.
4. The operations of the core on credentials protected every call
   ([1.3](#step-up-1-3)), with the bind and the factors that need them
   (slices 15, 16 of the auth).
