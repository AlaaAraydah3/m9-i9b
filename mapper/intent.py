"""Intent classifier — map NL question to a canonical ShapeId."""

import re
from .shapes import ShapeId

CUISINES = {
    "world", "asian", "chinese", "sichuan", "cantonese", "hunan",
    "japanese", "indian", "thai", "european", "italian", "tuscan",
    "sicilian", "french", "spanish", "americas", "mexican", "northamerican",
}
HIERARCHICAL_CUISINES = {
    "world", "asian", "chinese", "european", "americas",
}
INGREDIENTS = {
    "ginger", "garlic", "basil", "peppercorn", "chili", "orange",
    "turkey", "sage", "tomato", "corn", "lemongrass", "soy sauce",
    "sesame oil", "rice vinegar", "miso", "tofu", "mushroom", "carrot",
    "onion", "potato", "spinach", "zucchini", "eggplant", "lemon",
    "lime", "coconut milk", "cream", "butter", "olive oil", "flour",
    "sugar", "salt", "pepper", "cumin", "turmeric", "coriander",
    "cardamom", "cinnamon", "clove", "vanilla", "chocolate",
}
TECHNIQUES = {
    "wok", "braising", "steaming", "stir-frying", "deep-frying",
    "grilling", "baking", "roasting", "sauteing", "poaching",
    "smoking", "fermenting",
}

def _find_cuisine(q):
    for c in sorted(CUISINES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(c) + r"\b", q):
            return c
    return None

def _find_ingredient(q):
    for ing in sorted(INGREDIENTS, key=len, reverse=True):
        if re.search(r"\b" + re.escape(ing) + r"\b", q):
            return ing
    return None

def _find_technique(q):
    for tech in sorted(TECHNIQUES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(tech) + r"\b", q):
            return tech
    return None

def _is_hierarchical(cuisine):
    return cuisine is not None and cuisine in HIERARCHICAL_CUISINES

def detect_shape(question: str) -> ShapeId | None:
    q = question.lower().strip()
    has_but_not    = "but not" in q or "without" in q
    has_by_author  = bool(re.search(r"\bby author\b|\bby [A-Z]", question))
    has_use_ing    = bool(re.search(r"\buse\b|\bwith\b|\buses\b", q))
    has_ranked     = "ranked by popularity" in q or "most popular" in q
    has_under_min  = bool(re.search(r"\bunder\s+\d+\s*minutes?\b", q))
    has_ing_used   = "ingredients used in" in q
    has_authors_of = "authors of" in q
    has_any_subtype = "or any subtype" in q or "or any kind" in q
    has_opt_tagged  = "optionally tagged" in q
    has_require_tech = bool(re.search(r"\brequire\b|\brequires\b", q))

    cuisine    = _find_cuisine(q)
    ingredient = _find_ingredient(q)
    technique  = _find_technique(q)
    hier       = _is_hierarchical(cuisine)

    if has_but_not and ingredient:
        return ShapeId.Q14
    if has_any_subtype and ingredient:
        return ShapeId.Q13
    if has_opt_tagged:
        return ShapeId.Q15
    if has_authors_of and cuisine:
        return ShapeId.Q12
    if has_ing_used and cuisine:
        return ShapeId.Q11
    if has_under_min:
        return ShapeId.Q10
    if has_by_author and has_use_ing and ingredient:
        return ShapeId.Q8
    if has_by_author:
        return ShapeId.Q2
    if has_require_tech and technique:
        return ShapeId.Q7
    if has_ranked and cuisine:
        return ShapeId.Q9
    if hier and has_use_ing and ingredient:
        return ShapeId.Q6
    if cuisine and not hier and has_use_ing and ingredient:
        return ShapeId.Q5
    if hier and not has_use_ing:
        return ShapeId.Q4
    if cuisine and not hier and not has_use_ing:
        return ShapeId.Q3
    if has_use_ing and ingredient and not cuisine:
        return ShapeId.Q1
    return None
