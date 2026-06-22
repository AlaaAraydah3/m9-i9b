"""Compile (shape, slots) -> (cypher, params). No f-string interpolation."""
from .shapes import CANONICAL_CYPHER, ShapeId

def compile_to_cypher(shape: ShapeId, slots: dict) -> tuple[str, dict]:
    template = CANONICAL_CYPHER[shape]
    return template, dict(slots)
