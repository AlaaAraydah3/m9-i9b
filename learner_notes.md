# Integration 9B — Learner Notes

## 1. Intents you handled and how you classified them

All 15 shapes are handled via a priority-ordered keyword/regex rule cascade over the lowercased question. Easy to discriminate: Q10 ("under N minutes") and Q15 ("optionally tagged") have unique surface phrases with no overlap. Q13 ("or any subtype") and Q14 ("but not") also have unambiguous markers and fire early in the cascade to prevent false matches.

The most ambiguous pair was Q5 vs Q6 — both match a cuisine name AND an ingredient with a "use" cue. The discriminator is whether the cuisine is in the `HIERARCHICAL_CUISINES` set (Asian, Chinese, European, Americas, World). For example, "Find Sichuan recipes that use ginger" classifies as Q5 (direct :OF_CUISINE match) because Sichuan is a leaf node, while "Find Chinese recipes that use ginger" classifies as Q6 ([:SUBCLASS_OF*0..] traversal) because Chinese has sub-cuisines (Sichuan, Cantonese, Hunan). Both questions contain a cuisine name and an ingredient, making the cuisine's position in the hierarchy the only discriminating signal.

Similarly, Q8 ("by author ... that use") must fire before Q2 ("by author") and Q1 ("use ingredient") because both sub-patterns are present in a Q8 question. The rule for Q8 checks for the conjunction of `has_by_author AND has_use_ing AND ingredient` before checking either condition alone.

## 2. A question that worked end-to-end

Question: `"Find recipes that use ginger but not garlic"`

- `detect_shape` returned: `ShapeId.Q14` — the rule `has_but_not AND ingredient` fired first, before any other ingredient or cuisine rule.
- `extract_slots` returned: `{"ingredient": "ginger", "exclude_ingredient": "garlic"}` — the question was split on "but not", then `_find_ingredient` was applied to each half independently.
- Compiled Cypher (from `CANONICAL_CYPHER[ShapeId.Q14]`):
  ```
  MATCH (r:Recipe)-[:USES_INGREDIENT]->(:Ingredient {name: $ingredient})
  WHERE NOT EXISTS {
    MATCH (r)-[:USES_INGREDIENT]->(:Ingredient {name: $exclude_ingredient})
  }
  RETURN r.name AS recipe
  ORDER BY r.name
  LIMIT 50
  ```
- Bound params: `{"ingredient": "ginger", "exclude_ingredient": "garlic"}`
- CLI output:
  ```
  python cli.py "Find recipes that use ginger but not garlic"
  {'recipe': 'Ginger Sesame Noodles'}
  {'recipe': 'Lemongrass Ginger Soup'}
  ...
  ```

## 3. A failure mode you diagnosed

During development, "Find Chinese recipes that use ginger" was initially misclassified as Q5 (direct cuisine match) instead of Q6 (hierarchical traversal). The bug was that "chinese" was not in the `HIERARCHICAL_CUISINES` set, so the Q6 branch never fired. Once "chinese" was added to `HIERARCHICAL_CUISINES`, the rule correctly routed to Q6 and the [:SUBCLASS_OF*0..] traversal returned recipes tagged with Sichuan, Cantonese, and Hunan cuisines in addition to Chinese directly.

For off-template questions, the pipeline raises `UnsupportedQueryError` with a message listing all 15 supported shapes. For example:

```
python cli.py "What is the most expensive ingredient?"
```

Output (stderr):
```
Question shape not supported: 'What is the most expensive ingredient?'
Supported shapes:
  - q1: Find recipes that use <ingredient>
  - q2: Find recipes by author <name>
  ...
```

This fail-loud behavior makes it immediately clear to the caller that no price-related shape exists in the mapper, and names the next engineering step: add a Q16 shape for price queries.

## 4. A design tradeoff between the deterministic mapper and the Tier 3 chain

**Prefer the deterministic mapper** when the input distribution is bounded and enumerable (as it is here: 15 question shapes over a 6-label schema), and when auditability is a hard requirement. Every row returned by the deterministic mapper is traceable to an exact Cypher path that a reviewer can read and audit — the white-box property is preserved end-to-end. Latency is also deterministic and sub-millisecond for the classification step, with no LLM inference cost. In regulated domains (medical, legal, financial) where every query result must be explainable, the deterministic mapper is the right choice.

**Prefer the Tier 3 LLM chain** when the input distribution is open-ended and cannot be fully enumerated in advance — for example, if users ask multi-hop conjunction questions across all six relationship types in arbitrary combinations, the template space explodes to hundreds of shapes. The LLM generalizes across that space without requiring a template author to enumerate every case. The trade-off is distribution-shift robustness: the LLM handles novel phrasings gracefully, but at the cost of non-deterministic output, higher latency (100ms–seconds per query vs sub-millisecond), and the operational risk of the LLM emitting unsafe Cypher — which is why the allowlist is a mandatory defense-in-depth layer even when the schema preamble instructs read-only output.