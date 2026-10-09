from abc import abstractmethod

import pytest

from api.api import Component, ComponentInput, ServiceRegistry, WebSocketComponent


class ExampleConfiguration:
    def __init__(self, value="configured"):
        self.value = value


class ExampleService(Component):
    @abstractmethod
    def do_job(self, input: ComponentInput):
        raise NotImplementedError


class InvalidMultiInterface(Component):
    def do_job(self, input: ComponentInput):
        return input


def test_registry_registers_component_as_singleton():
    registry = ServiceRegistry()

    @registry.register(configuration=ExampleConfiguration, value="test")
    class ExampleServiceImpl(ExampleService):
        def do_job(self, input: ComponentInput):
            return self.configuration.value

    first = registry.get(ExampleService)
    second = registry.get(ExampleService)

    assert first is second
    assert first.do_job(None) == "test"
    assert registry.get_provider(ExampleService) is registry.get_services()["ExampleService"]


def test_registry_rejects_class_without_exactly_one_component_interface():
    registry = ServiceRegistry()

    with pytest.raises(RuntimeError, match="exactly one Component interface"):

        @registry.register(configuration=ExampleConfiguration)
        class InvalidImplementation(Component):
            def do_job(self, input: ComponentInput):
                return input


def test_registry_registers_and_resolves_websocket_by_path():
    registry = ServiceRegistry()

    @registry.register_web_socket(path="echo")
    class EchoSocket(WebSocketComponent):
        def __init__(self):
            pass

        def execute(self, message: bytes, *args, **kwargs) -> str:
            return message.decode("utf-8")

        def do_job(self, input: ComponentInput):
            return input

    socket = registry.get_websocket("/echo")

    assert socket.execute(b"hello") == "hello"
    assert registry.get_websocket("/echo?trace=1").execute(b"world") == "world"
    assert registry.get_websocket("/missing") is None
    assert "echo" in registry.get_websockets()
