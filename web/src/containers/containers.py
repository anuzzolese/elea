from typing import Type, TypeVar
from dependency_injector import containers, providers
from api.api import Component, ComponentConfiguration

ComponentType = TypeVar("ComponentType", bound="Component")
ConfigType = TypeVar("ConfigType", bound="ComponentConfiguration")



class ServiceContainer(containers.DynamicContainer):
    def __init__(self):
        super().__init__()
        self.services = {}

    def register_provider(
        self,
        name: str,
        component: Type[ComponentType],
        configuration: Type[ConfigType],
        **config_kwargs,
    ) -> None:
        config_provider = providers.Factory(
            configuration,
            **config_kwargs,
        )

        service_provider = providers.Singleton(
            component,
            configuration=config_provider,
        )

        setattr(self, name, service_provider)
        self.services[name] = service_provider