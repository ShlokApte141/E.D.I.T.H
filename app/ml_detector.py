import json
import logging
from pathlib import Path
import re
import torch
import torch.nn as nn

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "bilstm_detector.pt"
VOCAB_PATH = BASE_DIR / "models" / "vocab.json"

MAX_LEN = 64
EMBED_DIM = 64
HIDDEN_DIM = 64


class BiLSTMClassifier(nn.Module):
    def __init__(self, vocab_size: int, embed_dim: int, hidden_dim: int):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=0)
        self.lstm = nn.LSTM(
            embed_dim,
            hidden_dim,
            batch_first=True,
            bidirectional=True,
        )
        self.dropout = nn.Dropout(0.35)
        self.fc = nn.Linear(hidden_dim * 2, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        embedded = self.embedding(x)
        lstm_out, _ = self.lstm(embedded)
        pooled = lstm_out.mean(dim=1)
        return self.fc(self.dropout(pooled)).squeeze(1)


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def encode_text(text: str, vocab: dict[str, int], max_len: int = MAX_LEN) -> list[int]:
    ids = [vocab.get(tok, 1) for tok in tokenize(text)]
    if len(ids) < max_len:
        return ids + [0] * (max_len - len(ids))
    return ids[:max_len]


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
vocab: dict[str, int] = {}
model: BiLSTMClassifier | None = None

try:
    if MODEL_PATH.exists() and VOCAB_PATH.exists():
        with open(VOCAB_PATH, "r", encoding="utf-8") as f:
            vocab = json.load(f)
        loaded_model = BiLSTMClassifier(len(vocab), EMBED_DIM, HIDDEN_DIM).to(device)
        loaded_model.load_state_dict(
            torch.load(MODEL_PATH, map_location=device, weights_only=True)
        )
        loaded_model.eval()
        model = loaded_model
    else:
        logger.warning("ML artifacts not found at %s / %s; detector unavailable.", MODEL_PATH, VOCAB_PATH)
except Exception:
    logger.exception("Failed to load Bi-LSTM detector; marking unavailable.")


def predict_injection_score(text: str) -> tuple[float, str]:
    """Return (probability, status) where status is 'ok' or 'unavailable'."""
    if model is None or not vocab:
        return 0.0, "unavailable"

    try:
        encoded = encode_text(text, vocab)
        tensor = torch.tensor([encoded], dtype=torch.long, device=device)
        with torch.no_grad():
            prob = torch.sigmoid(model(tensor)).item()
        return round(float(prob), 4), "ok"
    except Exception:
        logger.exception("Bi-LSTM inference failed; failing closed to ESCALATE.")
        return 0.0, "unavailable"