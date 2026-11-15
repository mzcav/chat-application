import pytest
#NEED to Install PyTest and FastAPI
#ServerTest.py is a 1-to-1 copy of server.py, used it mainly for personal convenience

from ServerTest import (
    InvalidUsernameException,
    UnavailableUserException,
    UserRegistry,
)


class FakeConnectionManager:
    def __init__(self, users=None):
        self.users = users or []

    def get_user_list(self):
        return self.users


@pytest.fixture
def registry():
    return UserRegistry(FakeConnectionManager())


@pytest.mark.parametrize(
    "username",
    [
        "abc",                 # minimum length
        "A" * 16,              # maximum length
        "user_1",
        "user-name",
        "123",
    ],
)
def test_user_valid_accepts_valid_names(registry, username):
    assert registry.user_valid(username) is True


@pytest.mark.parametrize(
    "username",
    [
        "ab",                  # too short
        "A" * 17,              # too long
        "has space",
        "name!",
        "éclair",
        "",
    ],
)
def test_user_valid_rejects_invalid_names(registry, username):
    with pytest.raises(InvalidUsernameException):
        registry.user_valid(username)


def test_user_valid_reports_length_error():
    registry = UserRegistry(FakeConnectionManager())

    with pytest.raises(InvalidUsernameException) as exc_info:
        registry.user_valid("ab")

    assert exc_info.value.code == "username_invalid_length"


def test_user_valid_reports_character_error():
    registry = UserRegistry(FakeConnectionManager())

    with pytest.raises(InvalidUsernameException) as exc_info:
        registry.user_valid("bad name")

    assert exc_info.value.code == "username_invalid_chars"


def test_user_available_accepts_name_not_in_use():
    registry = UserRegistry(FakeConnectionManager(["Alice"]))

    assert registry.user_available("Bob") is True


def test_user_available_rejects_name_in_use():
    registry = UserRegistry(FakeConnectionManager(["Alice"]))

    with pytest.raises(UnavailableUserException) as exc_info:
        registry.user_available("Alice")

    assert exc_info.value.code == "username_taken"