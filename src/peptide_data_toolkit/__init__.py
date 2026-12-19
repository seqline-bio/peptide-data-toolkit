"""Local-only document consistency checks. No certification or product scoring."""
from .core import check, compare, trace
from .formats import export_records, load_records, load_trace_records

__version__ = "0.2.1"
__all__ = ["check", "trace", "compare", "load_records", "load_trace_records", "export_records"]
