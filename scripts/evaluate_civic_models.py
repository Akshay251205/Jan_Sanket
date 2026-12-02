"""Run the grouped civic category model comparison without editing source data."""
from __future__ import annotations

import json

from backend.app.core.config import ROOT_DIR
from backend.app.nlp.evaluation import evaluate_civic_models


def main() -> None:
    result = evaluate_civic_models()
    output = ROOT_DIR / "experiments" / "results" / "civic_model_comparison.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "output": str(output),
        "examples": result["examples"],
        "evaluation": result["evaluation"]["method"],
        "systems": {
            name: {
                "accuracy": metrics["overall"]["accuracy"],
                "macro_f1": metrics["overall"]["macro_f1"],
                "coverage": metrics["overall"]["coverage"],
            }
            for name, metrics in result["systems"].items()
        },
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
