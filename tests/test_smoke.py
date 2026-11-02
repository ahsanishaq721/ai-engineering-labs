import socket

import pytest

import ai_engineering_labs


def test_package_imports_and_has_a_version() -> None:
    assert ai_engineering_labs.__version__ == "0.1.0"


def test_default_tests_cannot_reach_the_network() -> None:
    # The guard in conftest.py replaces socket.connect, so this fails before any packet is sent.
    with pytest.raises(RuntimeError, match="Network access is blocked"):
        socket.socket().connect(("127.0.0.1", 9))


@pytest.mark.live
def test_live_marker_is_skipped_by_default() -> None:
    pytest.skip("No live lab exists yet; this placeholder only proves the marker is wired.")
