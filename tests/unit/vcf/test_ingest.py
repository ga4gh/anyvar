"""Test VCF ingest methods"""

from unittest.mock import Mock

import pytest

from anyvar.vcf.ingest import VcfRegistrar


@pytest.mark.ci_ok
def test_vcf_registrar_requires_anyvar_instance():
    """Test that creating a registrar without an AnyVar instance gives a clear error"""
    with pytest.raises(ValueError, match="requires an AnyVar instance"):
        VcfRegistrar(Mock())
