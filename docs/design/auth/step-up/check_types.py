"""
Runs the proofs as their actors meet them: a project with no proof, then one
proved every call, refused and sent again with a proof given as it is
or a code the call asks, a profile with none set up, a page proved with every
call, the change of a secret proved by the old one, the setup of the first
proof by a fresh sign-in, and what a client learns before its form is sent.
mypy refuses the lines the other file marks.
"""

import asyncio
from collections.abc import Awaitable

from app import (
    AppProject,
    DeletePageParameters,
    PayParameters,
    SetUpParameters,
    ShopUnit,
)
from auth_stub import (
    AuthProofCodeSentError,
    AuthProofExpiredError,
    AuthSendCodeProof,
    AuthMailCodeProof,
    AuthPasswordProof,
    AuthProject,
    AuthProofNotConfiguredError,
    AuthProofRefusedError,
    AuthProofRequiredError,
    AuthSignInRequiredError,
)
from ingots_stub import ROOT, Caller, Permissions, Slot, run

ALICE = Caller(uid="alice", permissions=Permissions())
BOB = Caller(uid="bob", permissions=Permissions())
PASSWORD = AuthPasswordProof(password="s3cret")


async def expect[ErrorType: Exception](
    kind: type[ErrorType], call: Awaitable[object]
) -> ErrorType:
    try:
        await call
    except kind as error:
        return error
    raise AssertionError(f"no {kind.__name__}")


class PlainProject(AuthProject):
    """An application that sets no proof: the default of the auth, none."""

    shop = Slot(ShopUnit)


async def main() -> None:
    # 1.1: no proof set, nothing asked, the field left empty
    plain = PlainProject()
    paid = await run(plain.shop.op_pay, PayParameters(order_uid="o1"), ALICE)
    assert paid == "paid o1"

    project = AppProject()
    auth = project.auth
    auth.methods.password.secrets["alice"] = "s3cret"
    auth.methods.code.emails["alice"] = "alice@example.com"
    auth.sessions.sign_in(ALICE)
    auth.sessions.sign_in(BOB)
    pay = project.shop.op_pay

    # 1.2: refused, told what the profile can give
    error = await expect(
        AuthProofRequiredError, run(pay, PayParameters(order_uid="o2"), ALICE)
    )
    assert error.accepted == (AuthPasswordProof, AuthMailCodeProof)
    wrong = AuthPasswordProof(password="wrong")
    await expect(
        AuthProofRefusedError,
        run(pay, PayParameters(order_uid="o2", proof=wrong), ALICE),
    )
    # the same call again, with the proof; the next one asks again
    await run(pay, PayParameters(order_uid="o2", proof=PASSWORD), ALICE)
    await expect(AuthProofRequiredError, run(pay, PayParameters(order_uid="o3"), ALICE))

    # 2.1: a code asked by the call itself, sent bound to it; another call,
    # or other parameters, refused
    send_mail = AuthSendCodeProof(kind=AuthMailCodeProof)
    sent = await expect(
        AuthProofCodeSentError,
        run(pay, PayParameters(order_uid="o4", proof=send_mail), ALICE),
    )
    assert sent.kind is AuthMailCodeProof
    [(email, operation, code)] = auth.methods.code.mailbox
    assert (email, operation) == ("alice@example.com", "shop.op_pay")
    by_mail = AuthMailCodeProof(code=code)
    await expect(
        AuthProofRefusedError,
        run(pay, PayParameters(order_uid="o5", proof=by_mail), ALICE),
    )
    await run(pay, PayParameters(order_uid="o4", proof=by_mail), ALICE)
    await expect(  # used once
        AuthProofRefusedError,
        run(pay, PayParameters(order_uid="o4", proof=by_mail), ALICE),
    )

    # 2.2: a code past its life, or tried out, expired: a new one asked
    await expect(
        AuthProofCodeSentError,
        run(pay, PayParameters(order_uid="o6", proof=send_mail), ALICE),
    )
    auth.sessions.now += 600
    late = AuthMailCodeProof(code=auth.methods.code.mailbox[-1][2])
    await expect(
        AuthProofExpiredError,
        run(pay, PayParameters(order_uid="o6", proof=late), ALICE),
    )

    # 1.1: root proves nothing
    assert await run(pay, PayParameters(order_uid="o5"), ROOT) == "paid o5"

    # 1.6: a profile with none of the proofs set up: led to set one up
    error_nc = await expect(
        AuthProofNotConfiguredError, run(pay, PayParameters(order_uid="o6"), BOB)
    )
    assert error_nc.configurable == (AuthPasswordProof, AuthMailCodeProof)

    # 1.3: a unit proves otherwise, by the password alone
    delete = project.pages.op_delete
    error = await expect(
        AuthProofRequiredError,
        run(delete, DeletePageParameters(page_uid="p1", proof=by_mail), ALICE),
    )
    assert error.accepted == (AuthPasswordProof,)
    await run(delete, DeletePageParameters(page_uid="p1", proof=PASSWORD), ALICE)

    # 1.4: the change of a secret proves by the old one, not by the project's
    # guard
    await auth.methods.password.change("alice", "s3cret", "n3w-s3cret")
    await expect(
        AuthProofRefusedError, auth.methods.password.change("alice", "s3cret", "x")
    )

    # 1.7: the setup of a proof: by a fresh sign-in, else by a proof the
    # profile has; with none, a sign-in again
    set_up = project.setup.op_set_up
    auth.sessions.sign_in(BOB)
    await run(set_up, SetUpParameters(), BOB)
    auth.sessions.now += 600
    await expect(AuthSignInRequiredError, run(set_up, SetUpParameters(), BOB))
    await expect(AuthProofRequiredError, run(set_up, SetUpParameters(), ALICE))
    auth.sessions.sign_in(BOB)
    await run(set_up, SetUpParameters(), BOB)

    # 1.5: what a client learns before its form is sent: protected by the
    # field of its request, the kinds of the project by the metadata
    assert "proof" in PayParameters.__dataclass_fields__
    assert auth.step_up.get_proof_types() == (AuthPasswordProof, AuthMailCodeProof)
    assert plain.auth.step_up.get_proof_types() == ()


asyncio.run(main())
