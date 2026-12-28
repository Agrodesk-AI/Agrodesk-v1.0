import pytest
from fastapi import HTTPException

from app.main import app
from app.routers.auth import otp_factory
from app.schemas.auth import OtpRequestIn
from app.security.otp import generate_code
from scripts.seed_demo import FARMER, OWNER, demo_factory, require_demo_db


@pytest.mark.parametrize(
    ("environment", "target"),
    [
        ("production", "localhost/agrodesk_local_web"),
        ("local", "db.example.org/agrodesk_local_web"),
        ("local", "localhost/agrodesk"),
        ("local", "localhost/agrodesk_local_web?host=other"),
    ],
)
def test_demo_refuses_other_targets(environment: str, target: str) -> None:
    with pytest.raises(RuntimeError):
        require_demo_db(environment, "postgresql+asyncpg://" + target)


def test_local_accounts_are_distinct_and_normal_app_uses_random_codes() -> None:
    require_demo_db("local", "postgresql+asyncpg://127.0.0.1/agrodesk_local_web")
    choose = demo_factory({OWNER: "111111", FARMER: "222222"})
    assert choose(OtpRequestIn(phone=OWNER))() == "111111"
    assert choose(OtpRequestIn(phone=FARMER))() == "222222"
    with pytest.raises(HTTPException) as exc:
        choose(OtpRequestIn(phone="9999900003"))
    assert exc.value.status_code == 422
    with pytest.raises(ValueError):
        demo_factory({OWNER: "111111", FARMER: "111111"})
    assert otp_factory not in app.dependency_overrides
    assert otp_factory() is generate_code
