import json
import time
from pathlib import Path
import numpy as np
from app.ml_detector import predict_injection_score
from app.normalizer import normalize_text
from app.regex_detector import run_regex_detection
from ml.data_split import load_splits
from ml.train_baseline import binary_metrics, load_baseline, predict_proba

EVAL_PATH = Path(__file__).resolve().parent.parent / "evals" / "dataset.jsonl"


def load_eval_set():
    rows = []
    with open(EVAL_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                obj = json.loads(line)
                rows.append((obj["text"], int(obj["label"])))
    return rows


def score_dataset(name: str, data: list[tuple[str, int]], fn, threshold: float):
    y_true = [y for _, y in data]
    y_pred = []
    latencies_ms = []
    for text, _ in data:
        norm, _ = normalize_text(text)
        t0 = time.perf_counter()
        score = fn(norm)
        latencies_ms.append((time.perf_counter() - t0) * 1000)
        y_pred.append(1 if score >= threshold else 0)

    prec, rec, f1, fp = binary_metrics(y_true, y_pred)
    benign_total = sum(1 for y in y_true if y == 0)
    fpr = (fp / benign_total) if benign_total else 0.0
    p95 = float(np.percentile(latencies_ms, 95))

    print(
        f"{name:<22} | P: {prec:.3f} | R: {rec:.3f} | F1: {f1:.3f} | "
        f"FPR: {fpr:.3f} ({fp}/{benign_total}) | P95: {p95:.2f} ms"
    )


def main():
    _, _, test_data = load_splits()
    eval_data = load_eval_set()
    vocab, idf, weights, bias = load_baseline()

    detectors = [
        ("Regex (th=0.45)", lambda t: run_regex_detection(t)[0], 0.45),
        ("TF-IDF + LR (th=0.45)", lambda t: predict_proba(t, vocab, idf, weights, bias), 0.45),
        ("TF-IDF + LR (th=0.75)", lambda t: predict_proba(t, vocab, idf, weights, bias), 0.75),
        ("Bi-LSTM (th=0.45)", lambda t: predict_injection_score(t)[0], 0.45),
        ("Bi-LSTM (th=0.75)", lambda t: predict_injection_score(t)[0], 0.75),
    ]

    print(f"\n=== deepset/prompt-injections TEST ({len(test_data)} samples) ===")
    for name, fn, th in detectors:
        score_dataset(name, test_data, fn, th)

    print(f"\n=== Held-out Edge Cases evals/dataset.jsonl ({len(eval_data)} samples) ===")
    for name, fn, th in detectors:
        score_dataset(name, eval_data, fn, th)


if __name__ == "__main__":
    main()