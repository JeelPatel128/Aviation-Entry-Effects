"""Module 5 full-corpus run: process every filing in corpus_index.json
through the Batch API, after the 10-document pilot has confirmed tokens
and cost are in line with expectations (build plan, Module 5: "mandatory
pilot before any full run"). Reuses the pilot's request-preparation and
verbatim-verification logic so the full run is built from the exact same
code path already validated, not a parallel reimplementation.
"""
from __future__ import annotations

import json
import os
import time

from dotenv import load_dotenv

from src.common.config import DATA_CACHE_DIR
from src.extract.haiku_pilot import (
    BATCH_INPUT_RATE_PER_MTOK,
    BATCH_OUTPUT_RATE_PER_MTOK,
    MODEL,
    load_corpus_index,
    prepare_requests,
)
from src.extract.verify import verbatim_span_is_grounded

load_dotenv()

FULL_RUN_RESULTS_PATH = DATA_CACHE_DIR / "sec_edgar" / "full_run_results.json"
SPEND_LOG_PATH = DATA_CACHE_DIR / "sec_edgar" / "spend_log.jsonl"


def run_full_corpus(exclude_custom_ids: set[str] | None = None) -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set -- stopping.")
        return

    import anthropic
    client = anthropic.Anthropic()

    corpus = load_corpus_index()
    # 10-K/10-Q only, matching the corpus target discussed in the build
    # plan and reported in PROGRESS.md Round 12 (258 filings) -- 8-Ks
    # were cataloged but not selected as an extraction source.
    corpus = [r for r in corpus if r["form"] in ("10-K", "10-Q")]
    print(f"Full corpus: {len(corpus)} filings (10-K/10-Q)")

    requests, doc_meta = prepare_requests(corpus)
    if exclude_custom_ids:
        requests = [r for r in requests if r["custom_id"] not in exclude_custom_ids]
        print(f"Excluding {len(exclude_custom_ids)} already-processed pilot docs -> {len(requests)} remaining")

    print(f"Submitting batch of {len(requests)} requests to {MODEL}...")
    batch = client.messages.batches.create(requests=requests)
    print(f"Batch ID: {batch.id}, status: {batch.processing_status}")

    while True:
        batch = client.messages.batches.retrieve(batch.id)
        print(f"  status={batch.processing_status} counts={batch.request_counts}")
        if batch.processing_status == "ended":
            break
        time.sleep(15)

    results = []
    total_input_tokens = 0
    total_output_tokens = 0
    n_rejected_verbatim = 0
    n_succeeded = 0
    n_failed = 0

    for entry in client.messages.batches.results(batch.id):
        custom_id = entry.custom_id
        meta = doc_meta.get(custom_id, {})
        if entry.result.type != "succeeded":
            n_failed += 1
            results.append({"custom_id": custom_id, "status": entry.result.type})
            continue
        msg = entry.result.message
        total_input_tokens += msg.usage.input_tokens
        total_output_tokens += msg.usage.output_tokens
        n_succeeded += 1

        tool_use = next((b for b in msg.content if b.type == "tool_use"), None)
        if tool_use is None:
            results.append({"custom_id": custom_id, "status": "no_tool_use"})
            continue
        extraction = tool_use.input
        source_text = meta.get("combined_source_text", "")
        grounded = verbatim_span_is_grounded(
            extraction.get("verbatim_span", ""), source_text,
            capacity_posture=extraction.get("capacity_posture"), pricing_posture=extraction.get("pricing_posture"),
        )
        if not grounded:
            n_rejected_verbatim += 1
        results.append({
            "custom_id": custom_id,
            "status": "succeeded",
            "iata": meta.get("iata"),
            "form": meta.get("form"),
            "filingDate": meta.get("filingDate"),
            "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens,
            "extraction": extraction,
            "verbatim_grounded": grounded,
        })

    cost = (
        total_input_tokens / 1_000_000 * BATCH_INPUT_RATE_PER_MTOK
        + total_output_tokens / 1_000_000 * BATCH_OUTPUT_RATE_PER_MTOK
    )

    print("\n" + "=" * 80)
    print("FULL RUN RESULTS")
    print("=" * 80)
    print(f"Succeeded: {n_succeeded} / {len(requests)}  Failed: {n_failed}")
    print(f"Total tokens: {total_input_tokens} in / {total_output_tokens} out")
    print(f"Measured cost (published batch rate, cross-check Console): ${cost:.4f}")
    print(f"Verbatim-span rejection rate: {n_rejected_verbatim}/{n_succeeded} "
          f"({100 * n_rejected_verbatim / max(n_succeeded, 1):.1f}%)")

    with open(FULL_RUN_RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2, default=str)
    with open(SPEND_LOG_PATH, "a") as f:
        f.write(json.dumps({
            "batch_id": batch.id, "n_requests": len(requests), "run": "full_corpus",
            "input_tokens": total_input_tokens, "output_tokens": total_output_tokens,
            "estimated_cost_usd": cost, "timestamp": time.time(),
        }) + "\n")
    print(f"\nWrote {len(results)} results to {FULL_RUN_RESULTS_PATH}")


if __name__ == "__main__":
    run_full_corpus()
