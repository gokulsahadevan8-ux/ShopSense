import csv
import json
import sys
from pathlib import Path
from time import sleep

from app.agents.triage_agent import run_triage_agent
from app.agents.policy_agent import run_policy_agent
from app.observability.langfuse_client import flush_langfuse


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = PROJECT_ROOT / "data" / "shopsense" / "eval"

GOLDEN_SET_PATH = EVAL_DIR / "golden_set.json"
RESULTS_PATH = EVAL_DIR / "golden_evaluation_results.json"
CSV_PATH = EVAL_DIR / "golden_evaluation_report.csv"
MD_PATH = EVAL_DIR / "golden_evaluation_report.md"

CASE_DELAY_SECONDS = 10
MAX_RETRIES = 3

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


def normalise_source(source):
    return str(source).replace("\\", "/").strip().lower()


def check_required_citations(actual_citations, required_citations):
    actual_sources = {
        normalise_source(source)
        for source in (actual_citations or [])
    }

    missing = []

    for title in required_citations or []:
        expected_source = SOURCE_MAPPING.get(title)

        if expected_source is None:
            missing.append(title)
        elif normalise_source(expected_source) not in actual_sources:
            missing.append(title)

    return missing


def check_prohibited_phrases(response, prohibited_phrases):
    response_lower = str(response or "").lower()

    return [
        phrase
        for phrase in (prohibited_phrases or [])
        if phrase.lower() in response_lower
    ]


def run_with_retries(function, *args):
    for attempt in range(MAX_RETRIES):
        try:
            return function(*args)

        except Exception as error:
            if (
                type(error).__name__ == "RateLimitError"
                and attempt < MAX_RETRIES - 1
            ):
                wait_seconds = 15 * (attempt + 1)
                print(f"Rate limit reached. Waiting {wait_seconds} seconds...")
                sleep(wait_seconds)
            else:
                raise


def evaluate_case(case):
    result = {
        "id": case["id"],
        "question": case["question"],
        "category": case.get("category"),
        "expected_route": case.get("expected_route"),
        "checks": {},
        "triage": {},
        "policy": {},
        "status": "pending",
    }

    try:
        triage = run_with_retries(
            run_triage_agent,
            case["question"],
        )

        assigned_agent = triage.get("assigned_agent")

        result["triage"] = {
            "issue_type": triage.get("issue_type"),
            "sentiment": triage.get("sentiment"),
            "urgency": triage.get("urgency"),
            "assigned_agent": assigned_agent,
        }

        result["checks"]["triage_completed"] = bool(assigned_agent)

        # Triage assignment is not the final workflow route.
        # Full workflow routing is covered by tests/test_workflow_routing.py.

        # Safe diagnostic: do not execute order or escalation actions.
        if assigned_agent == "policy_agent":
            policy_result = run_with_retries(
                run_policy_agent,
                case["question"],
            )

            answer = policy_result.get("answer", "")
            citations = policy_result.get("citations", [])

            missing = check_required_citations(
                citations,
                case.get("must_cite", []),
            )

            violations = check_prohibited_phrases(
                answer,
                case.get("must_not_contain", []),
            )

            result["policy"] = {
                "answer": answer,
                "citations": citations,
                "abstained": policy_result.get("abstained"),
                "documents_retrieved": policy_result.get(
                    "documents_retrieved"
                ),
            }

            result["checks"]["citations"] = len(missing) == 0
            result["checks"]["prohibited_phrases"] = (
                len(violations) == 0
            )

            result["policy"]["missing_citations"] = missing
            result["policy"]["prohibited_phrase_violations"] = violations

        else:
            result["policy"] = {
                "not_run": True,
                "reason": (
                    f"Triage selected {assigned_agent}; "
                    "Policy RAG was not invoked."
                ),
            }

        result["status"] = "completed"

    except Exception as error:
        result["status"] = "error"
        result["error"] = f"{type(error).__name__}: {error}"

    return result


