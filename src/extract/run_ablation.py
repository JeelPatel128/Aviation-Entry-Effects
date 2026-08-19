"""Runs the few-shot and few-shot+grounding prompt variants on the
100-document eval subset only (build plan: budget reasons). Zero-shot
results already exist (data/cache/sec_edgar/full_run_results.json,
filtered to the eval doc_ids) from the production full-corpus run, so
only 2 of the 3 ablation arms need a new Batch API call here.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from src.common.config import DATA_CACHE_DIR
from src.extract.ablation_prompts import PROMPT_VARIANTS
from src.extract.haiku_pilot import COMPETITIVE_STATEMENT_TOOL, MAX_TOKENS, MODEL, load_corpus_index
from src.extract.schema import build_user_message
from src.extract.verify import verbatim_span_is_grounded
from src.ingest.sec_edgar_client import download_filing_document, filing_document_url
from src.ingest.sec_section_extractor import extract_sections

load_dotenv()

RAW_FILING_DIR = Path("data/raw/sec_edgar")
ABLATION_DIR = DATA_CACHE_DIR / "sec_edgar" / "ablation"


def eval_doc_ids() -> set[str]:
    import csv
    with open("eval/to_label.csv") as f:
        return {row["doc_id"] for row in csv.DictReader(f)}


def prepare_ablation_requests(variant_name: str, system_prompt: str, doc_ids: set[str]) -> tuple[list[dict], dict]:
    corpus = load_corpus_index()
    corpus = [r for r in corpus if r["form"] in ("10-K", "10-Q")]
    corpus_by_id = {f"{r['iata']}_{r['accessionNumber']}": r for r in corpus}

    requests = []
    doc_meta = {}
    for doc_id in sorted(doc_ids):
        r = corpus_by_id[doc_id]
        url = filing_document_url(r["cik"], r["accessionNumber"], r["primaryDocument"])
        dest = RAW_FILING_DIR / f"{r['cik']}_{r['accessionNumber']}_{r['primaryDocument']}"
        download_filing_document(url, dest)
        with open(dest, encoding="utf-8") as f:
            html = f.read()
        sections = extract_sections(html, r["form"])
        user_msg = build_user_message(
            carrier=r["carrier_title"], fiscal_period=r["reportDate"],
            competition_text=sections.competition_text, mdna_text=sections.mdna_text,
        )
        requests.append({
            "custom_id": doc_id,
            "params": {
                "model": MODEL,
                "max_tokens": MAX_TOKENS,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_msg}],
                "tools": [COMPETITIVE_STATEMENT_TOOL],
                "tool_choice": {"type": "tool", "name": "record_competitive_statement"},
            },
        })
        doc_meta[doc_id] = {"combined_source_text": user_msg}
    return requests, doc_meta


def run_variant(variant_name: str, system_prompt: str, doc_ids: set[str]) -> list[dict]:
    import anthropic
    client = anthropic.Anthropic()

    requests, doc_meta = prepare_ablation_requests(variant_name, system_prompt, doc_ids)
    print(f"\n=== Running variant '{variant_name}': {len(requests)} requests ===")
    batch = client.messages.batches.create(requests=requests)
    print(f"Batch ID: {batch.id}")
    while True:
        batch = client.messages.batches.retrieve(batch.id)
        print(f"  status={batch.processing_status} counts={batch.request_counts}")
        if batch.processing_status == "ended":
            break
        time.sleep(10)

    results = []
    total_in = total_out = 0
    for entry in client.messages.batches.results(batch.id):
        cid = entry.custom_id
        if entry.result.type != "succeeded":
            results.append({"custom_id": cid, "status": entry.result.type})
            continue
        msg = entry.result.message
        total_in += msg.usage.input_tokens
        total_out += msg.usage.output_tokens
        tool_use = next((b for b in msg.content if b.type == "tool_use"), None)
        if tool_use is None:
            results.append({"custom_id": cid, "status": "no_tool_use"})
            continue
        extraction = tool_use.input
        grounded = verbatim_span_is_grounded(
            extraction.get("verbatim_span", ""), doc_meta[cid]["combined_source_text"],
            capacity_posture=extraction.get("capacity_posture"), pricing_posture=extraction.get("pricing_posture"),
        )
        results.append({
            "custom_id": cid, "status": "succeeded",
            "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens,
            "extraction": extraction, "verbatim_grounded": grounded,
        })

    cost = total_in / 1_000_000 * 0.50 + total_out / 1_000_000 * 2.50
    print(f"variant={variant_name}: {len(results)} results, tokens {total_in} in / {total_out} out, cost ${cost:.4f}")

    ABLATION_DIR.mkdir(parents=True, exist_ok=True)
    out_path = ABLATION_DIR / f"{variant_name}.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"Wrote {out_path}")

    with open(DATA_CACHE_DIR / "sec_edgar" / "spend_log.jsonl", "a") as f:
        f.write(json.dumps({
            "batch_id": batch.id, "n_requests": len(requests), "run": f"ablation_{variant_name}",
            "input_tokens": total_in, "output_tokens": total_out,
            "estimated_cost_usd": cost, "timestamp": time.time(),
        }) + "\n")

    return results


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set -- stopping.")
        raise SystemExit(1)
    doc_ids = eval_doc_ids()
    print(f"Eval subset: {len(doc_ids)} documents")
    for variant in ["few_shot", "few_shot_grounded"]:
        run_variant(variant, PROMPT_VARIANTS[variant], doc_ids)
