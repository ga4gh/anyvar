# AnyVar-ADR-001: Delegate variation translation, liftover, and projection to a configurable provider

**Date:** 2026-11-27

**Status:** Proposed

**Description:** During registration and search, AnyVar will use the Variation Normalizer by default to translate variant descriptions, lift alleles between assemblies, and project alleles onto the selected transcript. Teams may also supply their own provider.

---

## Context

**How AnyVar registers a description today**

```mermaid
flowchart LR
    D[Variant description] --> T[AnyVar Translator]
    T -->|translate| V[VRS-Python]
    V -->|VRS allele| A[AnyVar registration]
    A -->|assembly liftover| L[agct]
    A -->|optional projection| P[cool-seq-tool]
```

**The problem**

**Unclear separation of concerns.** AnyVar's primary responsibilities are the registration, lookup, and search of genetic variants (as stated in the docs). While these operations may require equivalent representations of a variant across assemblies, transcripts, and proteins, implementing the mapping logic itself introduces an additional responsibility that could be delegated to another service or library.

**Duplication of mapping logic.** AnyVar and the Variation Normalizer reuse many of the same underlying components, including agct and Cool-Seq-Tool, but maintain their own mapping workflows and decision-making logic. This increases maintenance effort and creates the potential for inconsistent results between the two projects.

**Limited configurability.** AnyVar does not provide a consistent mechanism for replacing translation and mapping implementations. While translation and projection are configurable, liftover is tightly coupled to AnyVar's registration and search workflows. Teams that require alternative liftover implementations or mapping policies must modify AnyVar itself.

**Alternatives considered**

1. **Retain AnyVar's existing mapping implementation.** Preserve current behavior, dependencies, and extension points without introducing architectural changes. This leaves all three identified problems unresolved.

1. **Make AnyVar's mapping implementations configurable.** Extend AnyVar's existing configuration mechanisms to support alternative liftover implementations and mapping policies. This addresses limited configurability but leaves AnyVar responsible for maintaining mapping logic and does not address duplication of logic across projects.

1. **Delegate mapping to the Variation Normalizer.** Delegate liftover and projection to the Variation Normalizer, establishing a clearer separation of concerns and enabling reuse of existing mapping logic. However, this couples AnyVar to a specific mapping implementation and limits flexibility.

1. **Introduce a configurable provider for translation and mapping (proposed).** Define a provider interface through which AnyVar delegates translation and mapping operations, with the Variation Normalizer serving as the default implementation. This addresses separation of concerns, logic reuse, and configurability, at the cost of defining and maintaining a provider interface and handling differences in provider capabilities.

---

## Decision

AnyVar will delegate translation and mapping to a configurable provider, keeping its core responsibilities focused on registration, lookup, and search.

AnyVar accepts existing GKM variation objects directly. It remains responsible for validating, storing, and indexing supported objects and their mappings. When translation, liftover, or projection is required during registration or search, AnyVar calls the configured provider. The default provider is `VariationNormalizerTranslator`. Teams can supply alternative providers without modifying AnyVar.

We expect the Variation Normalizer's mapping policies to cover most of AnyVar's needs. Where additional capabilities are needed, we can extend its existing workflows rather than implement them separately in AnyVar. For example, we could extend its projection workflow to accept a VRS allele and return projected alleles for registration. Its VCF-to-protein workflow already lifts GRCh37 inputs to GRCh38. For AnyVar, we could expose bidirectional liftover for VRS alleles and allow registration to request a round-trip check.

AnyVar rejects unsupported outputs and reports unresolved candidates without registering them. It records the input, warnings, policy choices, and provider and reference data versions outside identity-defining fields.

Registration retains the input allele and all successful mappings if a subsequent mapping operation fails. Categorical search returns any matches and reports when a search is incomplete, even when no matches are found.

Target the next major release. Switch the default after comparing allele IDs, stored mappings, and search results with current AnyVar behavior and documenting any intentional differences.

---

## Consequences

### Expected benefits

