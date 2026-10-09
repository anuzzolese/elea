import json

import pytest

from api.api import (
    ComponentConfiguration,
    DataCollection,
    DataSource,
    MissingKeyInDictionary,
    Reference,
)


def test_component_configuration_reads_json_properties(tmp_path):
    config_path = tmp_path / "props.json"
    config_path.write_text(json.dumps({"endpoint": "http://example.org", "retries": 3}))

    configuration = ComponentConfiguration(str(config_path))

    assert configuration.get_property("endpoint") == "http://example.org"
    assert configuration.get_property("retries") == 3


def test_component_configuration_supports_typed_environment_overrides(tmp_path, monkeypatch):
    config_path = tmp_path / "props.json"
    config_path.write_text(json.dumps({
        "store.url": "http://localhost:7200",
        "RESTApp.port": 8000,
        "feature.enabled": False,
    }))

    monkeypatch.setenv("ELEA_STORE_URL", "http://graphdb:7200")
    monkeypatch.setenv("ELEA_RESTAPP_PORT", "9000")
    monkeypatch.setenv("ELEA_FEATURE_ENABLED", "true")

    configuration = ComponentConfiguration(str(config_path))

    assert configuration.get_property("store.url") == "http://graphdb:7200"
    assert configuration.get_property("RESTApp.port") == 9000
    assert configuration.get_property("feature.enabled") is True


def test_data_source_from_dict_builds_reference():
    source = DataSource.from_dict(
        {
            "id": "source-1",
            "filename": "data.csv",
            "uri": "https://example.org/data.csv",
        }
    )

    assert source.identifier == "source-1"
    assert source.filename == "data.csv"
    assert source.reference.uri == "https://example.org/data.csv"


@pytest.mark.parametrize("missing_key", ["id", "filename", "uri"])
def test_data_source_from_dict_requires_all_keys(missing_key):
    data = {
        "id": "source-1",
        "filename": "data.csv",
        "uri": "https://example.org/data.csv",
    }
    data.pop(missing_key)

    with pytest.raises(MissingKeyInDictionary) as exc_info:
        DataSource.from_dict(data)

    assert exc_info.value.key == missing_key


def test_data_collection_serialization_round_trip():
    collection = DataCollection(
        "collection-1",
        [
            DataSource(
                "source-1",
                "data.csv",
                Reference("https://example.org/data.csv"),
            )
        ],
    )

    serialized = json.loads(collection.serialize())
    restored = DataCollection.from_dict(serialized)

    assert serialized == {
        "data": [
            {
                "id": "source-1",
                "filename": "data.csv",
                "uri": "https://example.org/data.csv",
            }
        ]
    }
    # A collection reconstructed from transport data receives a fresh collection id,
    # while the data-source identity is preserved.
    assert len(restored.data_sources) == 1
    assert restored.data_sources[0].identifier == "source-1"
    assert restored.data_sources[0].reference.uri == "https://example.org/data.csv"
