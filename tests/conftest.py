from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from medapp.main import configure_app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=configure_app())
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
