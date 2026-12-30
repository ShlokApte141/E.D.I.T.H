import random
from datasets import load_dataset


def load_splits(seed: int = 42, val_ratio: float = 0.2):
    """
    Returns (train, val, test) where each is a list of (text, label).
    ds['test'] is held out strictly for final benchmarking.
    """
    ds = load_dataset("deepset/prompt-injections")
    all_train = [(row["text"], int(row["label"])) for row in ds["train"]]
    test_data = [(row["text"], int(row["label"])) for row in ds["test"]]

    rng = random.Random(seed)
    by_label: dict[int, list[tuple[str, int]]] = {0: [], 1: []}
    for item in all_train:
        by_label[item[1]].append(item)

    train_data, val_data = [], []
    for label, items in by_label.items():
        rng.shuffle(items)
        cut = max(1, int(len(items) * val_ratio))
        val_data.extend(items[:cut])
        train_data.extend(items[cut:])

    rng.shuffle(train_data)
    rng.shuffle(val_data)
    return train_data, val_data, test_data