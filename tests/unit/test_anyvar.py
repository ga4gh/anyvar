"""Test anyvar methods"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from anyvar.anyvar import AnyVar, create_projector
from anyvar.core import metadata
from anyvar.storage import Storage


def test_create_timestamp_missing(anyvar_instance: AnyVar):
    """Test that timestamp creation works correctly, if timestamp is missing"""
    expected_ext_id = 1
    object_id = "ga4gh:VA.rQBlRht2jfsSp6TpX3xhraxtmgXNKvQf"

    anyvar_instance.get_object_extensions = Mock(return_value=[])
    anyvar_instance.put_extension = Mock(return_value=expected_ext_id)

    result = anyvar_instance.create_timestamp_if_missing(object_id)

    assert result == expected_ext_id
    anyvar_instance.get_object_extensions.assert_called_once_with(
        object_id, metadata.ExtensionName.CREATION_TIMESTAMP
    )
    anyvar_instance.put_extension.assert_called_once()


def test_create_timestamp_exists(anyvar_instance: AnyVar):
    """Test that create_timestamp_extension_if_missing works correctly, if extension exists"""
    object_id = "ga4gh:VA.rQBlRht2jfsSp6TpX3xhraxtmgXNKvQf"

    anyvar_instance.get_object_extensions = Mock(
        return_value=[
            metadata.Extension(
                object_id=object_id,
                name=metadata.ExtensionName.CREATION_TIMESTAMP,
                value="2025-12-04T14:13:41.521791+00:00",
            )
        ]
    )
    anyvar_instance.put_extension = Mock(return_value=None)

    result = anyvar_instance.create_timestamp_if_missing(object_id)

    assert result is None
    anyvar_instance.put_extension.assert_not_called()


@pytest.mark.ci_ok
def test_extension_ids(
    storage: Storage,
    alleles: dict,
    build_vrs_variant_from_dict_function,
):
    """Test that put_extension and create_timestamp_if_missing return extension IDs."""
    allele = build_vrs_variant_from_dict_function(
        alleles["ga4gh:VA.K7akyz9PHB0wg8wBNVlWAAdvMbJUJJfU"]["variation"]
    )
    storage.wipe_db()
    storage.add_objects([allele])
    av = AnyVar(
        translator=SimpleNamespace(dp=SimpleNamespace()),
        object_store=storage,
    )

    extension = metadata.Extension(
        object_id=allele.id,
        name="classification",
        value="pathogenic",
    )
    extension_id = av.put_extension(extension)
    assert isinstance(extension_id, int)
    duplicate_id = av.put_extension(extension)
    assert isinstance(duplicate_id, int)
    assert duplicate_id != extension_id

    timestamp_id = av.create_timestamp_if_missing(allele.id)
    assert isinstance(timestamp_id, int)
    assert timestamp_id not in {extension_id, duplicate_id}
    assert av.create_timestamp_if_missing(allele.id) is None


def test_create_projector_requires_literal_true(monkeypatch):
    """Projection is enabled only by setting ANYVAR_ENABLE_PROJECTION=true."""
    translator = SimpleNamespace(dp=SimpleNamespace())

    for value in ("1", "yes", "false", ""):
        monkeypatch.setenv("ANYVAR_ENABLE_PROJECTION", value)

        assert create_projector(translator) is None
