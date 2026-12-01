from unittest.mock import Mock, patch

import pytest
import requests

from flightpulse.opensky import OpenSkyClient, OpenSkyRateLimitError, TokenManager


def response(payload, status_code=200, headers=None):
    item = Mock()
    item.status_code = status_code
    item.headers = headers or {}
    item.text = "{}"
    item.json.return_value = payload
    item.raise_for_status.return_value = None
    return item


@patch("flightpulse.opensky.requests.post")
def test_token_manager_caches_until_expiry(mock_post):
    mock_post.return_value = response({"access_token": "token-1", "expires_in": 1800})
    manager = TokenManager("client", "secret")
    assert manager.get_token() == "token-1"
    assert manager.get_token() == "token-1"
    mock_post.assert_called_once()


@patch("flightpulse.opensky.requests.post")
def test_token_manager_refreshes_after_invalidation(mock_post):
    mock_post.side_effect = [
        response({"access_token": "token-1", "expires_in": 1800}),
        response({"access_token": "token-2", "expires_in": 1800}),
    ]
    manager = TokenManager("client", "secret")
    assert manager.get_token() == "token-1"
    manager.invalidate()
    assert manager.get_token() == "token-2"


@patch("flightpulse.opensky.time.sleep")
def test_client_retries_transient_upstream_error(mock_sleep):
    manager = Mock()
    manager.get_token.return_value = "token"
    client = OpenSkyClient(manager, max_retries=2)
    client.session.get = Mock(side_effect=[response({}, 503), response({"states": []})])
    assert client.states_all() == {"states": []}
    mock_sleep.assert_called_once_with(1)


def test_client_refreshes_once_after_401():
    manager = Mock()
    manager.get_token.side_effect = ["expired", "fresh"]
    client = OpenSkyClient(manager)
    client.session.get = Mock(side_effect=[response({}, 401), response({"states": []})])
    assert client.states_all() == {"states": []}
    manager.invalidate.assert_called_once()
    assert client.session.get.call_args_list[0].kwargs["headers"]["Authorization"] == "Bearer expired"
    assert client.session.get.call_args_list[1].kwargs["headers"]["Authorization"] == "Bearer fresh"


def test_client_raises_rate_limit_with_retry_metadata():
    manager = Mock()
    manager.get_token.return_value = "token"
    client = OpenSkyClient(manager)
    client.session.get = Mock(return_value=response({}, 429, {"X-Rate-Limit-Retry-After-Seconds": "30"}))
    with pytest.raises(OpenSkyRateLimitError) as error:
        client.states_all()
    assert error.value.retry_after == "30"


def test_state_query_repeats_icao24_parameters():
    manager = Mock()
    manager.get_token.return_value = "token"
    client = OpenSkyClient(manager)
    client.session.get = Mock(return_value=response({"states": []}))
    client.states_all(icao24=["3c6444", "3e1bf9"])
    assert client.session.get.call_args.kwargs["params"]["icao24"] == ["3c6444", "3e1bf9"]
