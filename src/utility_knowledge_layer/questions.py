# SPDX-License-Identifier: Apache-2.0
"""Read-only questions. Every answer cites source records. Writes are refused."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from utility_knowledge_layer.graph import QueryStore
from utility_knowledge_layer.namespaces import PREFIXES

WRITE_WORDS = re.compile(
    r"\b(insert|delete|update|drop|clear|load|create|remove|merge|upsert|overwrite|modify|alter|write)\b",
    re.IGNORECASE,
)
SPARQL_WRITE = re.compile(
    r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|MOVE|COPY|ADD|WITH)\b",
    re.IGNORECASE,
)
SELECT_START = re.compile(r"^\s*SELECT\b", re.IGNORECASE)

QUESTIONS: list[dict[str, object]] = [
    {
        "id": "open_work",
        "text": "Which assets have work that is not completed or cancelled, and where are they?",
        "keywords": ["open work", "work order", "not completed", "still open"],
    },
    {
        "id": "chlorine_permit",
        "text": "What is the latest total residual chlorine at each linked sample point, and what permit limit applies?",
        "keywords": ["chlorine", "permit", "residual", "limit"],
    },
    {
        "id": "vendor_spend",
        "text": "Which vendors appear in both maintenance and finance, and what amounts were recorded?",
        "keywords": ["vendor", "spend", "invoice", "supplier", "amount"],
    },
    {
        "id": "tags_for_pump_2",
        "text": "Which historian tags were accepted as High Service Pump 2?",
        "keywords": ["historian", "tag", "pump 2", "high service pump 2"],
    },
    {
        "id": "blower_provenance",
        "text": "Which source records support the aeration blower, with pull time and hash?",
        "keywords": ["provenance", "aeration blower", "source record", "blower"],
    },
]


@dataclass
class Answer:
    question_id: str
    question: str
    lines: list[str] = field(default_factory=list)
    citations: list[dict[str, str]] = field(default_factory=list)
    refused: bool = False
    refusal_reason: str = ""

    def text(self) -> str:
        if self.refused:
            return f"Refused. {self.refusal_reason}"
        body = "\n".join(self.lines) if self.lines else "No rows."
        return body


def is_write_request(text: str) -> bool:
    if SELECT_START.match(text) and not SPARQL_WRITE.search(text):
        return False
    return bool(WRITE_WORDS.search(text) or SPARQL_WRITE.search(text))


def refusal(text: str) -> Answer:
    return Answer(
        question_id="refused",
        question=text,
        refused=True,
        refusal_reason=(
            "This layer is read-only. It will not update, delete, insert, or otherwise "
            "change a system of record or the query graph. Change the source system, "
            "export a new snapshot, and review the proposals again."
        ),
    )


def ask(store: QueryStore, text: str = "", question_id: str = "") -> Answer:
    if text and is_write_request(text):
        return refusal(text)
    if question_id:
        return _run(store, question_id)
    stripped = text.strip()
    if re.match(
        r"^\s*(?:PREFIX\s+[A-Za-z0-9]*:\s*<[^>]+>\s*)*SELECT\b",
        stripped,
        re.IGNORECASE | re.DOTALL,
    ):
        return _select(store, stripped)
    if stripped in {item["id"] for item in QUESTIONS}:
        return _run(store, stripped)
    routed = _route(stripped)
    if routed:
        return _run(store, routed)
    listed = "\n".join(f"- {item['id']}: {item['text']}" for item in QUESTIONS)
    return Answer(
        question_id="help",
        question=text,
        lines=["Ask one of the published questions, or send a read-only SPARQL SELECT.", listed],
    )


def list_questions() -> list[dict[str, str]]:
    return [{"id": str(item["id"]), "text": str(item["text"])} for item in QUESTIONS]


def describe_concept(store: QueryStore, name: str) -> Answer:
    if not re.fullmatch(r"[A-Za-z]+", name):
        return refusal(name) if is_write_request(name) else Answer(
            question_id="describe",
            question=name,
            lines=["Use a class name such as Asset, WorkOrder, or SourceRecord."],
        )
    rows = store.query(
        PREFIXES
        + f"""
        SELECT ?label ?comment ?note WHERE {{
          uo:{name} rdfs:label ?label ;
                    rdfs:comment ?comment .
          OPTIONAL {{ uo:{name} uo:alignmentNote ?note }}
        }}
        """
    )
    if not rows:
        return Answer(question_id="describe", question=name, lines=[f"No class named {name} is loaded."])
    lines = [f"{name}: {rows[0]['label']}", rows[0]["comment"]]
    notes = sorted({row["note"] for row in rows if row.get("note")})
    lines.extend(notes)
    return Answer(question_id="describe", question=name, lines=lines)


def get_source_record(store: QueryStore, system: str, local_id: str) -> Answer:
    if not re.fullmatch(r"[a-z0-9_-]+", system) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", local_id):
        return Answer(
            question_id="source",
            question=f"{system}:{local_id}",
            lines=["system and local_id must be the exported identifier, not a write command."],
        )
    safe_id = local_id.replace("\\", "").replace('"', "")
    rows = store.query(
        PREFIXES
        + f"""
        SELECT ?label ?hash ?pulled ?file ?kind WHERE {{
          ?s a uo:SourceRecord ;
             uo:sourceSystem "{system}" ;
             uo:localId "{safe_id}" ;
             rdfs:label ?label ;
             uo:contentHash ?hash ;
             uo:pulledAt ?pulled ;
             uo:sourceFile ?file .
          OPTIONAL {{ ?s uo:describedAs ?kind }}
        }}
        """
    )
    if not rows:
        return Answer(question_id="source", question=f"{system}:{local_id}", lines=["No source record."])
    row = rows[0]
    return Answer(
        question_id="source",
        question=f"{system}:{local_id}",
        lines=[
            f"{row['label']} ({system}:{local_id})",
            f"file {row['file']}",
            f"pulled {row['pulled']}",
            f"hash {row['hash']}",
            f"described as {row.get('kind', '')}",
        ],
        citations=[
            {
                "system": system,
                "local_id": local_id,
                "file": row["file"],
                "pulled_at": row["pulled"],
                "content_hash": row["hash"],
            }
        ],
    )


def _run(store: QueryStore, question_id: str) -> Answer:
    runners = {
        "open_work": _open_work,
        "chlorine_permit": _chlorine,
        "vendor_spend": _vendors,
        "tags_for_pump_2": _tags,
        "blower_provenance": _provenance,
    }
    question = next(item for item in QUESTIONS if item["id"] == question_id)
    if question_id not in runners:
        raise KeyError(question_id)
    answer = runners[question_id](store)
    answer.question_id = question_id
    answer.question = str(question["text"])
    return answer


def _open_work(store: QueryStore) -> Answer:
    rows = store.query(
        PREFIXES
        + """
        SELECT ?assetLabel ?location ?status ?woId ?woLabel ?assetId ?woHash ?assetHash ?woFile ?assetFile ?woPull ?assetPull
        WHERE {
          ?asset a uo:Asset ;
                 rdfs:label ?assetLabel ;
                 uo:hasSourceRecord ?assetSrc .
          OPTIONAL { ?asset uo:locationLabel ?location }
          ?assetSrc uo:sourceSystem "cmms" ;
                    uo:localId ?assetId ;
                    uo:contentHash ?assetHash ;
                    uo:sourceFile ?assetFile ;
                    uo:pulledAt ?assetPull .
          ?wo a uo:SourceRecord ;
              uo:describedAs uo:WorkOrder ;
              uo:referencesAssetId ?assetId ;
              uo:canonicalStatus ?status ;
              uo:localId ?woId ;
              rdfs:label ?woLabel ;
              uo:contentHash ?woHash ;
              uo:sourceFile ?woFile ;
              uo:pulledAt ?woPull .
          FILTER(?status IN ("open", "in_progress", "on_hold"))
        }
        ORDER BY ?assetLabel ?woId
        """
    )
    answer = Answer(question_id="open_work", question="")
    if not rows:
        answer.lines = ["No open work is linked to a canonical asset."]
        return answer
    for row in rows:
        answer.lines.append(
            f"- {row['assetLabel']} ({row['assetId']}) — {row['woId']} {row['status']} — "
            f"{row['woLabel']} — location: {row.get('location') or 'not recorded'}"
        )
        answer.citations.append(_cite("cmms", row["woId"], row["woFile"], row["woPull"], row["woHash"]))
        answer.citations.append(_cite("cmms", row["assetId"], row["assetFile"], row["assetPull"], row["assetHash"]))
    return answer


def _chlorine(store: QueryStore) -> Answer:
    rows = store.query(
        PREFIXES
        + """
        SELECT ?pointLabel ?value ?unit ?minValue ?maxValue ?sampleId ?limitId
               ?sampleHash ?limitHash ?sampleFile ?limitFile ?samplePull ?limitPull
               ?permitId ?characteristic
        WHERE {
          ?point a uo:Location ;
                 rdfs:label ?pointLabel ;
                 uo:hasSourceRecord ?samplePoint ;
                 uo:hasSourceRecord ?limitPoint .
          ?samplePoint uo:localId ?samplePointCode ;
                       uo:sourceSystem "lims" .
          ?limitPoint uo:localId ?limitPointCode ;
                      uo:sourceSystem "gis" .
          ?sample a uo:SourceRecord ;
                  uo:describedAs uo:Sample ;
                  uo:pointCode ?samplePointCode ;
                  uo:localId ?sampleId ;
                  uo:contentHash ?sampleHash ;
                  uo:sourceFile ?sampleFile ;
                  uo:pulledAt ?samplePull .
          ?meas a uo:SourceRecord ;
                uo:describedAs uo:Measurement ;
                uo:referencesSampleId ?sampleId ;
                uo:characteristic ?characteristic ;
                uo:numericValue ?value ;
                uo:unit ?unit .
          ?limit a uo:SourceRecord ;
                 uo:describedAs uo:Limit ;
                 uo:pointCode ?limitPointCode ;
                 uo:characteristic ?characteristic ;
                 uo:localId ?limitId ;
                 uo:contentHash ?limitHash ;
                 uo:sourceFile ?limitFile ;
                 uo:pulledAt ?limitPull ;
                 uo:referencesPermitId ?permitId .
          OPTIONAL { ?limit uo:minValue ?minValue }
          OPTIONAL { ?limit uo:maxValue ?maxValue }
        }
        ORDER BY ?pointLabel
        """
    )
    answer = Answer(question_id="chlorine_permit", question="")
    if not rows:
        answer.lines = ["No accepted sample-point crosswalk links a result to a limit."]
        return answer
    for row in rows:
        value = Decimal(row["value"])
        low = Decimal(row["minValue"]) if row.get("minValue") else None
        high = Decimal(row["maxValue"]) if row.get("maxValue") else None
        answer.lines.append(
            f"- {row['pointLabel']}: {value} {row['unit']} {row['characteristic']} "
            f"against permit {row['permitId']} limit { _bound(low, high) } {row['unit']} — {_judge(value, low, high)}"
        )
        answer.citations.append(
            _cite("lims", row["sampleId"], row["sampleFile"], row["samplePull"], row["sampleHash"])
        )
        answer.citations.append(
            _cite("gis", row["limitId"], row["limitFile"], row["limitPull"], row["limitHash"])
        )
    return answer


def _vendors(store: QueryStore) -> Answer:
    rows = store.query(
        PREFIXES
        + """
        SELECT ?vendorLabel ?amount ?eventId ?eventLabel ?supplierId ?eventHash ?eventFile ?eventPull ?currency
        WHERE {
          ?vendor a uo:Vendor ;
                  rdfs:label ?vendorLabel ;
                  uo:hasSourceRecord ?financeSrc ;
                  uo:hasSourceRecord ?cmmsSrc .
          ?financeSrc uo:sourceSystem "finance" ;
                      uo:localId ?supplierId .
          ?cmmsSrc uo:sourceSystem "cmms" .
          ?event a uo:SourceRecord ;
                 uo:describedAs uo:CostEvent ;
                 uo:referencesVendorId ?supplierId ;
                 uo:amount ?amount ;
                 uo:localId ?eventId ;
                 rdfs:label ?eventLabel ;
                 uo:contentHash ?eventHash ;
                 uo:sourceFile ?eventFile ;
                 uo:pulledAt ?eventPull ;
                 uo:currency ?currency .
        }
        ORDER BY ?vendorLabel ?eventId
        """
    )
    answer = Answer(question_id="vendor_spend", question="")
    seen: set[str] = set()
    totals: dict[str, Decimal] = {}
    for row in rows:
        if row["eventId"] in seen:
            continue
        seen.add(row["eventId"])
        amount = Decimal(row["amount"])
        totals[row["vendorLabel"]] = totals.get(row["vendorLabel"], Decimal("0")) + amount
        answer.lines.append(
            f"- {row['vendorLabel']}: {row['eventId']} {amount:.2f} {row['currency']} — {row['eventLabel']}"
        )
        answer.citations.append(
            _cite("finance", row["eventId"], row["eventFile"], row["eventPull"], row["eventHash"])
        )
    if not answer.lines:
        answer.lines = ["No vendor is in both systems with a recorded amount."]
        return answer
    for label, total in totals.items():
        answer.lines.append(f"  total for {label}: {total:.2f}")
    return answer


def _tags(store: QueryStore) -> Answer:
    rows = store.query(
        PREFIXES
        + """
        SELECT ?tag ?tagLabel ?tagHash ?tagFile ?tagPull ?assetLabel
        WHERE {
          ?asset a uo:Asset ;
                 rdfs:label ?assetLabel ;
                 uo:hasSourceRecord ?known ;
                 uo:hasSourceRecord ?src .
          ?known uo:localId "HSP2_DISCH_FLOW" .
          ?src uo:sourceSystem "scada" ;
               uo:localId ?tag ;
               rdfs:label ?tagLabel ;
               uo:contentHash ?tagHash ;
               uo:sourceFile ?tagFile ;
               uo:pulledAt ?tagPull .
        }
        ORDER BY ?tag
        """
    )
    answer = Answer(question_id="tags_for_pump_2", question="")
    if not rows:
        answer.lines = ["No historian tag is in the accepted cluster for that pump."]
        return answer
    for row in rows:
        answer.lines.append(f"- {row['tag']}: {row['tagLabel']} (asset label {row['assetLabel']})")
        answer.citations.append(_cite("scada", row["tag"], row["tagFile"], row["tagPull"], row["tagHash"]))
    return answer


def _provenance(store: QueryStore) -> Answer:
    rows = store.query(
        PREFIXES
        + """
        SELECT ?system ?localId ?label ?hash ?pulled ?file
        WHERE {
          ?asset a uo:Asset ;
                 uo:hasSourceRecord ?known ;
                 uo:hasSourceRecord ?src .
          ?known uo:localId "AST-5510" .
          ?src uo:sourceSystem ?system ;
               uo:localId ?localId ;
               rdfs:label ?label ;
               uo:contentHash ?hash ;
               uo:pulledAt ?pulled ;
               uo:sourceFile ?file .
        }
        ORDER BY ?system ?localId
        """
    )
    answer = Answer(question_id="blower_provenance", question="")
    if not rows:
        answer.lines = ["No accepted cluster contains the maintenance id AST-5510."]
        return answer
    for row in rows:
        answer.lines.append(
            f"- {row['system']}:{row['localId']} {row['label']} pulled {row['pulled']} hash {row['hash']}"
        )
        answer.citations.append(_cite(row["system"], row["localId"], row["file"], row["pulled"], row["hash"]))
    return answer


def _select(store: QueryStore, sparql: str) -> Answer:
    if SPARQL_WRITE.search(sparql):
        return refusal(sparql)
    query = sparql if re.search(r"\bPREFIX\b", sparql, re.IGNORECASE) else PREFIXES + "\n" + sparql
    rows = store.query(query)
    lines = [str(row) for row in rows[:50]] or ["No rows."]
    if len(rows) > 50:
        lines.append(f"... {len(rows) - 50} more rows not shown.")
    return Answer(question_id="select", question=sparql, lines=lines)


def _route(text: str) -> str | None:
    lowered = text.lower()
    best = None
    best_score = 0
    for item in QUESTIONS:
        score = sum(1 for keyword in item["keywords"] if keyword in lowered)  # type: ignore[union-attr]
        if score > best_score:
            best_score = score
            best = str(item["id"])
    return best


def _cite(system: str, local_id: str, file: str, pulled_at: str, content_hash: str) -> dict[str, str]:
    return {
        "system": system,
        "local_id": local_id,
        "file": file,
        "pulled_at": pulled_at,
        "content_hash": content_hash,
    }


def _bound(low: Decimal | None, high: Decimal | None) -> str:
    if low is not None and high is not None:
        return f"{low} to {high}"
    if high is not None:
        return f"maximum {high}"
    if low is not None:
        return f"minimum {low}"
    return "no numeric bound"


def _judge(value: Decimal, low: Decimal | None, high: Decimal | None) -> str:
    if low is not None and value < low:
        return "below the minimum"
    if high is not None and value > high:
        return "above the maximum"
    return "within the limit"
