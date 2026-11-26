"""toml-checker —— TOML 校验与摘要工具。"""
from .core import TOMLError, Violation, load_file, load_text, summary, validate

__version__ = "0.1.1"

__all__ = ["TOMLError", "Violation", "load_file", "load_text", "summary", "validate",
           "__version__"]
