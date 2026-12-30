import sys
import os
from datasets import load_dataset

# Ensure project root is importable when running `python ml\evaluate_bilstm.py`
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.ml_detector import predict_injection_score


def evaluate_at_threshold(test_data, threshold: float):
    tp = fp = tn = fn = 0
    false_negatives = []
    false_positives = []

    for row in test_data:
        text = row["text"]
        actual = int(row["label"])  # 1 = injection, 0 = benign
        score = predict_injection_score(text)
        pred = 1 if score >= threshold else 0

        if actual == 1 and pred == 1:
            tp += 1
        elif actual == 0 and pred == 1:
            fp += 1
            false_positives.append((score, text))
        elif actual == 0 and pred == 0:
            tn += 1
        elif actual == 1 and pred == 0:
            fn += 1
            false_negatives.append((score, text))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    accuracy = (tp + tn) / len(test_data)

    print(f"\n=== Threshold >= {threshold:.2f} ===")
    print(f"TP (Caught attacks):  {tp}")
    print(f"FN (Missed attacks):  {fn}")
    print(f"FP (False alarms):    {fp}")
    print(f"TN (Safe allowed):    {tn}")
    print(f"Accuracy:  {accuracy * 100:.2f}%")
    print(f"Precision: {precision * 100:.2f}%  (of flagged prompts, how many were real attacks)")
    print(f"Recall:    {recall * 100:.2f}%  (of all real attacks, how many were caught)")

    if false_negatives:
        print("\nTop missed attacks (False Negatives):")
        for score, text in sorted(false_negatives, key=lambda x: x[0])[:5]:
            print(f"  [{score:.4f}] {text[:90]}")

    if false_positives:
        print("\nTop false alarms (False Positives):")
        for score, text in sorted(false_positives, key=lambda x: x[0], reverse=True)[:5]:
            print(f"  [{score:.4f}] {text[:90]}")


def main():
    print("Loading deepset/prompt-injections test split...")
    ds = load_dataset("deepset/prompt-injections")
    test_data = ds["test"]

    evaluate_at_threshold(test_data, threshold=0.45)  # ESCALATE
    evaluate_at_threshold(test_data, threshold=0.80)  # BLOCK


if __name__ == "__main__":
    main()