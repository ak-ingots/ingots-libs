"""
Runs the attributes as their actors meet them. The client reads the
metadata: what each flow and a step of a method take of it, the tags of
the marketing and the invite of the application among them, the attributes
of a profile a user owns. A sign-up by a link touches the marketing, the
analytics getting its values by their purposes, the country derived of the
address; without a consent the tags and the country are dropped, the invite
kept; the answer of a code tells it was filled in; a context invalid
refuses the flow, every attribute named, an address sent by the client not
taken. A user sets its name and avatar, a policy of the application and a
check of the catalogue refusing; the level refused it, the game setting it;
the support sets another's name, a user not; the birthdays of February
found by the read model of the application. mypy refuses the lines the
other file marks.
"""

import asyncio
import datetime

from app import ANALYTICS, BIRTHDAYS, AppProject
from auth_stub import (
    AttrPurpose,
    AuthAttrInvalidError,
    AuthAttrRefusedError,
    AuthContextInvalidError,
    AuthFlowParameters,
    AuthSetAttrParameters,
)
from ingots_stub import Caller, OperationMetadata, OperationPermissionsError, run
from marketing_stub import TOUCHES, MarketingTouch

ALL = frozenset(AttrPurpose)
NONE: frozenset[AttrPurpose] = frozenset()
IPHONE = {"device": "iPhone 18 Pro", "locale": "ru"}
TRANSPORT = {"ip": "10.0.0.1"}


