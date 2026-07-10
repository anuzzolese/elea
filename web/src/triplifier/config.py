# config.py
import json


class MappingConfiguration:
    def __init__(self, path="./triplifier/conf/props.json"):
        with open(path) as f:
            self._data = json.load(f)

    def get_property(self, name: str):
        return self._data[name]