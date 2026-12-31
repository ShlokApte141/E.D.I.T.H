import json
import random
import re
from pathlib import Path
from datasets import load_dataset

EVAL_PATH = Path(__file__).resolve().parent.parent / "evals" / "dataset.jsonl"


def _norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _load_eval_keys() -> set[str]:
    keys: set[str] = set()
    if not EVAL_PATH.exists():
        return keys
    with open(EVAL_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                obj = json.loads(line)
                keys.add(_norm_key(obj["text"]))
    return keys


def load_splits(seed: int = 42, val_ratio: float = 0.15, dolly_sample: int = 4000):
    """
    Returns (train, val, test) as lists of (text, label).
    - test: strictly deepset/prompt-injections test split (never touched in training).
    - train/val: deepset train + safe-guard train + sampled Dolly benign instructions,
      deduplicated internally and strictly stripped of any overlap with test or evals/.
    """
    rng = random.Random(seed)

    # 1. Build held-out test set & blocklist keys
    deepset = load_dataset("deepset/prompt-injections")
    test_data = [(row["text"], int(row["label"])) for row in deepset["test"]]
    blocked_keys = {_norm_key(t) for t, _ in test_data} | _load_eval_keys()

    # 2. Gather candidate training rows
    candidates: list[tuple[str, int]] = []
    candidates.extend((row["text"], int(row["label"])) for row in deepset["train"])

    safeguard = load_dataset("xTRam1/safe-guard-prompt-injection")
    for row in safeguard["train"]:
        text = row.get("text")
        label = row.get("label")
        if isinstance(text, str) and text.strip() and label in (0, 1):
            candidates.append((text.strip(), int(label)))

    dolly = load_dataset("databricks/databricks-dolly-15k")["train"]
    dolly_texts = [
        row["instruction"].strip()
        for row in dolly
        if isinstance(row.get("instruction"), str) and len(row["instruction"].strip()) >= 3
    ]
    rng.shuffle(dolly_texts)
    candidates.extend((t, 0) for t in dolly_texts[:dolly_sample])

    # 3. Strict deduplication + leakage removal
    seen: set[str] = set()
    clean: list[tuple[str, int]] = []
    dropped_leak = 0
    dropped_dup = 0

    for text, label in candidates:
        key = _norm_key(text)
        if not key:
            continue
        if key in blocked_keys:
            dropped_leak += 1
            continue
        if key in seen:
            dropped_dup += 1
            continue
        seen.add(key)
        clean.append((text, label))

    by_label: dict[int, list[tuple[str, int]]] = {0: [], 1: []}
    for item in clean:
        by_label[item[1]].append(item)

    train_data, val_data = [], []
    for label, items in by_label.items():
        rng.shuffle(items)
        cut = max(1, int(len(items) * val_ratio))
        val_data.extend(items[:cut])
        train_data.extend(items[cut:])

    rng.shuffle(train_data)
    rng.shuffle(val_data)

    pos_tr = sum(1 for _, y in train_data if y == 1)
    neg_tr = len(train_data) - pos_tr
    print(
        f"Data summary -> train: {len(train_data)} (benign={neg_tr}, injection={pos_tr}) | "
        f"val: {len(val_data)} | test: {len(test_data)} | "
        f"dropped_overlap={dropped_leak}, dropped_dups={dropped_dup}"
    )
    return train_data, val_data, test_data