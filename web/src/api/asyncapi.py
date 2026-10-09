"""AsyncAPI metadata and specification generation for ELEA WebSocket services.

ELEA registers WebSocket components centrally through ``ServiceRegistry``.  The
classes in this module let each WebSocket component describe its JSON request
and response next to the registration that exposes it.  The registry can then
generate an AsyncAPI 3.0 contract from the same metadata used by the running
application.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


ASYNCAPI_VERSION = "3.0.0"


@dataclass(frozen=True)
class AsyncAPIMessage:
    """Description of one JSON message exchanged on a WebSocket channel."""

    name: str
    title: str
    payload: Mapping[str, Any]
    summary: str | None = None
    description: str | None = None
    examples: tuple[Mapping[str, Any], ...] = ()
    content_type: str = "application/json"

    def as_component(self) -> dict[str, Any]:
        message: dict[str, Any] = {
            "name": self.name,
            "title": self.title,
            "contentType": self.content_type,
            "payload": dict(self.payload),
        }
        if self.summary:
            message["summary"] = self.summary
        if self.description:
            message["description"] = self.description
        if self.examples:
            message["examples"] = [dict(example) for example in self.examples]
        return message


@dataclass(frozen=True)
class AsyncAPIWebSocket:
    """Request/response contract for one ELEA WebSocket component."""

    request: AsyncAPIMessage
    response: AsyncAPIMessage
    title: str
    description: str | None = None
    tags: tuple[str, ...] = ()
    receive_operation_id: str | None = None
    send_operation_id: str | None = None


def _normalise_channel_name(path: str) -> str:
    name = path.strip("/") or "root"
    return name.replace("/", "_").replace("-", "_")


def _normalise_address(path: str) -> str:
    return "/" + path.strip("/")


def build_asyncapi_document(
    websocket_metadata: Mapping[str, AsyncAPIWebSocket],
    *,
    title: str = "ELEA WebSocket API",
    version: str = "development",
    description: str | None = None,
    server_host: str = "localhost:8765",
    server_protocol: str = "ws",
) -> dict[str, Any]:
    """Build an AsyncAPI 3.0 document for registered ELEA WebSocket services."""

    channels: dict[str, Any] = {}
    operations: dict[str, Any] = {}
    messages: dict[str, Any] = {}
    tags: set[str] = set()

    for path, metadata in websocket_metadata.items():
        channel_name = _normalise_channel_name(path)
        address = _normalise_address(path)

        request_component = metadata.request.name
        response_component = metadata.response.name

        if request_component in messages and messages[request_component] != metadata.request.as_component():
            raise ValueError(f"Conflicting AsyncAPI message component: {request_component}")
        if response_component in messages and messages[response_component] != metadata.response.as_component():
            raise ValueError(f"Conflicting AsyncAPI message component: {response_component}")

        messages[request_component] = metadata.request.as_component()
        messages[response_component] = metadata.response.as_component()

        channel: dict[str, Any] = {
            "address": address,
            "title": metadata.title,
            "servers": [{"$ref": "#/servers/eleaWebSocket"}],
            "messages": {
                "request": {"$ref": f"#/components/messages/{request_component}"},
                "response": {"$ref": f"#/components/messages/{response_component}"},
            },
        }
        if metadata.description:
            channel["description"] = metadata.description
        if metadata.tags:
            channel["tags"] = [{"name": tag} for tag in metadata.tags]
            tags.update(metadata.tags)

        channels[channel_name] = channel

        receive_id = metadata.receive_operation_id or f"receive_{channel_name}_request"
        send_id = metadata.send_operation_id or f"send_{channel_name}_response"

        operations[receive_id] = {
            "action": "receive",
            "summary": f"Receive {metadata.title} request",
            "channel": {"$ref": f"#/channels/{channel_name}"},
            "messages": [{"$ref": f"#/channels/{channel_name}/messages/request"}],
        }
        operations[send_id] = {
            "action": "send",
            "summary": f"Send {metadata.title} response",
            "channel": {"$ref": f"#/channels/{channel_name}"},
            "messages": [{"$ref": f"#/channels/{channel_name}/messages/response"}],
        }

    info: dict[str, Any] = {"title": title, "version": version}
    if description:
        info["description"] = description

    document: dict[str, Any] = {
        "asyncapi": ASYNCAPI_VERSION,
        "info": info,
        "defaultContentType": "application/json",
        "servers": {
            "eleaWebSocket": {
                "host": server_host,
                "protocol": server_protocol,
                "description": "ELEA WebSocket server used by Airflow workflow activities.",
            }
        },
        "channels": channels,
        "operations": operations,
        "components": {"messages": messages},
    }

    if tags:
        document["tags"] = [{"name": tag} for tag in sorted(tags)]

    return document


def validate_asyncapi_document(document: Mapping[str, Any]) -> None:
    """Validate the project-level invariants of ELEA's AsyncAPI contract."""

    if document.get("asyncapi") != ASYNCAPI_VERSION:
        raise ValueError(f"Expected AsyncAPI {ASYNCAPI_VERSION} document.")

    channels = document.get("channels")
    operations = document.get("operations")
    components = document.get("components", {})
    messages = components.get("messages", {}) if isinstance(components, Mapping) else {}

    if not isinstance(channels, Mapping):
        raise ValueError("AsyncAPI document must contain a channels mapping.")
    if not isinstance(operations, Mapping):
        raise ValueError("AsyncAPI document must contain an operations mapping.")
    if not isinstance(messages, Mapping):
        raise ValueError("AsyncAPI document must contain a message-components mapping.")

    operation_ids: set[str] = set()
    for operation_id, operation in operations.items():
        if operation_id in operation_ids:
            raise ValueError(f"Duplicate AsyncAPI operation id: {operation_id}")
        operation_ids.add(str(operation_id))

        if not isinstance(operation, Mapping):
            raise ValueError(f"AsyncAPI operation {operation_id!r} must be a mapping.")
        if operation.get("action") not in {"send", "receive"}:
            raise ValueError(f"AsyncAPI operation {operation_id!r} has an invalid action.")
        channel_ref = operation.get("channel", {}).get("$ref") if isinstance(operation.get("channel"), Mapping) else None
        if not channel_ref or not channel_ref.startswith("#/channels/"):
            raise ValueError(f"AsyncAPI operation {operation_id!r} must reference a channel.")

    for channel_name, channel in channels.items():
        if not isinstance(channel, Mapping):
            raise ValueError(f"AsyncAPI channel {channel_name!r} must be a mapping.")
        address = channel.get("address")
        if not isinstance(address, str) or not address.startswith("/"):
            raise ValueError(f"AsyncAPI channel {channel_name!r} must have an absolute address.")

        channel_messages = channel.get("messages")
        if not isinstance(channel_messages, Mapping) or set(channel_messages) != {"request", "response"}:
            raise ValueError(
                f"AsyncAPI channel {channel_name!r} must declare request and response messages."
            )

        for role, message_ref in channel_messages.items():
            ref = message_ref.get("$ref") if isinstance(message_ref, Mapping) else None
            prefix = "#/components/messages/"
            if not ref or not ref.startswith(prefix):
                raise ValueError(
                    f"AsyncAPI channel {channel_name!r} {role} must reference a component message."
                )
            component_name = ref[len(prefix):]
            if component_name not in messages:
                raise ValueError(
                    f"AsyncAPI channel {channel_name!r} references unknown message {component_name!r}."
                )
