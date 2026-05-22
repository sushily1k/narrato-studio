from dataclasses import dataclass


@dataclass
class User:
    id: str
    email: str
    name: str
    plan: str = "local"


LOCAL_USER = User(id="local", email="local@narrato.local", name="Local User", plan="local")


async def get_current_user() -> User:
    """v1 stub — always returns the local user. Replace with real auth in v2."""
    return LOCAL_USER
