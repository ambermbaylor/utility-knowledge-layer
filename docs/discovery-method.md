# Vocabulary discovery method

Version `deterministic-v1`. The same export produces the same proposals. No model is required.

Discovery reads `manifest.yaml` for the file list and the snapshot time. It does not read a crosswalk, and it does not write `ontology/`.

## What it proposes

| Kind | Meaning |
| --- | --- |
| `vocabulary_class` | A file's columns look like one ontology class. |
| `vocabulary_field` | A header looks like one property. |
| `vocabulary_value` | Source codes look like one canonical list, such as work-order status. |
| `entity_link` | Two asset or instrument rows look like the same thing. |
| `possible_link` | A weaker or ambiguous asset link. The demo's header tag is one of these. |
| `duplicate_vendor` | Two vendor names share a distinctive token. |
| `sample_point_link` | Two sample or limit points are the same place. |
| `relationship` | A located-at or refers-to link. Not identity. |
| `data_gap` | A dangling reference or a thing missing from one system. |
| `unresolved_mention` | Text names a kind of asset and not which one. |

Columns with no lexicon entry are listed as `unmapped_columns`. They are not accept/reject proposals.

## Asset score

Labels are lowercased. Punctuation becomes spaces. A small abbreviation list expands tokens (`wtr` water, `serv` service, `hs` high service, `ps` pump station, and a few more in `matchers.py`).

Each asset or historian tag gets a signature: equipment type, context (high service, raw water, aeration, effluent, emergency, secondary), index (`1`, `2`, `a`), and a header flag. A structured code such as `P-HS-02` or `PUMP_HS_2` can set those fields. Numeric indexes drop leading zeros, so `01` and `1` agree.

A pair is not proposed when the types differ, the indexes both exist and differ, the contexts both exist and differ, or either side is a header. Headers become one ambiguous `possible_link` instead of a guess.

Otherwise:

```text
confidence = 0.25 * string similarity
           + 0.20 * context score
           + 0.35 * index score
           + 0.20 * code score
```

String similarity is `difflib.SequenceMatcher` on the normalized labels. Context is 1 when both sides have the same context and 0.85 when only one side has it. Index is 1 when both sides have the same index and 0.7 when only one side has it. Code is 1 when both sides were parsed from a structured code, 0.8 when one side was, and 0.55 otherwise.

At or above 0.80 the kind is `entity_link`. From 0.55 up to 0.80 it is `possible_link`. Below that, no proposal.

## Vendors

Legal suffixes (`inc`, `co`, `company`, `llc`, and similar) are removed. Generic tokens (`pump`, `supply`, `service`, `electric`, `chemical`) do not count as a match by themselves. That is why Ferret Pump Service is not proposed as Fennel Pump Supply.

If the remaining Jaccard overlap is at least 0.66 and the names share a distinctive token:

```text
confidence = min(0.50 + 0.50 * jaccard, 0.97)
```

## Sample points

The point name, site name, and sample matrix outrank the point code. `EFFLUENT_01` is classified as finished water because the name, site, and matrix say so, and the evidence says the code was not trusted. Points in different systems with the same role are proposed as `sample_point_link` (0.90 when the labels also overlap, otherwise 0.82).

## What the demo steward does

`src/utility_knowledge_layer/policy.py` is a scripted reviewer for the fictional extract only:

- accept `entity_link`, `duplicate_vendor`, `sample_point_link`, and `relationship` at confidence 0.80 or above when the proposal is not ambiguous
- accept vocabulary proposals at 0.85 or above
- reject the single ambiguous proposal whose member is `HSP_HDR_PRESS`
- leave gaps and unresolved mentions open

Each of those decisions goes through `review accept` or `review reject`. The policy is not a license to auto-merge a real extract.

## Optional model

`--llm` calls an OpenAI-compatible chat endpoint only when both `UTILITY_ONTOLOGY_LLM_API_KEY` and `UTILITY_ONTOLOGY_LLM_BASE_URL` are set. The note it returns is evidence. It cannot accept a proposal. The demo does not set the flag.
