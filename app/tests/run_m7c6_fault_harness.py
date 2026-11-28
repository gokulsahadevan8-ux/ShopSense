import csv
import random
from pathlib import Path
from unittest.mock import patch

import app.llm_kpi as k


SEED = 606
TRIALS = 30
OUTPUT = Path("data/m7c6_fault_results.csv")


def run_trial(faults_before_success: int, *, hardened: bool) -> bool:
    """Return whether one simulated call succeeds."""
    fake_response = {"choices": [], "usage": None}
    injected = [TimeoutError("seeded timeout") for _ in range(faults_before_success)]
    injected.append(fake_response)

    with patch.object(k.litellm, "completion", side_effect=injected), \
         patch.object(k.time, "sleep"):
        try:
            if hardened:
                k._completion_with_retries(
                    {"model": "mock/model", "messages": []}
                )
            else:
                k.litellm.completion(
                    model="mock/model",
                    messages=[],
                )
            return True
        except Exception:
            return False


def main() -> None:
    rng = random.Random(SEED)
    rows = []

    for trial in range(1, TRIALS + 1):
        # Seeded fault count: 0–4 transient failures before success.
        fault_count = rng.randint(0, 4)

        rows.append({
            "seed": SEED,
            "trial": trial,
            "faults_before_success": fault_count,
            "before_success": run_trial(fault_count, hardened=False),
            "after_success": run_trial(fault_count, hardened=True),
        })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    before = sum(row["before_success"] for row in rows)
    after = sum(row["after_success"] for row in rows)

    print(f"Seed: {SEED} | Trials: {TRIALS}")
    print(f"Before hardening: {before}/{TRIALS} ({before / TRIALS:.1%})")
    print(f"After hardening:  {after}/{TRIALS} ({after / TRIALS:.1%})")
    print(f"Recorded results: {OUTPUT}")


if __name__ == "__main__":
    main()