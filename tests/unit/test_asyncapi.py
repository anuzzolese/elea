import pytest

from api.asyncapi import (
    ASYNCAPI_VERSION,
    AsyncAPIMessage,
    AsyncAPIWebSocket,
    build_asyncapi_document,
    validate_asyncapi_document,
)


def _message(name: str):
    return AsyncAPIMessage(
        name=name,
        title=name,
        payload={"type": "object", "properties": {"value": {"type": "string"}}},
    )


def test_asyncapi_generator_builds_request_response_websocket_channel():
    document = build_asyncapi_document(
        {
            "example": AsyncAPIWebSocket(
                title="Example service",
                request=_message("ExampleRequest"),
                response=_message("ExampleResponse"),
                tags=("Example",),
                receive_operation_id="receiveExample",
                send_operation_id="sendExample",
            )
        },
        title="ELEA WS",
        version="1.0.0",
        server_host="example.org:8765",
        server_protocol="wss",
    )

    assert document["asyncapi"] == ASYNCAPI_VERSION
    assert document["info"] == {"title": "ELEA WS", "version": "1.0.0"}
    assert document["servers"]["eleaWebSocket"]["host"] == "example.org:8765"
    assert document["servers"]["eleaWebSocket"]["protocol"] == "wss"
    assert document["channels"]["example"]["address"] == "/example"
    assert document["operations"]["receiveExample"]["action"] == "receive"
    assert document["operations"]["sendExample"]["action"] == "send"
    assert "ExampleRequest" in document["components"]["messages"]
    assert "ExampleResponse" in document["components"]["messages"]

    validate_asyncapi_document(document)


def test_asyncapi_validation_rejects_channel_without_request_and_response():
    document = {
        "asyncapi": ASYNCAPI_VERSION,
        "info": {"title": "ELEA", "version": "test"},
        "channels": {
            "broken": {
                "address": "/broken",
                "messages": {"request": {"$ref": "#/components/messages/Request"}},
            }
        },
        "operations": {},
        "components": {"messages": {"Request": {"payload": {"type": "object"}}}},
    }

    with pytest.raises(ValueError, match="request and response"):
        validate_asyncapi_document(document)


def test_asyncapi_validation_rejects_unknown_message_reference():
    document = {
        "asyncapi": ASYNCAPI_VERSION,
        "info": {"title": "ELEA", "version": "test"},
        "channels": {
            "broken": {
                "address": "/broken",
                "messages": {
                    "request": {"$ref": "#/components/messages/Missing"},
                    "response": {"$ref": "#/components/messages/Response"},
                },
            }
        },
        "operations": {},
        "components": {"messages": {"Response": {"payload": {"type": "object"}}}},
    }

    with pytest.raises(ValueError, match="unknown message"):
        validate_asyncapi_document(document)
