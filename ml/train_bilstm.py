import json
import random
import re
from collections import Counter
from pathlib import Path
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from ml.data_split import load_splits

random.seed(42)
torch.manual_seed(42)

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
MAX_LEN = 64
EMBED_DIM = 64
HIDDEN_DIM = 64
EPOCHS = 8
BATCH_SIZE = 64
LEARNING_RATE = 0.002


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def inject_typos(text: str) -> str:
    words = text.split()
    out = []
    for w in words:
        if len(w) > 3 and w.isalpha() and random.random() < 0.35:
            i = random.randint(1, len(w) - 2)
            w = w[:i] + w[i + 1] + w[i] + w[i + 2 :]
        out.append(w)
    return " ".join(out)


class BiLSTMClassifier(nn.Module):
    def __init__(self, vocab_size: int, embed_dim: int, hidden_dim: int):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=0)
        self.lstm = nn.LSTM(embed_dim, hidden_dim, batch_first=True, bidirectional=True)
        self.dropout = nn.Dropout(0.35)
        self.fc = nn.Linear(hidden_dim * 2, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        embedded = self.embedding(x)
        lstm_out, _ = self.lstm(embedded)
        pooled = lstm_out.mean(dim=1)
        return self.fc(self.dropout(pooled)).squeeze(1)


def build_vocab(texts: list[str], min_freq: int = 2) -> dict[str, int]:
    counts: Counter = Counter()
    for text in texts:
        counts.update(tokenize(text))
    vocab = {"<PAD>": 0, "<UNK>": 1}
    for token, freq in counts.items():
        if freq >= min_freq:
            vocab[token] = len(vocab)
    return vocab


def encode_text(text: str, vocab: dict[str, int], max_len: int = MAX_LEN) -> list[int]:
    ids = [vocab.get(tok, 1) for tok in tokenize(text)]
    if len(ids) < max_len:
        return ids + [0] * (max_len - len(ids))
    return ids[:max_len]


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training on: {device}")

    train_data, val_data, _ = load_splits()

    # Typo-augment only training injections (never touch val/test)
    augmented = [(inject_typos(t), 1) for t, y in train_data if y == 1]
    train_data = train_data + augmented
    random.shuffle(train_data)

    train_texts = [t for t, _ in train_data]
    train_labels = [float(y) for _, y in train_data]
    val_texts = [t for t, _ in val_data]
    val_labels = [float(y) for _, y in val_data]

    pos_count = sum(train_labels)
    neg_count = len(train_labels) - pos_count
    pos_weight = torch.tensor([neg_count / max(pos_count, 1.0)], dtype=torch.float32, device=device)
    print(
        f"Train samples (with typo aug): {len(train_data)} "
        f"(benign={int(neg_count)}, injection={int(pos_count)}, pos_weight={pos_weight.item():.2f})"
    )

    vocab = build_vocab(train_texts, min_freq=2)
    X_train = torch.tensor([encode_text(t, vocab) for t in train_texts], dtype=torch.long)
    y_train = torch.tensor(train_labels, dtype=torch.float32)
    X_val = torch.tensor([encode_text(t, vocab) for t in val_texts], dtype=torch.long)
    y_val = torch.tensor(val_labels, dtype=torch.float32)

    train_loader = DataLoader(TensorDataset(X_train, y_train), batch_size=BATCH_SIZE, shuffle=True)
    model = BiLSTMClassifier(len(vocab), EMBED_DIM, HIDDEN_DIM).to(device)
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)

    best_val_loss = float("inf")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    for epoch in range(1, EPOCHS + 1):
        model.train()
        train_loss = 0.0
        for bx, by in train_loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            loss = criterion(model(bx), by)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()

        model.eval()
        with torch.no_grad():
            val_logits = model(X_val.to(device))
            val_loss = criterion(val_logits, y_val.to(device)).item()
            val_acc = ((torch.sigmoid(val_logits) >= 0.5).float() == y_val.to(device)).float().mean().item() * 100

        print(
            f"Epoch {epoch:02d}/{EPOCHS} | "
            f"Train Loss: {train_loss / len(train_loader):.4f} | "
            f"Val Loss: {val_loss:.4f} | Val Acc: {val_acc:.2f}%"
        )

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            torch.save(model.state_dict(), MODELS_DIR / "bilstm_detector.pt")

    with open(MODELS_DIR / "vocab.json", "w", encoding="utf-8") as f:
        json.dump(vocab, f, indent=2)

    print(f"Saved best Bi-LSTM (Val Loss: {best_val_loss:.4f}, vocab: {len(vocab)})")


if __name__ == "__main__":
    main()