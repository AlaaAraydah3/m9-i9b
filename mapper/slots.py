"""Slot extraction."""
import re
import spacy
from .shapes import ShapeId

_nlp = None
def _get_nlp():
    global _nlp
    if _nlp is None:
        _nlp = spacy.load("en_core_web_sm")
    return _nlp

CUISINE_VOCAB = {
    "world":"World","asian":"Asian","chinese":"Chinese","sichuan":"Sichuan",
    "cantonese":"Cantonese","hunan":"Hunan","japanese":"Japanese","indian":"Indian",
    "thai":"Thai","european":"European","italian":"Italian","tuscan":"Tuscan",
    "sicilian":"Sicilian","french":"French","spanish":"Spanish","americas":"Americas",
    "mexican":"Mexican","northamerican":"NorthAmerican",
}
INGREDIENT_VOCAB = {k:k for k in [
    "ginger","garlic","basil","peppercorn","chili","orange","turkey","sage",
    "tomato","corn","lemongrass","soy sauce","sesame oil","rice vinegar","miso",
    "tofu","mushroom","carrot","onion","potato","spinach","zucchini","eggplant",
    "lemon","lime","coconut milk","cream","butter","olive oil","flour","sugar",
    "salt","pepper","cumin","turmeric","coriander","cardamom","cinnamon","clove",
    "vanilla","chocolate",
]}
TECHNIQUE_VOCAB = {k:k for k in [
    "wok","braising","steaming","stir-frying","deep-frying","grilling",
    "baking","roasting","sauteing","poaching","smoking","fermenting",
]}

def _find_cuisine(text):
    q = text.lower()
    for key in sorted(CUISINE_VOCAB, key=len, reverse=True):
        if re.search(r"\b" + re.escape(key) + r"\b", q):
            return CUISINE_VOCAB[key]
    return None

def _find_ingredient(text):
    q = text.lower()
    for key in sorted(INGREDIENT_VOCAB, key=len, reverse=True):
        if re.search(r"\b" + re.escape(key) + r"\b", q):
            return INGREDIENT_VOCAB[key]
    return None

def _find_technique(text):
    q = text.lower()
    for key in sorted(TECHNIQUE_VOCAB, key=len, reverse=True):
        if re.search(r"\b" + re.escape(key) + r"\b", q):
            return TECHNIQUE_VOCAB[key]
    return None

def _find_author(text):
    nlp = _get_nlp()
    doc = nlp(text)
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text
    m = re.search(r"by author\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)", text)
    if m: return m.group(1)
    m = re.search(r"\bby\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", text)
    if m: return m.group(1)
    return None

def extract_slots(question: str, shape: ShapeId) -> dict:
    q = question.lower()
    if shape == ShapeId.Q1:  return {"ingredient": _find_ingredient(question)}
    if shape == ShapeId.Q2:  return {"author": _find_author(question)}
    if shape == ShapeId.Q3:  return {"cuisine": _find_cuisine(question)}
    if shape == ShapeId.Q4:  return {"cuisine": _find_cuisine(question)}
    if shape == ShapeId.Q5:  return {"cuisine": _find_cuisine(question), "ingredient": _find_ingredient(question)}
    if shape == ShapeId.Q6:  return {"cuisine": _find_cuisine(question), "ingredient": _find_ingredient(question)}
    if shape == ShapeId.Q7:  return {"technique": _find_technique(question)}
    if shape == ShapeId.Q8:  return {"author": _find_author(question), "ingredient": _find_ingredient(question)}
    if shape == ShapeId.Q9:  return {"cuisine": _find_cuisine(question)}
    if shape == ShapeId.Q10:
        m = re.search(r"under\s+(\d+)\s*minutes?", q)
        return {"max_minutes": int(m.group(1)) if m else None}
    if shape == ShapeId.Q11: return {"cuisine": _find_cuisine(question)}
    if shape == ShapeId.Q12: return {"cuisine": _find_cuisine(question)}
    if shape == ShapeId.Q13: return {"ingredient": _find_ingredient(question)}
    if shape == ShapeId.Q14:
        for sep in ("but not", "without"):
            if sep in q:
                parts = q.split(sep, 1)
                return {"ingredient": _find_ingredient(parts[0]), "exclude_ingredient": _find_ingredient(parts[1])}
        return {}
    if shape == ShapeId.Q15: return {"technique": _find_technique(question)}
    return {}
