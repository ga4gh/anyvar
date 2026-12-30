import re

import pytest
from agct import Assembly, Strand, get_converter
from ga4gh.vrs import models

from anyvar.anyvar import AnyVar
from anyvar.core.metadata import VariationMappingType
from anyvar.mapping import liftover
from anyvar.storage.base import Storage
from anyvar.translate.base import Translator

# Success Cases


@pytest.fixture(scope="session")
def allele_int_negative_grch38_variant(alleles: dict):
    return {
        "grch37": models.Allele(
            **alleles["ga4gh:VA.nmp-bzYpO00NYIqr3CaVF0ZH2ZpSj1ly"]["variation"]
        ),
        "grch38": models.Allele(
            **alleles["ga4gh:VA.Otc5ovrw906Ack087o1fhegB4jDRqCAe"]["variation"]
        ),
    }


@pytest.fixture
def allele_int_unknown_grch38_variant(alleles: dict):
    return {
        "grch37": models.Allele(
            **alleles["ga4gh:VA.J-gW7La8EblIdT1MfqZzhzbO26lkEH7D"]["variation"]
        ),
        "grch38": models.Allele(
            **alleles["ga4gh:VA.9gW_iJbQAIO3SIxJ9ACyAZA1X2lEgO39"]["variation"]
        ),
    }


@pytest.fixture
def allele_int_rle_grch37_variant(alleles: dict):
    return {
        "grch37": models.Allele(
            **alleles["ga4gh:VA.d6ru7RcuVO0-v3TtPFX5fZz-GLQDhMVb"]["variation"]
        ),
        "grch38": models.Allele(
            **alleles["ga4gh:VA.QiKnpRR8S7SPoUE-RMUJJbT-RS1akuHA"]["variation"]
        ),
    }


@pytest.fixture
def reversed_region_substitution(alleles: dict):
    return {
        "grch37": models.Allele(
            **alleles["ga4gh:VA.NM9bqoVpImTvOzvP8U1JyNCKlpqXf14O"]["variation"]
        ),
        "grch38": models.Allele(
            **alleles["ga4gh:VA.4WJcqfv-kVtOfKWZS07parBZvJcqCkZC"]["variation"]
        ),
    }


@pytest.fixture
def reversed_region_rle_deletion(alleles: dict):
    return {
        "grch37": models.Allele(
            **alleles["ga4gh:VA.PZnciDpPf8xyKWF7naQay8GTE77HpZ3L"]["variation"]
        ),
        "grch38": models.Allele(
            **alleles["ga4gh:VA.tI-7R411OS5oU55c5fZ-S9OtBSmF1M_v"]["variation"]
        ),
    }


@pytest.fixture
def reversed_region_insertion(alleles: dict):
    """Start and end are equal, so only the strand tells that the region is reversed"""
    return {
        "grch37": models.Allele(
            **alleles["ga4gh:VA.IYeWnOyqvcu1bhWiWVtMd6p2Hzu9N5x4"]["variation"]
        ),
        "grch38": models.Allele(
            **alleles["ga4gh:VA.uLBo1SrazXYO6c32C-UFCgiOEZsJHHLx"]["variation"]
        ),
    }


# Failure Cases
@pytest.fixture
def grch36_variant(alleles: dict):
    return {
        "variant": models.Allele(
            **alleles["ga4gh:VA.4dEsVNR2JC_ZiHsYSGZgariIUOfYl6a0"]["variation"]
        ),
        "error": liftover.UnsupportedReferenceAssemblyError(
            "Unable to get reference sequence ID for SQ.JY7UegcaYT-M0PYn1yDGQ_4XJsa-DsXq",
        ),
    }


@pytest.fixture
def unconvertible_grch37_variant(alleles: dict):
    return {
        "variant": models.Allele(
            **alleles["ga4gh:VA.qP-qtMJqKhTEJfpTdAZN9CoIFCRKv4kg"]["variation"]
        ),
        "error": liftover.CoordinateConversionFailureError(),
    }


