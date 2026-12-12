"""RAG evidence module. Lazy imports keep CLI execution clean."""
from typing import Any

__all__ = ['retrieve_knowledge', 'get_core_rules', 'format_context', 'build_modeling_context']


def __getattr__(name: str) -> Any:
    if name == 'build_modeling_context':
        from .integration import build_modeling_context
        return build_modeling_context
    if name in __all__:
        from . import retriever
        return getattr(retriever, name)
    raise AttributeError(name)