- AnyVar remains focused on registration, lookup, and search without owning the underlying translation and mapping logic.
- Mapping logic and policy changes can be maintained in the Variation Normalizer rather than independently across both projects.
- Standalone clients can lift or project an allele without registering it. Given the same allele, policy, software, and reference data, they should get the same lifted allele and transcript as AnyVar when using the same provider.
- Teams can override liftover, projection, or both without modifying AnyVar.
- Translation and mapping workflows can evolve and be tested independently of AnyVar's registry functionality.
- New mapping implementations can be introduced without changes to AnyVar's core registration and search workflows.

### Costs

- Teams who use the default provider must keep Variation Normalizer, Gene Normalizer, and their reference data compatible, even when running AnyVar in Docker.
- AnyVar must define, document, and maintain a stable provider interface as translation and mapping requirements evolve.
- The Variation Normalizer may require additional capabilities to support AnyVar's registration and search workflows.
- AnyVar must handle differences in provider capabilities, unsupported operations, and partial failures.

### Risks

**Mapping differences.** Both projects already use agct for liftover and Cool-Seq-Tool for transcript selection. Delegating mapping policy to Variation Normalizer can still change which mappings AnyVar accepts. For example, registration already requires an unambiguous round trip, while categorical search uses the forward lift alone. Applying the registration rule to search can exclude matches even with identical tools and reference data.

Before switching providers, compare registration and search results for ambiguous lifts, failed round trips, and transcript projections from both original and lifted alleles. Repeat these checks when a provider release changes mapping policy. Document intentional differences and decide whether stored mappings need reprocessing.

**Dependency failures.** Registration could fail if Gene Normalizer is unavailable or data versions are incompatible.

Document Docker setup and tested software and data versions. Verify that the adapter reports an unavailable dependency as a provider failure.

Test whether the Universal Transcript Archive (UTA) can handle gene and transcript lookups when callers omit gene annotations (aka see if we can make Gene Normalizer optional in Variation Normalizer). Compare allele IDs and transcript choices, and identify inputs that still need Gene Normalizer for interpretation.

---

## References

- [AnyVar](https://github.com/ga4gh/anyvar)
- [Variation Normalizer](https://github.com/cancervariants/variation-normalization)

---

## Additional Information

### Proposed provider interface

```mermaid
flowchart LR
    A[AnyVar registration and search] -->|requests translation or mapping| T[Configured provider]
    T -->|provided default| VN[Variation Normalizer]
    T -->|alternative| C[Custom provider]
```

Example of what this could look like:

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class MappingResult:
    """Outcome of one liftover request."""

    status: Literal["success", "invalid", "unsupported", "ambiguous", "inapplicable", "failed"]
    variations: tuple["SupportedVariation", ...] = ()
    mappings: tuple["VariationMapping", ...] = ()
    messages: tuple[str, ...] = ()

    @classmethod
    def unsupported(cls, operation: str) -> "MappingResult":
        """Report that the provider does not implement the requested operation."""
        return cls(status="unsupported", messages=(f"Provider does not support {operation}.",))


@dataclass(frozen=True)
class UnsupportedProjection:
    message: str


class Translator(ABC):
    """Translate descriptions, resolve sequence IDs, and map variation objects."""

    dp: "_DataProxy"  # Existing VRS data proxy used by VCF annotation and import

    # Existing method with a revised return type
    @abstractmethod
    def translate_variation(self, var: str, **kwargs) -> "TranslationResult":
        """Translate a variant description into candidate variation objects."""

    # Existing method
    @abstractmethod
    def translate_allele(self, var: str) -> "SupportedVrsVariation | None":
        """Translate an allele description into a normalized VRS object."""

    # Existing method
    @abstractmethod
    def get_sequence_id(self, accession_id: str) -> str:
        """Resolve a reference accession to its GA4GH sequence identifier."""

    # New method
    def liftover_allele(self, allele: "Allele", target_assembly: str) -> "MappingResult":
        """Return the lifted allele and its mapping after an unambiguous round trip."""
        return MappingResult.unsupported("liftover_allele")

    # New method
    def project_variation(self, variation: "SupportedVariation") -> "ProjectionResults | UnsupportedProjection":
        """Return transcript or protein projections and their mappings to the input."""
        return UnsupportedProjection("Provider does not support project_variation.")
```
