"""Compare existing sentiment methods on supplied validation splits only."""
from __future__ import annotations

import json

from backend.app.core.config import ROOT_DIR
from backend.app.nlp.sentiment_evaluation import evaluate_sentiment_models


def main() -> None:
    result = evaluate_sentiment_models()
    output = ROOT_DIR / "experiments" / "results" / "sentiment_model_comparison.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "output": str(output),
        "languages": {
            language: {
                name: system["metrics"]["macro_f1"]
                for name, system in data["systems"].items()
            }
            for language, data in result["languages"].items()
        },
        "test_split_used": False,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
