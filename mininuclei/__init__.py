"""Mini-Nuclei: a small, template-driven web scanner."""

from .engine import ScanOptions, scan
from .models import Match, Template
from .templates import TemplateError, load_templates

__version__ = "0.1.0"
__all__ = [
    "Match",
    "ScanOptions",
    "Template",
    "TemplateError",
    "load_templates",
    "scan",
    "__version__",
]
