"""Tests for sending routes to RabbitMQ."""

import json
from unittest.mock import patch

import pytest

from flowapp.output import Route, RouteSources, announce_route

ROUTE = Route(author="tester", source=RouteSources.UI, command="announce route 192.0.2.1/32")


@pytest.fixture
def rabbit_config(app):
    """Production-like RabbitMQ settings, the original config is restored after the test."""
    settings = {
        "TESTING": False,
        "EXA_API": "RABBIT",
        "EXA_API_RABBIT_HOST": "rabbit.example.com",
        "EXA_API_RABBIT_PORT": 5672,
        "EXA_API_RABBIT_VHOST": "/",
        "EXA_API_RABBIT_USER": "user",
        "EXA_API_RABBIT_PASS": "password",
        "EXA_API_RABBIT_QUEUE": "test_queue",
    }
    with patch.dict(app.config, settings):
        app.config.pop("EXA_API_RABBIT_QUEUE_DURABLE", None)
        yield app.config


def announce():
    """Announce ROUTE with a mocked connection and return the arguments of both channel calls."""
    with patch("flowapp.output.pika.BlockingConnection", autospec=True) as connection:
        announce_route(ROUTE)
    channel = connection.return_value.__enter__.return_value.channel.return_value
    channel.queue_declare.assert_called_once()
    channel.basic_publish.assert_called_once()
    return channel.queue_declare.call_args.kwargs, channel.basic_publish.call_args.kwargs


@pytest.mark.parametrize("value", [None, False])
def test_queue_is_not_durable_by_default(rabbit_config, value):
    if value is not None:
        rabbit_config["EXA_API_RABBIT_QUEUE_DURABLE"] = value

    declare, publish = announce()

    assert declare == {"queue": "test_queue", "durable": False}
    assert publish["properties"] is None


def test_durable_queue_gets_persistent_messages(rabbit_config):
    rabbit_config["EXA_API_RABBIT_QUEUE_DURABLE"] = True

    declare, publish = announce()

    assert declare == {"queue": "test_queue", "durable": True}
    assert publish["properties"].delivery_mode == 2


@pytest.mark.parametrize("durable", [False, True])
def test_message_goes_to_the_configured_queue(rabbit_config, durable):
    rabbit_config["EXA_API_RABBIT_QUEUE_DURABLE"] = durable

    _, publish = announce()

    assert publish["exchange"] == ""
    assert publish["routing_key"] == "test_queue"
    assert json.loads(publish["body"]) == {
        "author": "tester",
        "source": "UI",
        "command": "announce route 192.0.2.1/32",
    }
