"""Local-only document consistency checks. No certification or product scoring."""
from .core import check, compare, trace
from .formats import export_records, load_records

__version__ = "0.1.0"
__all__ = ["check", "trace", "compare", "load_records", "export_records"]
