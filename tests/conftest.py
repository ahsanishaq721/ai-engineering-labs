"""Shared test setup.

Rule 1 of this repo: default tests never touch the network. Every test that does not carry
`@pytest.mark.live` gets a socket guard, so an accidental real API call fails loudly instead
of costing money or flaking in CI.
"""

import socket

import pytest


@pytest.fixture(autouse=True)
def _block_network(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("live"):
        return

    def guard(*args: object, **kwargs: object) -> None:
        raise RuntimeError(
            "Network access is blocked in default tests. "
            "Inject a fake client, or mark the test @pytest.mark.live."
        )

    monkeypatch.setattr(socket.socket, "connect", guard)
