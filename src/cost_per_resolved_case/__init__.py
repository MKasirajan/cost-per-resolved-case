"""Cost per resolved case: the unit cost of an AI-handled workflow.

cost per resolved case = (model calls + retrieval and tools + retries
                          + human review + rework)
                         / cases resolved and not reopened
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("cost-per-resolved-case")
except PackageNotFoundError:  # running from a source tree without installing
    __version__ = "0.0.0"

__all__ = ["__version__"]
