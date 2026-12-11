"""Define the reference assemblies AnyVar supports."""

from enum import StrEnum

from agct import Assembly


class ReferenceAssembly(StrEnum):
    """Supported reference assemblies, named as GRC releases"""

    GRCH38 = "GRCh38"
    GRCH37 = "GRCh37"

    def to_ucsc(self) -> Assembly:
        """Return the equivalent UCSC assembly name, as used by agct

        >>> ReferenceAssembly.GRCH37.to_ucsc()
        <Assembly.HG19: 'hg19'>

        :return: the agct ``Assembly`` for this reference assembly
        """
        return {
            ReferenceAssembly.GRCH38: Assembly.HG38,
            ReferenceAssembly.GRCH37: Assembly.HG19,
        }[self]