async def main() -> None:
    project = AppProject()
    auth = project.auth
    profiles = auth.profiles

    # the metadata: each place, its attributes of the client; the profile
    metadata = auth.get_metadata()
    contexts = {p: [a.name for a in attrs] for p, attrs in metadata.contexts.items()}
    utm = ["auth.sign_up.context.utm_source", "auth.sign_up.context.utm_campaign"]
    assert contexts["auth.sign_up.context"] == [
        "auth.sign_up.context.device",
        "auth.sign_up.context.locale",
        *utm,
        "auth.sign_up.context.invite",
    ], contexts
    assert contexts["auth.sign_in.context"] == [
        "auth.sign_in.context.device",
        "auth.sign_in.context.locale",
        "auth.sign_in.context.utm_source",
        "auth.sign_in.context.utm_campaign",
    ], contexts
    assert contexts["auth.methods.email_code.ctx_answer"] == [
        "auth.methods.email_code.ctx_answer.autofilled"
    ], contexts
    assert [(a.name, a.kind) for a in metadata.profile] == [
        ("auth.profiles.display_name", "str"),
        ("auth.profiles.avatar", "str"),
        ("auth.profiles.level", "int"),
        ("auth.profiles.birthday", "date"),
    ], metadata.profile

    # a sign-up by a link: the marketing touched, the invite read
    async def sign_up(uid: str, given: dict[str, object], consent: frozenset[AttrPurpose]) -> None:
        parameters = AuthFlowParameters(
            profile_uid=uid, context=given, consent=consent, transport=TRANSPORT
        )
        await run(auth.sign_up.op_run, parameters, auth.get_caller())
        await project.events.join()

    link = {"utm_source": "facebook", "utm_campaign": "winter"}
    await sign_up("p:alice", {**IPHONE, **link, "invite": "BOB-FRIEND"}, ALL)
    assert TOUCHES == [
        MarketingTouch(
            profile_uid="p:alice", flow="sign_up", source="facebook", campaign="winter"
        )
    ], TOUCHES

    # no consent: the tags and the country dropped, the flow goes on
    await sign_up("p:bob", {**IPHONE, **link}, NONE)
    assert len(TOUCHES) == 1, TOUCHES

    # the analytics: by the purposes, the country derived of the address
    assert ANALYTICS == [
        ("sign_up", {"country": "BY", "utm_source": "facebook", "utm_campaign": "winter"}),
        ("sign_up", {}),
    ], ANALYTICS
    sign_in = AuthFlowParameters(
        profile_uid="p:alice",
        context={**IPHONE, "utm_source": "google"},
        consent=frozenset({AttrPurpose.ANALYTICS}),
        transport={"ip": "10.0.0.2"},
    )
    await run(auth.sign_in.op_run, sign_in, auth.get_caller())
    await project.events.join()
    assert ANALYTICS[-1] == ("sign_in", {"country": "PL"}), ANALYTICS

    # a step of a method takes its own context
    ctx_answer = auth.methods.email_code.ctx_answer
    answer = ctx_answer.take({"autofilled": True}, ALL)
    assert ctx_answer.autofilled.get(answer) is True

    # the context read, typed: the device must be, the invite may not
    context = auth.sign_up.context
    values = context.take({**IPHONE, "invite": "BOB-FRIEND"}, NONE, transport=TRANSPORT)
    assert context.device.get(values).startswith("iPhone")
    assert context.invite.get(values) == "BOB-FRIEND"
    assert context.ip.get(values) == "10.0.0.1"
    assert context.select(values, AttrPurpose.NECESSARY) == {
        "device": "iPhone 18 Pro",
        "ip": "10.0.0.1",
        "invite": "BOB-FRIEND",
    }

    # invalid: every attribute named; an address sent by the client not taken
    try:
        auth.sign_up.context.take(
            {"locale": 7, "invite": "lower", "ip": "6.6.6.6"}, ALL, transport={}
        )
        raise AssertionError("an invalid context taken")
    except AuthContextInvalidError as error:
        assert error.args == (
            "auth.sign_up.context",
            (
                "device: missing",
                "locale: not str",
                "ip: missing",
                "invite: refused by its check",
            ),
        ), error.args

    # a user sets its own name and avatar; a policy, a check refuse
    alice = auth.sign_in_as("p:alice")
    await run(profiles.display_name.op_set_own, "Alice", alice)
    await run(profiles.avatar.op_set_own, "https://cdn/a.png", alice)
    for factory, value, refused in (
        (profiles.display_name.op_set_own, "darn it", AuthAttrRefusedError),
        (profiles.display_name.op_set_own, " ", AuthAttrInvalidError),
        (profiles.avatar.op_set_own, "http://cdn/a.png", AuthAttrInvalidError),
        (profiles.display_name.op_set_own, 42, AuthAttrInvalidError),
    ):
        try:
            await run(factory, value, alice)
            raise AssertionError(f"{value!r} set")
        except refused:
            pass

    # the level: read by its user, set by the game alone
    try:
        await run(profiles.level.op_set_own, 99, alice)
        raise AssertionError("the level set by its user")
    except OperationPermissionsError:
        pass
    # the operation of a game won, its metadata: the level set by its code
    won = OperationMetadata(caller=auth.get_caller())
    await profiles.level.set_value("p:alice", 3, won)
    assert await run(profiles.op_get_own, None, alice) == {
        "display_name": "Alice",
        "avatar": "https://cdn/a.png",
        "level": 3,
    }

    # the support sets another's name; a user may not
    support = Caller(
        uid="support",
        permissions=profiles.display_name.permissions(
            profiles.display_name.permissions.flags.CAN_SET
        ),
    )
    named = AuthSetAttrParameters(profile_uid="p:bob", value="Bob")
    await run(profiles.display_name.op_set, named, support)
    try:
        await run(profiles.display_name.op_set, named, alice)
        raise AssertionError("another's name set by a user")
    except OperationPermissionsError:
        pass
    assert profiles.display_name.get_value("p:bob") == "Bob"

    # the birthdays of February: the read model of the application
    for uid, born in (
        ("p:alice", datetime.date(1990, 2, 14)),
        ("p:bob", datetime.date(1985, 2, 1)),
        ("p:carol", datetime.date(2000, 3, 8)),
    ):
        await run(profiles.birthday.op_set_own, born, auth.sign_in_as(uid))
    await run(profiles.birthday.op_set_own, datetime.date(1990, 3, 1), alice)
    await project.events.join()
    assert BIRTHDAYS[2] == {"p:bob"}, BIRTHDAYS
    assert BIRTHDAYS[3] == {"p:alice", "p:carol"}, BIRTHDAYS

    # kept natively, under the full names: a field of the document each
    assert auth.storage.documents["p:alice"] == {
        "auth.profiles.display_name": "Alice",
        "auth.profiles.avatar": "https://cdn/a.png",
        "auth.profiles.level": 3,
        "auth.profiles.birthday": datetime.date(1990, 3, 1),
    }, auth.storage.documents["p:alice"]


asyncio.run(main())
