"""Tests for object extension endpoints in objects_router."""

from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient

from anyvar.translate.vrs_python import VrsPythonTranslator


@pytest.fixture(scope="module")
def translator():
    """Override translator to disable health check for CI tests"""
    return VrsPythonTranslator(disable_healthcheck=True)


@pytest.mark.ci_ok
def test_post_extension_returns_extension_id(
    restapi_client: TestClient,
    storage,
    alleles: dict,
    build_vrs_variant_from_dict_function,
):
    allele = build_vrs_variant_from_dict_function(
        alleles["ga4gh:VA.K7akyz9PHB0wg8wBNVlWAAdvMbJUJJfU"]["variation"]
    )
    storage.wipe_db()
    storage.add_objects([allele])

    response = restapi_client.post(
        f"/object/{allele.id}/extensions",
        json={"name": "clinvar_somatic_classification", "value": "Oncogenic"},
    )
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert data["extension_name"] == "clinvar_somatic_classification"
    assert data["extension_value"] == "Oncogenic"
    assert isinstance(data["extension_id"], int)

    second = restapi_client.post(
        f"/object/{allele.id}/extensions",
        json={"name": "clinvar_somatic_classification", "value": "Oncogenic"},
    )
    assert second.status_code == HTTPStatus.OK
    assert second.json()["extension_id"] != data["extension_id"]
