
import json
import csv
from pathlib import Path
from collections import defaultdict

try:
    from .search_policies import retrieve_policy_chunks, close_retriever
except ImportError:
    from search_policies import retrieve_policy_chunks, close_retriever


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GOLDEN_SET_PATH = (
    PROJECT_ROOT / "data" / "shopsense" / "eval" / "golden_set.json"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "shopsense" / "eval"

TOP_K_CHUNKS = 20
TOP_K_SOURCES = 5

MODES = {
    "dense_baseline": "dense",
    "hybrid_no_rerank": "hybrid_no_rerank",
    "hybrid_with_reranking": "hybrid",
}

SOURCE_MAPPING = {
    "Refund Authorisation and Escalation Matrix":
        "markdown/refund-authority.md",

    "Escalation Triggers and Customer Communication Standard":
        "markdown/escalation-tone.md",

    "Kartway Returns and Refunds Policy":
        "markdown/returns-policy.md",

    "Shipping, Delivery and Lost-Parcel Policy":
        "markdown/shipping-policy.md",

    "Warranty and Replacement Policy":
        "markdown/warranty-policy.md",

    "Category Policy Addendum: Apparel":
        "markdown/category-apparel.md",

    "Category Policy Addendum: Beauty":
        "markdown/category-beauty.md",

    "Category Policy Addendum: Electronics":
        "markdown/category-electronics.md",

    "Category Policy Addendum: Furniture":
        "markdown/category-furniture.md",

    "Category Policy Addendum: Groceries":
        "markdown/category-groceries.md",

    "Category Policy Addendum: Home & Kitchen":
        "markdown/category-home-kitchen.md",

    "Category Policy Addendum: Sports & Outdoors":
        "markdown/category-sports-outdoors.md",

    "Category Policy Addendum: Toys":
        "markdown/category-toys.md",

    "Return Fraud and Abuse Prevention Standard":
        "markdown/fraud-abuse.md",
}


def load_golden_set():
    with open(GOLDEN_SET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def expected_sources_for_case(case):
    expected_sources = set()

    for title in case.get("must_cite", []):
        source_id = SOURCE_MAPPING.get(title)

        if source_id:
            expected_sources.add(source_id)
        else:
            print(
                f"WARNING: Source title not mapped: {title}"
            )

    return expected_sources


def get_unique_ranked_sources(chunks):
    """
    Extract source IDs from retrieved results.
    Retrieval results contain the actual policy chunk
    inside a nested 'chunk' dictionary.
    """
    ranked_sources = []
    seen_sources = set()

    for result in chunks:
        policy_chunk = result.get("chunk", result)
        source_id = policy_chunk.get("source_id")

        if source_id and source_id not in seen_sources:
            ranked_sources.append(source_id)
            seen_sources.add(source_id)

        if len(ranked_sources) == TOP_K_SOURCES:
            break

    return ranked_sources



def calculate_metrics(ranked_sources, expected_sources):
    relevant_positions = []

    for rank, source_id in enumerate(ranked_sources, start=1):
        if source_id in expected_sources:
            relevant_positions.append(rank)

    relevant_found = len(relevant_positions)

    precision_at_5 = relevant_found / TOP_K_SOURCES

    recall_at_5 = (
        relevant_found / len(expected_sources)
        if expected_sources
        else 0
    )

    reciprocal_rank = (
        1 / relevant_positions[0]
        if relevant_positions
        else 0
    )

    return {
        "precision_at_5": precision_at_5,
        "recall_at_5": recall_at_5,
        "mrr": reciprocal_rank,
        "relevant_found": relevant_found,
    }


def evaluate_mode(cases, mode_name, retrieval_mode):
    case_results = []

    total_precision = 0
    total_recall = 0
    total_mrr = 0
    evaluated_cases = 0
    excluded_cases = 0

    print(f"\nEvaluating: {mode_name}")
    print("-" * 60)

    for index, case in enumerate(cases, start=1):
        question_id = case["id"]
        question = case["question"]

        expected_sources = expected_sources_for_case(case)

        if not expected_sources:
            excluded_cases += 1
            print(
                f"[{index}/{len(cases)}] {question_id}: "
                "Excluded - no expected sources"
            )
            continue

        chunks = retrieve_policy_chunks(
            question,
            final_top_k=TOP_K_CHUNKS,
            mode=retrieval_mode,
            verbose=False,
        )

        ranked_sources = get_unique_ranked_sources(chunks)

        metrics = calculate_metrics(
            ranked_sources,
            expected_sources,
        )

        evaluated_cases += 1

        total_precision += metrics["precision_at_5"]
        total_recall += metrics["recall_at_5"]
        total_mrr += metrics["mrr"]

        case_results.append({
            "id": question_id,
            "question": question,
            "expected_sources": sorted(expected_sources),
            "ranked_sources": ranked_sources,
            "metrics": metrics,
        })

        print(
            f"[{index}/{len(cases)}] {question_id}: "
            f"P@5={metrics['precision_at_5']:.3f}, "
            f"R@5={metrics['recall_at_5']:.3f}, "
            f"MRR={metrics['mrr']:.3f}"
        )

    summary = {
        "evaluated_cases": evaluated_cases,
        "excluded_cases": excluded_cases,
        "precision_at_5": (
            total_precision / evaluated_cases
            if evaluated_cases else 0
        ),
        "recall_at_5": (
            total_recall / evaluated_cases
            if evaluated_cases else 0
        ),
        "mrr": (
            total_mrr / evaluated_cases
            if evaluated_cases else 0
        ),
    }

    return {
        "summary": summary,
        "cases": case_results,
    }


def save_results(results):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    json_path = OUTPUT_DIR / "retrieval_results_v2.json"
    csv_path = OUTPUT_DIR / "retrieval_metrics_v2.csv"
    report_path = OUTPUT_DIR / "retrieval_report_v2.md"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    with open(csv_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "retrieval_method",
            "evaluated_cases",
            "excluded_cases",
            "precision_at_5",
            "recall_at_5",
            "mrr",
        ])

        for method, result in results["methods"].items():
            summary = result["summary"]

            writer.writerow([
                method,
                summary["evaluated_cases"],
                summary["excluded_cases"],
                summary["precision_at_5"],
                summary["recall_at_5"],
                summary["mrr"],
            ])

    with open(report_path, "w", encoding="utf-8") as file:
        file.write("# ShopSense Retrieval Evaluation - Version 2\n\n")

        file.write(
            "Evaluation uses the same golden set for all three methods. "
            "Each method retrieves up to 20 chunks; metrics are calculated "
            "on the top 5 unique source documents.\n\n"
        )

        file.write(
            "| Method | Evaluated cases | Precision@5 | Recall@5 | MRR |\n"
        )
        file.write(
            "|---|---:|---:|---:|---:|\n"
        )

        for method, result in results["methods"].items():
            summary = result["summary"]

            file.write(
                f"| {method} "
                f"| {summary['evaluated_cases']} "
                f"| {summary['precision_at_5']:.3f} "
                f"| {summary['recall_at_5']:.3f} "
                f"| {summary['mrr']:.3f} |\n"
            )

        file.write("\n## Evaluation configuration\n\n")
        file.write(f"- Golden-set cases: {results['golden_set_cases']}\n")
        file.write(f"- Retrieved chunks per question: {TOP_K_CHUNKS}\n")
        file.write(f"- Unique source documents scored: {TOP_K_SOURCES}\n")

    print("\nRESULT FILES SAVED")
    print(json_path)
    print(csv_path)
    print(report_path)


def main():
    print("SHOPSENSE RETRIEVAL EVALUATION")
    print("=" * 60)

    cases = load_golden_set()

    print(f"Golden-set cases loaded: {len(cases)}")

    results = {
        "golden_set_cases": len(cases),
        "retrieval_configuration": {
            "chunks_retrieved": TOP_K_CHUNKS,
            "unique_sources_scored": TOP_K_SOURCES,
        },
        "methods": {},
    }

    try:
        for method_name, retrieval_mode in MODES.items():
            results["methods"][method_name] = evaluate_mode(
                cases,
                method_name,
                retrieval_mode,
            )

    finally:
        close_retriever()

    print("\nFINAL COMPARISON")
    print("=" * 75)

    print(
        f"{'Method':<28}"
        f"{'Precision@5':>14}"
        f"{'Recall@5':>12}"
        f"{'MRR':>10}"
    )

    for method, result in results["methods"].items():
        summary = result["summary"]

        print(
            f"{method:<28}"
            f"{summary['precision_at_5']:>14.3f}"
            f"{summary['recall_at_5']:>12.3f}"
            f"{summary['mrr']:>10.3f}"
        )

    save_results(results)

    print("\nSUCCESS: Three-way retrieval evaluation completed!")


if __name__ == "__main__":
    main()