@pytest.fixture
def unconvertible_grch38_variant(alleles: dict):
    return {
        "variant": models.Allele(
            **alleles["ga4gh:VA.5-m9wM6WTY5osPxLFg1_bITsOwSoMFui"]["variation"]
        ),
        "error": liftover.CoordinateConversionFailureError(),
    }


@pytest.fixture
def other_chromosome_variant(alleles: dict):
    return {
        "variant": models.Allele(
            **alleles["ga4gh:VA.BMjwj9EHdLCSdeUuyzchNP7upkWm8qUx"]["variation"]
        ),
        "error": liftover.CoordinateConversionFailureError(),
    }


# Cases where liftover should not be attempted
@pytest.fixture
def empty_variation_object():
    return {
        "variant": {},
        "error": None,
    }


@pytest.fixture
def invalid_variant():
    return {
        "variant": {
            "location": {
                "id": "ga4gh:SL.aCMcqLGKClwMWEDx3QWe4XSiGDlKXdB8",
                "end": 0,
                "start": -1,
                "sequenceReference": {
                    "refgetAccession": "SQ.ss8r_wB0-b9r44TQTMmVTI92884QvBiB",
                    "type": "SequenceReference",
                },
                "type": "SequenceLocation",
            },
            "state": {"sequence": "T", "type": "LiteralSequenceExpression"},
            "type": "UNSUPPORTED",
        },
        "error": None,
    }


# Cases where liftover should be successful
SUCCESS_CASES = [
    "allele_int_rle_grch37_variant",
    "allele_int_negative_grch38_variant",
    "allele_int_unknown_grch38_variant",
    "reversed_region_substitution",
    "reversed_region_rle_deletion",
    "reversed_region_insertion",
]

# Cases where liftover should be unsuccessful
FAILURE_CASES = [
    "grch36_variant",
    "unconvertible_grch37_variant",
    "unconvertible_grch38_variant",
    "other_chromosome_variant",
]

# Cases where liftover should not be attempted
NO_LIFTOVER_CASES = ["empty_variation_object", "invalid_variant"]


####################################################################################
## Tests for src/anyvar/mapping/liftover.py > 'get_liftover_variant' function ##
####################################################################################
@pytest.mark.parametrize("variant_fixture_name", SUCCESS_CASES)
@pytest.mark.ci_ok
def test_liftover_success(request: pytest.FixtureRequest, variant_fixture_name: str):
    fixture = request.getfixturevalue(variant_fixture_name)
    grch37 = fixture["grch37"]
    grch38 = fixture["grch38"]

    # 37 to 38
    lifted_over_variant_output = liftover.liftover_variant(grch37)
    assert lifted_over_variant_output == grch38

    # 38 to 37
    lifted_over_variant_output = liftover.liftover_variant(grch38)
    assert lifted_over_variant_output == grch37


@pytest.mark.parametrize("variant_fixture_name", FAILURE_CASES)
@pytest.mark.ci_ok
def test_liftover_failure(request, variant_fixture_name):
    fixture = request.getfixturevalue(variant_fixture_name)
    variant_input = fixture["variant"]
    expected_error = fixture["error"]
    with pytest.raises(
        type(expected_error),
        match=expected_error.args[0] if expected_error.args else None,
    ):
        liftover.liftover_variant(variant_input)


@pytest.mark.parametrize(
    ("chromosome", "grch37", "grch38", "strand"),
    [
        ("chr7", [140453135, 140453136], [140753335, 140753336], Strand.POSITIVE),
        ("chr1", [145416613, 145416614], [146018398, 146018399], Strand.NEGATIVE),
        ("chr1", [145416613, None], [None, 146018399], Strand.NEGATIVE),
    ],
)
@pytest.mark.ci_ok
def test_convert_range(chromosome: str, grch37: list, grch38: list, strand: Strand):
    """In a reversed region, the lower and the upper bound trade places"""
    converter = get_converter(Assembly.HG19, Assembly.HG38)
    result = liftover.convert_position(converter, chromosome, models.Range(grch37))
    assert result == (models.Range(grch38), strand)


