"""Module 5 mandatory pilot: process 10 documents through the Batch API
with Claude Haiku 4.5, report actual tokens/cost, and extrapolate to the
full corpus and every planned ablation -- before any full run (build
plan, Module 5). Stops and prints a warning rather than proceeding if
mean input tokens/doc exceeds ~10K (the fix is tighter section
extraction, not more credit).

Hard budget constraint: $5.00 total available, no auto-reload. This
script only ever submits ONE ten-document batch and exits; it does not
loop or retry the whole batch if something looks off -- a human reviews
the pilot numbers before any further spend, per instruction.

Requires ANTHROPIC_API_KEY in the environment (loaded from .env via
python-dotenv). Does not proceed if the key is missing, and never prints
the key.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from src.common.config import DATA_CACHE_DIR
from src.extract.schema import COMPETITIVE_STATEMENT_TOOL, SYSTEM_PROMPT, build_user_message
from src.extract.verify import verbatim_span_is_grounded
from src.ingest.sec_edgar_client import download_filing_document, filing_document_url
from src.ingest.sec_section_extractor import extract_sections

load_dotenv()

MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 1024
PILOT_N = 10
CORPUS_INDEX_PATH = DATA_CACHE_DIR / "sec_edgar" / "corpus_index.json"
RAW_FILING_DIR = Path("data/raw/sec_edgar")
PILOT_LOG_PATH = DATA_CACHE_DIR / "sec_edgar" / "pilot_results.json"
SPEND_LOG_PATH = DATA_CACHE_DIR / "sec_edgar" / "spend_log.jsonl"

# Published per-million-token rates for claude-haiku-4-5-20251001, batch
# pricing (50% of standard). Cross-check actual billed spend in the
# Anthropic Console -- this is a published-rate estimate for the pilot
# check-in, not a substitute for the Console's authoritative number,
# especially important with only $5.00 available.
BATCH_INPUT_RATE_PER_MTOK = 0.50   # 50% of standard $1/MTok input
BATCH_OUTPUT_RATE_PER_MTOK = 2.50  # 50% of standard $5/MTok output

TOKEN_WARNING_THRESHOLD = 10_000


def load_corpus_index() -> list[dict]:
    with open(CORPUS_INDEX_PATH) as f:
        return json.load(f)


def select_pilot_sample(corpus: list[dict], n: int = PILOT_N) -> list[dict]:
    """Stratified-ish by taking the most recent 10-K per carrier first
    (highest-value documents: most likely to have a real Competition
    section), then filling remaining slots with 10-Qs if fewer than n
    carriers have a 10-K. Deterministic, not random, so the pilot is
    reproducible."""
    tenk = [r for r in corpus if r["form"] == "10-K"]
    tenk.sort(key=lambda r: (r["iata"], r["filingDate"]), reverse=True)
    seen_carriers = set()
    picked = []
    for r in tenk:
        if r["iata"] not in seen_carriers:
            picked.append(r)
            seen_carriers.add(r["iata"])
        if len(picked) >= n:
            break
    if len(picked) < n:
        tenq = [r for r in corpus if r["form"] == "10-Q"]
        tenq.sort(key=lambda r: r["filingDate"], reverse=True)
        for r in tenq:
            if len(picked) >= n:
                break
            picked.append(r)
    return picked[:n]


def prepare_requests(sample: list[dict]) -> list[dict]:
    RAW_FILING_DIR.mkdir(parents=True, exist_ok=True)
    requests = []
    doc_meta = {}
    for r in sample:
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
        custom_id = f"{r['iata']}_{r['accessionNumber']}"
        requests.append({
            "custom_id": custom_id,
            "params": {
                "model": MODEL,
                "max_tokens": MAX_TOKENS,
                "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": user_msg}],
                "tools": [COMPETITIVE_STATEMENT_TOOL],
                "tool_choice": {"type": "tool", "name": "record_competitive_statement"},
            },
        })
        doc_meta[custom_id] = {
            "iata": r["iata"], "form": r["form"], "filingDate": r["filingDate"],
            "competition_text": sections.competition_text, "mdna_text": sections.mdna_text,
            "combined_source_text": sections.competition_text + "\n" + sections.mdna_text,
            "user_message_chars": len(user_msg),
        }
    return requests, doc_meta


def run_pilot() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set in environment / .env -- stopping, not proceeding.")
        return

    import anthropic
    client = anthropic.Anthropic()

    corpus = load_corpus_index()
    sample = select_pilot_sample(corpus)
    print(f"Pilot sample: {len(sample)} documents")
    for r in sample:
        print(f"  {r['iata']} {r['form']} {r['filingDate']} {r['accessionNumber']}")

    requests, doc_meta = prepare_requests(sample)

    est_input_chars = sum(len(req["params"]["messages"][0]["content"]) + len(req["params"]["system"])
                           for req in requests)
    est_input_tokens_per_doc = (est_input_chars / len(requests)) / 4  # rough pre-flight estimate
    print(f"\nRough pre-flight estimate (4 chars/token): ~{est_input_tokens_per_doc:.0f} input tokens/doc")
    if est_input_tokens_per_doc > TOKEN_WARNING_THRESHOLD:
        print("STOPPING: rough estimate already exceeds the 10K token/doc threshold. "
              "Tighten section extraction before submitting anything.")
        return

    print(f"\nSubmitting batch of {len(requests)} requests to {MODEL}...")
    batch = client.messages.batches.create(requests=requests)
    print(f"Batch ID: {batch.id}, status: {batch.processing_status}")

    while True:
        batch = client.messages.batches.retrieve(batch.id)
        print(f"  status={batch.processing_status} counts={batch.request_counts}")
        if batch.processing_status == "ended":
            break
        time.sleep(10)

    results = []
    total_input_tokens = 0
    total_output_tokens = 0
    n_rejected_verbatim = 0
    n_succeeded = 0

    for entry in client.messages.batches.results(batch.id):
        custom_id = entry.custom_id
        meta = doc_meta[custom_id]
        if entry.result.type != "succeeded":
            results.append({"custom_id": custom_id, "status": entry.result.type, "error": str(entry.result)})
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
        grounded = verbatim_span_is_grounded(extraction.get("verbatim_span", ""), meta["combined_source_text"])
        if not grounded:
            n_rejected_verbatim += 1
        results.append({
            "custom_id": custom_id,
            "status": "succeeded",
            "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens,
            "extraction": extraction,
            "verbatim_grounded": grounded,
        })

    input_tokens_list = [r["input_tokens"] for r in results if r.get("status") == "succeeded"]
    output_tokens_list = [r["output_tokens"] for r in results if r.get("status") == "succeeded"]

    def _stats(xs):
        if not xs:
            return {"mean": 0, "median": 0, "max": 0}
        xs_sorted = sorted(xs)
        n = len(xs_sorted)
        median = xs_sorted[n // 2] if n % 2 else (xs_sorted[n // 2 - 1] + xs_sorted[n // 2]) / 2
        return {"mean": sum(xs) / n, "median": median, "max": max(xs)}

    in_stats = _stats(input_tokens_list)
    out_stats = _stats(output_tokens_list)

    pilot_cost = (
        total_input_tokens / 1_000_000 * BATCH_INPUT_RATE_PER_MTOK
        + total_output_tokens / 1_000_000 * BATCH_OUTPUT_RATE_PER_MTOK
    )

    print("\n" + "=" * 80)
    print("PILOT RESULTS")
    print("=" * 80)
    print(f"Succeeded: {n_succeeded} / {len(requests)}")
    print(f"Input tokens/doc:  mean={in_stats['mean']:.0f} median={in_stats['median']:.0f} max={in_stats['max']:.0f}")
    print(f"Output tokens/doc: mean={out_stats['mean']:.0f} median={out_stats['median']:.0f} max={out_stats['max']:.0f}")
    print(f"Total tokens: {total_input_tokens} in / {total_output_tokens} out")
    print(f"Measured pilot cost (published batch rate, cross-check Console): ${pilot_cost:.4f}")
    print(f"Verbatim-span rejection rate: {n_rejected_verbatim}/{n_succeeded} "
          f"({100 * n_rejected_verbatim / max(n_succeeded, 1):.1f}%)")

    full_corpus_n = len(corpus)
    est_full_cost = pilot_cost / len(requests) * full_corpus_n
    print(f"\nExtrapolation to full corpus ({full_corpus_n} filings): ~${est_full_cost:.2f}")
    print("Extrapolation per planned ablation (100-doc eval subset, x3 for zero/few-shot/grounded): "
          f"~${pilot_cost / len(requests) * 100 * 3:.2f}")
    print(f"\nBudget remaining after pilot (of $5.00): ~${5.00 - pilot_cost:.4f} "
          "(verify against Console -- this script's estimate, not the authoritative figure)")

    DATA_CACHE_DIR.joinpath("sec_edgar").mkdir(parents=True, exist_ok=True)
    with open(PILOT_LOG_PATH, "w") as f:
        json.dump(results, f, indent=2, default=str)
    with open(SPEND_LOG_PATH, "a") as f:
        f.write(json.dumps({
            "batch_id": batch.id, "n_requests": len(requests),
            "input_tokens": total_input_tokens, "output_tokens": total_output_tokens,
            "estimated_cost_usd": pilot_cost, "timestamp": time.time(),
        }) + "\n")
    print(f"\nWrote pilot results to {PILOT_LOG_PATH}")
    print(f"Logged spend to {SPEND_LOG_PATH}")


if __name__ == "__main__":
    run_pilot()
