"""Turns descriptions of medicines registered in Colombia into data.

`normalize("NORVAS 10 MG TABLETAS")` gives a `Normalized` with its active ingredients,
strengths and dosage form. These names, their fields and the values that they can have
are what a new version keeps, until the first number of the version changes. The other
modules make the lists and measure the rules, and can change at any time.
"""

from importlib.metadata import version

# Before the next import: the modules of the package read it from here.
__version__: str = version("colombia-medicines-normalizer")

from colombia_medicines_normalizer.normalizer import (
    Component,
    Normalized,
    normalize,
)

__all__ = ["Component", "Normalized", "__version__", "normalize"]
