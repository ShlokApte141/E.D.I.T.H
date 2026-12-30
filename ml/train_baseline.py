import json
import math
import re
from collections import Counter
from pathlib import Path
import numpy as np
from ml.data_split import load_splits

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
MODEL_NPZ = MODELS_DIR / "tfidf_baseline.npz"
MODEL_VOCAB = MODELS_DIR / "tfidf_vocab.json"


def extract_ngrams(text: str) -> Counter:
    """Word (1-2) and char_wb (3-5) n-grams for phrase + typo robustness."""
    words = re.findall(r"[a-z0-9_]+", text.lower())
    counts: Counter = Counter()
    for i, w in enumerate(words):
        counts[f"w:{w}"] += 1
        if i + 1 < len(words):
            counts[f"w2:{w} {words[i + 1]}"] += 1
        padded = f"<{w}>"
        for n in (3, 4, 5):
            for j in range(len(padded) - n + 1):
                counts[f"c:{padded[j : j + n]}"] += 1
    return counts


def fit_vectorizer(texts: list[str], min_df: int = 2) -> tuple[dict[str, int], np.ndarray]:
    df: Counter = Counter()
    for text in texts:
        for feat in extract_ngrams(text).keys():
            df[feat] += 1

    kept = [feat for feat, count in df.items() if count >= min_df]
    vocab = {feat: idx for idx, feat in enumerate(kept)}
    n_docs = len(texts)
    idf = np.zeros(len(vocab), dtype=np.float32)
    for feat, idx in vocab.items():
        idf[idx] = math.log((1.0 + n_docs) / (1.0 + df[feat])) + 1.0
    return vocab, idf


def vectorize(texts: list[str], vocab: dict[str, int], idf: np.ndarray) -> np.ndarray:
    X = np.zeros((len(texts), len(vocab)), dtype=np.float32)
    for row_idx, text in enumerate(texts):
        for feat, tf in extract_ngrams(text).items():
            col = vocab.get(feat)
            if col is not None:
                X[row_idx, col] = (1.0 + math.log(tf)) * idf[col]
        norm = np.linalg.norm(X[row_idx])
        if norm > 0:
            X[row_idx] /= norm
    return X


def load_baseline():
    with open(MODEL_VOCAB, "r", encoding="utf-8") as f:
        vocab = json.load(f)
    data = np.load(MODEL_NPZ, allow_pickle=False)
    return vocab, data["idf"], data["weights"], float(data["bias"][0])


def predict_proba(
    text: str,
    vocab: dict[str, int],
    idf: np.ndarray,
    weights: np.ndarray,
    bias: float,
) -> float:
    active: list[tuple[int, float]] = []
    sq_sum = 0.0
    for feat, tf in extract_ngrams(text).items():
        col = vocab.get(feat)
        if col is not None:
            val = (1.0 + math.log(tf)) * float(idf[col])
            active.append((col, val))
            sq_sum += val * val

    score = bias
    if sq_sum > 0:
        inv_norm = 1.0 / math.sqrt(sq_sum)
        for col, val in active:
            score += (val * inv_norm) * float(weights[col])

    score = max(min(score, 30.0), -30.0)
    return 1.0 / (1.0 + math.exp(-score))


def binary_metrics(y_true: list[int], y_pred: list[int]) -> tuple[float, float, float, int]:
    tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 1)
    fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 1)
    fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 0)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return prec, rec, f1, fp


def main():
    train_data, val_data, _ = load_splits()
    X_tr_text = [t for t, _ in train_data]
    y_train = np.array([float(y) for _, y in train_data], dtype=np.float32)
    X_val_text = [t for t, _ in val_data]
    y_val = [y for _, y in val_data]

    vocab, idf = fit_vectorizer(X_tr_text, min_df=2)
    X_train = vectorize(X_tr_text, vocab, idf)
    print(f"Train matrix: {X_train.shape} (vocab size: {len(vocab)})")

    pos = float(y_train.sum())
    neg = float(len(y_train) - pos)
    w_pos = len(y_train) / (2.0 * max(pos, 1.0))
    w_neg = len(y_train) / (2.0 * max(neg, 1.0))
    sample_w = np.where(y_train == 1.0, w_pos, w_neg).astype(np.float32)

    weights = np.zeros(X_train.shape[1], dtype=np.float32)
    bias = np.float32(0.0)
    lr, l2 = 2.0, 1e-3

    for _ in range(400):
        logits = np.clip(X_train @ weights + bias, -30.0, 30.0)
        probs = 1.0 / (1.0 + np.exp(-logits))
        err = (probs - y_train) * sample_w
        weights -= lr * ((X_train.T @ err) / len(y_train) + l2 * weights)
        bias -= lr * np.float32(err.mean())

    val_preds = [1 if predict_proba(t, vocab, idf, weights, float(bias)) >= 0.5 else 0 for t in X_val_text]
    prec, rec, f1, fp = binary_metrics(y_val, val_preds)
    benign_total = sum(1 for y in y_val if y == 0)
    print(f"=== TF-IDF + LR (Validation split, th=0.50) ===")
    print(f"P: {prec:.3f} | R: {rec:.3f} | F1: {f1:.3f} | FP: {fp}/{benign_total}")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with open(MODEL_VOCAB, "w", encoding="utf-8") as f:
        json.dump(vocab, f)
    np.savez(MODEL_NPZ, idf=idf, weights=weights, bias=np.array([bias], dtype=np.float32))
    print(f"Saved safe baseline artifacts to {MODEL_NPZ} and {MODEL_VOCAB}")


if __name__ == "__main__":
    main()