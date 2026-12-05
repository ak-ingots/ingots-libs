# ingot-auth: the profile

A part of [the design of the auth](README.md). What the auth knows of a
user:

- **The profile itself**: its `uid`, what the rest of an application knows
  the user by, and the time it was created, by the sign-up.
- **Its identifiers**: a nickname, an email, a phone, an id at a provider,
  each `(kind, value)` bound to the uid, verified before it is stored ([methods.2.4](methods/README.md#methods-2-4), [2.5](methods/README.md#methods-2-5));
  **its secrets**: what verifies them, the hash of its one password
  ([password.1.2](methods/password.md#password-1-2)), a TOTP secret.
- **Its attributes**: the values that tell who a person is, a name to
  show, an avatar, a level, each a scalar managed by a unit of its own, in
  the code, no registry ([4](#4-the-attributes-of-a-profile)). The data of
  the domain of the application about its users are the application's.
- **Its permissions**: of [access](access.md), computed, not kept.
- **Its version**, raised by each change of it, and **its history**: what
  was done to it, when, by whom and why, the activity log of the auth
  filtered by the profile ([activity](activity.md)).

The client sees a part of it, the attributes and the permissions,
to build its interface ([1.3](#profile-1-3)); the user takes all of it out,
or has it deleted, by the GDPR.

Three things kept apart, as they are easily taken for one (the user,
2026-12-03):

| | What for | For example | Whose |
|---|---|---|---|
| an identifier | what a user signs in by | an email, a nickname, a phone | the identities, none required, a secret of the sign-in a client is never shown |
| an attribute of the profile | what is known of the user | a name shown, an avatar, a level | a unit of the profiles, in a slot, its value in the document of the profile ([4.1](#profile-4-1)) |
| an attribute of a context | what is known of a sign-in | a device, an IP, a country | a unit in a slot of the context of a flow, its value of the request ([sessions.5.1](sessions.md#sessions-5-1)) |

A nickname is an identifier, not a name to show: it is one while it
happens to be what a site shows; a site signing in by an email has nothing
to show but what its profile keeps.

## Stories

### 1. The profile and its values

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="profile-1-1"></a>1.1 | operator | **I register the tags and the attributes a profile may hold, each attribute with its type, and rename or delete them; the metadata gives them by their ids.**<br>• The services `Tags` and `Attrs` of `ingot_auth.profiles.tags.v1` and `ingot_auth.profiles.attrs.v1`: `Create`, `List`, `Rename`, `Delete`.<br>• Superseded (the user, 2026-12-05): an attribute of a profile is code, a unit managing its value, bound by a slot ([4.1](#profile-4-1)); the tags go, a need of them comes back as their four operations. | — | Abandoned | `test_operator` |
| <a id="profile-1-2"></a>1.2 | operator | **I set the tags and the values of the attributes of a profile.**<br>• The profile holds only its uid and its time today: its tags and the values of its attributes are kept apart, by the ids of their registries, in the storage of the profiles.<br>• `SetProfileTags(uid, tag_ids)` and `SetProfileAttrValues(uid, values)` of the service `Profiles` of `ingot_auth.profiles.v1` ([Q1](#profile-q1)), the whole set each, a script running them twice safely; `auth profiles tags set <uid> <tag>…` and `auth profiles attrs values set <uid> --value ID=VALUE`, a value read by the type of its attribute, under the registry it is of (the user, 2026-11-15); the flag `CAN_UPDATE` of `auth.profiles`, granted by `auth.profiles.grp_managers`. A tag or an attribute out of its registry is refused, a value of another type too.<br>• A change forgets the callers of the profile, as a change of its memberships does: the next reply tells a new hash ([1.3](#profile-1-3)).<br>• The storage of the values, `storage.profiles.values`, a document a profile in MongoDB; `AttrValue` moved to `ingot_auth.attrs.v1` first, apart (ingot-auth#56). The binding of the service is `AuthGrpcProfilesBinding`, that of the registries `AuthGrpcProfileRegistriesBinding`.<br>• Superseded (the user, 2026-12-05): the operations of each attribute, its flags, the support's `CAN_SET` ([4.2](#profile-4-2)). | [1.1](#profile-1-1) | Abandoned | `test_operator` |
| <a id="profile-1-3"></a>1.3 | client | **I get my profile, its tags, its attributes and my permissions, to build my interface, and learn when it changed, so that I show no button the server refuses.**<br>• The server is the truth; the profile a client holds is an aid to its interface, as the catalogue of the permissions is.<br>• The permissions are a part of the profile the client sees, as the tags and the attributes are.<br>• `GetOwnProfile` of the service `Profiles` gives the profile of the caller and its hash, by the flag `CAN_READ_OWN` of `auth.profiles`, granted by `auth.grp_signed_in` (the user, 2026-11-15), computed once, when the profile comes into the cache with the session ([sessions.2.4](sessions.md#sessions-2-4)), and carried by `AuthCaller`.<br>• Every reply carries the hash in the metadata of its transport, under one name for all, `ingot-auth-user-profile-hash` (the user, 2026-11-03): a header in HTTP, a key of the trailing metadata in gRPC. Not an `ETag`: that is of the resource of the reply. Lowercase with hyphens, as gRPC takes no other key and HTTP does not care; no `X-` (RFC 6648). The core gives the hash, each transport puts it where it puts such things.<br>• The client compares it with its own and asks for the profile again when it differs: a permission granted shows on the next reply, and one taken away hides its button before a refusal.<br>• A refusal, `PERMISSION_DENIED` or 403, stays the safety net: the client asks again on it.<br>• Example: given alice granted `CAN_MODIFY_ITEM`, or tagged `premium`, when her client makes any call, then the reply carries a new hash, the client asks for the profile and shows the button.<br>• `BaseAuthGrpcServicer`, which every servicer of a signed-in caller extends, the auth's and the application's, tells the hash in the trailing metadata of its replies: no interceptor, which sees no caller; a servicer open to anyone has no profile to tell (the prototype [own](own/), 2026-11-15).<br>• A push of the change, by a stream, later if ever: only for an interface that must change without any request.<br>• The hash is of the tags, the values of the attributes with their types and the permissions, computed when the caller is formed; a change of any forms it again. `AuthOwnProfile` gives them with it; the root has no profile.<br>• Changed (the user, 2026-12-05): the values are those of the attributes the caller may read its own, no tags ([4.1](#profile-4-1)). | [1.2](#profile-1-2), [sessions.2.2](sessions.md#sessions-2-2), [sessions.2.4](sessions.md#sessions-2-4), [access.1.1](access.md#access-1-1) | Implemented | `test_profile` |
| <a id="profile-1-4"></a>1.4 | end user | **I change the attributes of my profile the application lets me, my name, my birth date, and see the change on my next request.**<br>• Which attributes a user may write, the registry tells, or a permission of the attribute ([Q2](#profile-q2)).<br>• A value is checked by the type of its attribute, as one of an operator is; the tags stay of the operator.<br>• Superseded (the user, 2026-12-05): `op_set_own` of an attribute, what a user may its `CAN_SET_OWN`, of the attribute ([4.2](#profile-4-2)). | [1.2](#profile-1-2), [1.3](#profile-1-3) | Abandoned | — |
| <a id="profile-1-5"></a>1.5 | operator | **I find a profile by its uid, or by an identifier bound to it, and read it whole: its identifiers, its tags and attributes, its groups, its sessions.**<br>• An identifier by its kind and value, `(email, alice@example.com)`, as a method finds it.<br>• Changed (the user, 2026-12-05): no tags; the values of its attributes. | [1.1](#profile-1-1) | Draft | — |
| <a id="profile-1-6"></a>1.6 | operator | **I create a profile without a sign-up, a user imported, an account of a test, with its identifiers, tags and attributes; the user sets its password later.**<br>• An identifier an operator binds is taken as verified, or confirmed by its user first ([Q3](#profile-q3)).<br>• Changed (the user, 2026-12-05): no tags; the values of its attributes set by their operations. | [1.2](#profile-1-2), [methods.2.4](methods/README.md#methods-2-4) | Draft | — |
| <a id="profile-1-7"></a>1.7 | operator | **A profile has a version, raised by each change of it, and a change I make names the version I read: one made since by another operator is not overwritten, mine is refused as a conflict.**<br>• Optimistic: no lock; the operator reads the profile again and decides.<br>• The hash of [1.3](#profile-1-3) covers the permissions too, granted by the groups, not by the profile: whether it is built of the version ([Q4](#profile-q4)). | [1.2](#profile-1-2) | Draft | — |
| <a id="profile-1-8"></a>1.8 | operator | **I name the attributes in a tree, `address/city`, `address/zip`, and a client groups them by it.**<br>• A rule of the names, the registry flat, or a structure read and written by a branch ([Q5](#profile-q5)).<br>• Abandoned (the user, 2026-12-05): an attribute is a scalar; a structure, an address, is an entity of the application keyed by the profile, not the auth's. | [1.1](#profile-1-1) | Abandoned | — |

### 2. The history of a profile

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="profile-2-1"></a>2.1 | operator | **I see the history of a profile: what was done to it, when, by whom and why, a change of an operator with the reason it gave, the number of a task.**<br>• An entry a change: created, blocked, a password set, an identifier bound, a tag or an attribute set, a group joined; its time, its actor, the user itself, an operator by its uid, or the system, what it changed and its reason.<br>• The operator gives the reason with the call ([Q6](#profile-q6)); an application may require one.<br>• Written in the transaction of the change, so that no change goes without its entry: the activity log, [activity.1.3](activity.md#activity-1-3), the reason of an operator in its context once [Q6](#profile-q6) is answered.<br>• Not the events of [sessions.3.7](sessions.md#sessions-3-7): those are for the others to react to, the history for the operator to read. | [1.2](#profile-1-2) | Draft | — |

### 3. The data of a user, by the GDPR

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="profile-3-1"></a>3.1 | end user | **I take out all the auth keeps of me, in a file I can take elsewhere.**<br>• The profile, its identifiers, tags and attributes, the sessions with their attributes, the record of the sign-up, the history; no secret, not even its hash.<br>• Articles 15 and 20 of the GDPR. | [1.3](#profile-1-3), [2.1](#profile-2-1) | Draft | — |
| <a id="profile-3-2"></a>3.2 | end user | **I suspend my profile: it signs in no more, its sessions close, and after a grace period it is deleted, unless I come back.**<br>• How a user comes back within the grace period ([Q7](#profile-q7)). | [3.3](#profile-3-3), [sign-out.1.4](sign-out.md#sign-out-1-4) | Draft | — |
| <a id="profile-3-3"></a>3.3 | operator | **I delete a profile, by the request of its user or by the law: its data go, its identifiers are free again.**<br>• What of the history stays, and how long, the law tells ([Q8](#profile-q8)).<br>• Article 17 of the GDPR. | [2.1](#profile-2-1) | Draft | — |
| <a id="profile-3-4"></a>3.4 | application | **I set how long the closed sessions, the records of the sign-ups and the history are kept; the sweep deletes those older.**<br>• The retention [the threats of the sessions](sessions.md#threats) wait for. | [sessions.3.4](sessions.md#sessions-3-4) | Draft | — |

### 4. The attributes of a profile

An attribute of a profile is code, a unit of a module of its own, bound
by a slot of the profiles; its place, `auth.profiles.display_name`, is its
domain: its flags, the key of its value in the document of the profile,
the name of its event, its name in the metadata (the user, 2026-12-05). No registry: a
client changes for a new attribute anyway. The prototype is
[attrs/](attrs/), its consumers an application and an imagined addon of
the marketing, `check_types.py` running them, with the contexts of the
flows ([sessions.5](sessions.md#5-the-contexts-of-the-flows)).

| # | Actor | Story | Needs | Status | Coverage |
|---|---|---|---|---|---|
| <a id="profile-4-1"></a>4.1 | application | **I bind the attributes my users have, of the catalogue or of my own, and the metadata gives a client those its user owns.**<br>• The catalogue, `profiles/attrs/`: the name to show, bound by an application that wants it; the profiles have none of their own. The avatar later: a file, not a scalar, its upload and its store a design of their own (the user, 2026-12-05).<br>• An attribute is a scalar of a kind, `bool`, `int`, `decimal`, `datetime`, `date`, `str`, the parameter of its class, its purpose, its check of a value; kept natively, a field of a document of MongoDB, a column of SQL, under its full name, so that it is queried as itself.<br>• One of an application, `class AppLevelAttrUnit(BaseAuthProfileAttrUnit[int])`, its slot in its profiles; an addon's alike. | [1.3](#profile-1-3) | Implemented | `test_profile_attrs`, the metadata |
| <a id="profile-4-2"></a>4.2 | application | **I set who reads and who sets each attribute: a user its own, the support anyone's, the server alone a level.**<br>• The flags of its domain, `CAN_READ_OWN`, `CAN_SET_OWN`, `CAN_SET`, run by its operations, `op_get_own`, `op_set_own`, `op_set`, its API.<br>• What every signed-in user may of it, its hook `_get_signed_in_permissions()`, its own read and set by default; a level read alone. The support's `CAN_SET` granted by a group of the application.<br>• The server sets a value by the code of its operation, `set_value()`, the game won: no flag, no API. | [4.1](#profile-4-1), [access.1.1](access.md#access-1-1) | Implemented | `test_profile_attrs`, the level, the support |
| <a id="profile-4-3"></a>4.3 | application | **I change how an attribute of the catalogue is managed, a policy, a reaction, with no code of the auth changed.**<br>• A subclass in its slot, checked by its kind (ADR 0018): its policies, `policies`, operations that veto a value, the bad words, after its check; its listeners, `ev_changed`, of the value before and after; both typed by its kind, one of another refused by mypy.<br>• An attribute that needs a flow of its own, an email confirmed, is not an attribute: an identifier, its method. | [4.2](#profile-4-2) | Implemented | `test_profile_attrs`, the name |
| <a id="profile-4-4"></a>4.4 | application | **I find my users by a value, those born in February: by a read model of my own, not by a query of the auth.**<br>• A search or a segment over the users is not the auth's ([README](README.md#how-to-read-it)): a listener of `ev_changed` keeps what the application needs, where it needs it, a table, an index, a CRM.<br>• So is a structure, an address, a list of devices: an entity of the application keyed by the profile. | [4.3](#profile-4-3) | Implemented | `test_profile_attrs`, the event; the read model is the application's |
| <a id="profile-4-5"></a>4.5 | application | **I declare what of a profile its client gets with a sign-in, a name to greet it by, or nothing: the session profile.**<br>• Optional, empty by default: a site greeting "welcome, {display_name}" names the name, a game showing "my profile" nothing (the user, 2026-12-03).<br>• A projection: the values of the attributes named, never an identifier ([4.7](#profile-4-7)), and the permissions and the hash the caller has anyway ([1.3](#profile-1-3)); given with the result of a sign-in, read again when the hash of a reply differs.<br>• Kept with the caller in the cache and dropped with it: a frequent read of the same data, what the cache is for; the rest of the profile is not ([4.8](#profile-4-8)). Which attributes, and declared how ([Q9](#profile-q9)). | [4.1](#profile-4-1), [sessions.2.4](sessions.md#sessions-2-4) | Draft | — |
| <a id="profile-4-6"></a>4.6 | application | **I have every user give a value at a sign-up, a name to greet it by.**<br>• An attribute of the context of the sign-up, required, its value set into the attribute of the profile when the sign-up is done ([Q10](#profile-q10)); a sign-up without it refused, as the context refuses ([sessions.5.1](sessions.md#sessions-5-1)) (the user, 2026-12-03). | [4.1](#profile-4-1), [sessions.5.1](sessions.md#sessions-5-1) | Draft | — |
| <a id="profile-4-7"></a>4.7 | end user | **My email, my phone, by which I sign in, are never shown, nor spread over the caches, unless I or the application make a value of them to show.**<br>• An identifier is a secret of the sign-in: no session profile, no metadata, no reply but of the operator gives its value.<br>• An application wanting one shown keeps a value derived of it in an attribute of the profile, `a***@b.c`, of its own making ([Q11](#profile-q11)). | [4.5](#profile-4-5) | Draft | — |
| <a id="profile-4-8"></a>4.8 | client | **I read my whole profile, its attributes, my step-up, on the page of my profile, not on every sign-in.**<br>• `GetOwnProfile` stays as it is ([1.3](#profile-1-3)): a rare read, of the storage, never kept by the cache for itself (the user, 2026-12-03: "разгружая БД нагружаем кеш").<br>• A client that needs no more than the session profile never calls it on a sign-in. | [1.3](#profile-1-3), [4.5](#profile-4-5) | Implemented | `test_profile_attrs`, the own profile |

## Flows

The profile of the caller, and its change seen on any reply:

```mermaid
sequenceDiagram
    participant Client
    participant Server as any servicer
    participant Profile as Profiles servicer
    Client->>Profile: Profiles.GetOwnProfile(), Bearer token
    Profile-->>Client: {tags, attrs, permissions}, hash h1
    Note over Client: builds the interface, keeps h1
    Client->>Server: a call, Bearer token
    Server-->>Client: the result, ingot-auth-user-profile-hash: h2
    Note over Client: h2 is not h1
    Client->>Profile: Profiles.GetOwnProfile()
    Profile-->>Client: the profile again, h2
```

## API sketch

```proto
// ingot_auth/profiles/v1/profiles.proto, by ADRs 0009, 0011 and 0013
service Profiles {
  rpc GetOwnProfile(GetOwnProfileRequest) returns (GetOwnProfileResponse);
  rpc SetProfileTags(SetProfileTagsRequest) returns (SetProfileTagsResponse);
  rpc SetProfileAttrValues(SetProfileAttrValuesRequest)
      returns (SetProfileAttrValuesResponse);
}

message GetOwnProfileResponse {
  repeated uint32 tag_ids = 1;   // the ids of the registry of the tags
  // the values of the attributes, by their ids
  map<string, int32> permissions = 3;  // a mask per domain
  string hash = 4;
}
```

```python
profile = await profiles.GetOwnProfile(GetOwnProfileRequest(), metadata=auth)
reply, call = await shop.Buy.with_call(request, metadata=auth)
if dict(call.trailing_metadata())["ingot-auth-user-profile-hash"] != profile.hash:
    profile = await profiles.GetOwnProfile(GetOwnProfileRequest(), metadata=auth)
```

## Questions

1. <a id="profile-q1"></a>Answered: the service is named by the packages
   of the contracts, `Profiles` of `ingot_auth.profiles.v1`, its RPCs a
   verb then its subject, `GetOwnProfile`, `SetProfileTags` (ADRs 0011,
   0013), in place of `AuthUserProfile`; the message of the values of the
   attributes, `AttrValue` of `ingot_auth.sessions.attrs.v1` today, moves
   to a package of the attributes both import, `ingot_auth.attrs.v1`, with
   the values of a profile ([1.2](#profile-1-2)) (the user, 2026-11-15).
2. <a id="profile-q2"></a>Parked. Which attributes a user may write: a mark
   of the attribute in its registry, as a session attribute has its source,
   or a permission an attribute? Holds [1.4](#profile-1-4).
3. <a id="profile-q3"></a>Parked. An identifier an operator binds: verified
   as given, or confirmed by a code to its user first? Holds
   [1.6](#profile-1-6).
4. <a id="profile-q4"></a>Parked. The hash of the profile a client sees and
   the version: the hash of the version and the permissions, or each apart?
   Holds [1.7](#profile-1-7); [1.3](#profile-1-3) goes without it.
5. <a id="profile-q5"></a>Parked. The tree of the attributes: a rule of the
   names, `/` between the parts, the registry and the metadata flat, a
   client building the tree; or a structure the operations take by a
   branch? Holds [1.8](#profile-1-8).
6. <a id="profile-q6"></a>Parked. The reason of an operator: a field of the
   request of each change, or the metadata of the call, under one name for
   all, as the hash of the profile goes? Holds [2.1](#profile-2-1).
7. <a id="profile-q7"></a>Parked. A user back within the grace period: a
   sign-in restores the profile, asks first by a challenge, or the operator
   alone restores it? Holds [3.2](#profile-3-2).
8. <a id="profile-q8"></a>Parked. What stays of a profile deleted: its
   history without the data of the user, its uid kept so that no new
   profile takes it? Holds [3.3](#profile-3-3).
9. <a id="profile-q9"></a>Open. Which attributes the session profile
   gives, declared how: a hook of each attribute, as it tells what a
   signed-in user may of it, or a list of the application in one place?
   Holds [4.5](#profile-4-5).
10. <a id="profile-q10"></a>Open. The value of a sign-up into the
    attribute of the profile: a listener of the sign-up done, which the
    application writes, or a binding of the auth from an attribute of the
    context to one of the profile? A value of a provider, a name of Apple,
    comes the same way, an attribute of the context of its step. Holds
    [4.6](#profile-4-6).
11. <a id="profile-q11"></a>Open. A value derived of an identifier, a mask
    of an email: a listener of the application on the sign-up, setting an
    attribute of its own, or an attribute of the catalogue? Holds
    [4.7](#profile-4-7).