@pytest.mark.parametrize(
    "position",
    [
        [13001386, 13001397],  # on different strands
        [13001487, 13001497],  # the same, and descending
        [148328576, 148328578],  # in different chains, and in the wrong order
        [144341821, 144341823],  # the same in a reversed region
    ],
)
@pytest.mark.ci_ok
def test_convert_range_refused(position: list):
    converter = get_converter(Assembly.HG19, Assembly.HG38)
    with pytest.raises(liftover.CoordinateConversionFailureError):
        liftover.convert_position(converter, "chr1", models.Range(position))


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (13001386, 13001397),
        (148328576, 148328578),
        (144341821, 144341823),
        (models.Range([144341811, 144341821]), models.Range([144341823, 144341833])),
    ],
)
@pytest.mark.ci_ok
def test_liftover_refused(reversed_region_substitution: dict, start, end):
    """Start and end would be on different strands, or in the wrong order"""
    variant = reversed_region_substitution["grch37"].model_copy(deep=True)
    variant.location.start = start
    variant.location.end = end
    with pytest.raises(liftover.CoordinateConversionFailureError):
        liftover.liftover_variant(variant)


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (
            models.LiteralSequenceExpression(sequence="ACGTRYKMBDHVSWN"),
            models.LiteralSequenceExpression(sequence="NWSBDHVKMRYACGT"),
        ),
        (models.LengthExpression(length=3), models.LengthExpression(length=3)),
    ],
)
@pytest.mark.ci_ok
def test_liftover_reversed_state(reversed_region_substitution: dict, state, expected):
    """Ambiguity codes have complements, too, and not every state has a sequence"""
    variant = reversed_region_substitution["grch37"].model_copy(deep=True)
    variant.state = state
    assert liftover.liftover_variant(variant).state == expected


######################################################################################################
## Tests for `src/anyvar/mapping/liftover.py > 'liftover_and_register_variant' ##
######################################################################################################
@pytest.mark.parametrize(
    "variant_fixture_name",
    SUCCESS_CASES,
)
@pytest.mark.parametrize(
    ("src_key", "dst_key"),
    [("grch37", "grch38"), ("grch38", "grch37")],
    ids=["37->38", "38->37"],
)
def test_liftover_mapping_success(
    request,
    variant_fixture_name,
    src_key: str,
    dst_key: str,
    storage: Storage,
    translator: Translator,
):
    fixture = request.getfixturevalue(variant_fixture_name)
    src = fixture[src_key]
    dst = fixture[dst_key]

    # ensure input is present in DB
    storage.add_objects([src])
    result = liftover.liftover_and_register_variant(src, storage, translator.dp)
    assert result == dst

    # mapping and lifted-over variant should be present
    mappings = list(
        storage.get_mappings(
            src.id, as_source=True, mapping_type=VariationMappingType.LIFTOVER_TO
        )
    )
    assert len(mappings) == 1
    assert mappings[0].dest_id == dst.id

    result = list(storage.get_objects(models.Allele, [dst.id]))
    assert len(result) == 1


@pytest.mark.parametrize(
    "variant_fixture_name",
    FAILURE_CASES,
)
def test_liftover_mapping_failure(
    request,
    variant_fixture_name,
    anyvar_instance: AnyVar,
    storage: Storage,
    translator: Translator,
):
    fixture = request.getfixturevalue(variant_fixture_name)
    variant_input = fixture["variant"]
    expected_error = fixture["error"]

    # ensure input is present in DB
    anyvar_instance.object_store.add_objects([variant_input])

    with pytest.raises(
        type(expected_error),
        match=re.escape(str(expected_error)),
    ):
        liftover.liftover_and_register_variant(variant_input, storage, translator.dp)