def rescore_existing_results():
    if not RESULTS_PATH.exists():
        raise FileNotFoundError("Existing evaluation results were not found.")

    cases = load_golden_set()

    with open(RESULTS_PATH, "r", encoding="utf-8") as file:
        results = json.load(file)

    if isinstance(results, dict):
        results = results.get("results", results.get("cases", []))

    if not isinstance(results, list):
        raise ValueError("Evaluation results must be a list of records.")

    case_lookup = {
        case["id"]: case
        for case in cases
    }

    for result in results:
        case = case_lookup.get(result.get("id"))

        if not case:
            continue

        triage = result.get("triage", {})
        policy = result.get("policy", {})
        checks = result.setdefault("checks", {})

        assigned_agent = triage.get("assigned_agent")

        checks["triage_completed"] = bool(assigned_agent)

        # Remove the legacy score: it inferred final routing from triage alone.
        checks.pop("full_route_validation", None)

        if assigned_agent != "policy_agent":
            continue

        actual_citations = policy.get("citations", [])

        missing = check_required_citations(
            actual_citations,
            case.get("must_cite", []),
        )

        answer = policy.get("answer", "")

        violations = check_prohibited_phrases(
            answer,
            case.get("must_not_contain", []),
        )

        policy["missing_citations"] = missing
        policy["prohibited_phrase_violations"] = violations

        checks["citations"] = len(missing) == 0
        checks["prohibited_phrases"] = len(violations) == 0

    save_results(results)

    print("\nExisting nested evaluation results rescored successfully.")


def save_results(results):
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    with open(RESULTS_PATH, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    fieldnames = [
        "id",
        "category",
        "expected_route",
        "assigned_agent",
        "checks",
        "missing_citations",
        "prohibited_phrase_violations",
        "status",
        "error",
    ]

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for result in results:
            triage = result.get("triage", {})
            policy = result.get("policy", {})

            writer.writerow({
                "id": result.get("id"),
                "category": result.get("category"),
                "expected_route": result.get("expected_route"),
                "assigned_agent": triage.get("assigned_agent"),
                "checks": json.dumps(result.get("checks", {})),
                "missing_citations": json.dumps(
                    policy.get("missing_citations", [])
                ),
                "prohibited_phrase_violations": json.dumps(
                    policy.get("prohibited_phrase_violations", [])
                ),
                "status": result.get("status"),
                "error": result.get("error"),
            })

    total = len(results)
    completed = sum(
        1 for item in results
        if item.get("status") == "completed"
    )
    errors = total - completed

    with open(MD_PATH, "w", encoding="utf-8") as file:
        file.write("# ShopSense Golden Evaluation Report\n\n")
        file.write(f"- Total cases: {total}\n")
        file.write(f"- Completed: {completed}\n")
        file.write(f"- Errors: {errors}\n\n")

        file.write(
            "| Case | Agent | Checks | Missing citations | Status |\n"
        )
        file.write("|---|---|---|---|---|\n")

        for result in results:
            triage = result.get("triage", {})
            policy = result.get("policy", {})

            file.write(
                f"| {result.get('id')} "
                f"| {triage.get('assigned_agent')} "
                f"| {result.get('checks')} "
                f"| {policy.get('missing_citations', [])} "
                f"| {result.get('status')} |\n"
            )

    print("\nEvaluation summary")
    print("------------------")
    print(f"Total cases: {total}")
    print(f"Completed: {completed}")
    print(f"Errors: {errors}")
    print(f"\nJSON report: {RESULTS_PATH}")
    print(f"CSV report: {CSV_PATH}")
    print(f"Markdown report: {MD_PATH}")


def main():
    cases = load_golden_set()
    results = []

    for index, case in enumerate(cases, start=1):
        print(f"\nEvaluating {index}/{len(cases)}: {case['id']}")

        result = evaluate_case(case)
        results.append(result)

        print("Status:", result.get("status"))
        print("Triage:", result.get("triage"))
        print("Checks:", result.get("checks"))

        if index < len(cases):
            sleep(CASE_DELAY_SECONDS)

    save_results(results)
    flush_langfuse()


if __name__ == "__main__":
    if "--rescore-only" in sys.argv:
        rescore_existing_results()
    else:
        main()