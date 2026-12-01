"""Intent Router Р Р…Р В° Р В±Р В°Р В·Р Вµ rubert-tiny2.

Р вЂ”Р В°Р С–РЎР‚РЎС“Р В¶Р В°Р ВµРЎвЂљ Р В»Р С•Р С”Р В°Р В»РЎРЉР Р…Р С• Р С•Р В±РЎС“РЎвЂЎР ВµР Р…Р Р…РЎвЂ№Р в„– Р С”Р В»Р В°РЎРѓРЎРѓР С‘РЎвЂћР С‘Р С”Р В°РЎвЂљР С•РЎР‚ Р С‘ РЎРѓР С•Р С—Р С•РЎРѓРЎвЂљР В°Р Р†Р В»РЎРЏР ВµРЎвЂљ
Р С”Р В°РЎвЂљР ВµР С–Р С•РЎР‚Р С‘РЎР‹ Р В·Р В°Р С—РЎР‚Р С•РЎРѓР В° РЎРѓ URL Р С‘РЎРѓРЎвЂљР С•РЎвЂЎР Р…Р С‘Р С”Р С•Р Р† (knowledge base / web).
"""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
import yaml
from transformers import AutoModel, AutoTokenizer

DATA_DIR = Path(__file__).parent / "data"

MODEL_FILE = DATA_DIR / "intent_classifier.pt"
ENCODER_FILE = DATA_DIR / "label_encoder.pkl"
URLS_FILE = DATA_DIR / "urls.yaml"


class IntentClassifier(nn.Module):
    def __init__(self, num_classes: int, model_name: str):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(model_name)
        hidden_size = self.encoder.config.hidden_size
        self.classifier = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(hidden_size, 256),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(256, num_classes),
        )

    def forward(self, input_ids, attention_mask):
        outputs = self.encoder(input_ids=input_ids, attention_mask=attention_mask)
        cls = outputs.last_hidden_state[:, 0, :]
        return self.classifier(cls)


class IntentRouter:
    """Р РЋР С‘Р Р…Р С–Р В»РЎвЂљР С•Р Р…-Р С•Р В±РЎвЂРЎР‚РЎвЂљР С”Р В°: Р В·Р В°Р С–РЎР‚РЎС“Р В¶Р В°РЎвЂљРЎРЉ Р СР С•Р Т‘Р ВµР В»РЎРЉ Р С•Р Т‘Р С‘Р Р… РЎР‚Р В°Р В· Р С—РЎР‚Р С‘ РЎРѓРЎвЂљР В°РЎР‚РЎвЂљР Вµ Р С—РЎР‚Р С‘Р В»Р С•Р В¶Р ВµР Р…Р С‘РЎРЏ."""

    _instance: "IntentRouter | None" = None

    def __init__(
        self,
        model_path: Path = MODEL_FILE,
        tokenizer_name: str = "cointegrated/rubert-tiny2",
        urls_path: Path = URLS_FILE,
        device: str = "cpu",
    ):
        self.device = torch.device(device)
        self.max_len = 64

        if not model_path.exists():
            raise FileNotFoundError(
                f"Р В¤Р В°Р в„–Р В» Р СР С•Р Т‘Р ВµР В»Р С‘ Р Р…Р Вµ Р Р…Р В°Р в„–Р Т‘Р ВµР Р…: {model_path}. "
                "Р РЋР С”Р В°РЎвЂЎР В°Р в„–РЎвЂљР Вµ РЎвЂЎР ВµРЎР‚Р ВµР В· `git lfs pull` Р С‘Р В»Р С‘ Р С—Р С•Р В»Р С•Р В¶Р С‘РЎвЂљР Вµ Р Р† data/."
            )

        checkpoint = torch.load(model_path, map_location=self.device)
        self.num_classes = checkpoint["num_classes"]
        self.model_name = checkpoint["model_name"]

        self.tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
        self.model = IntentClassifier(self.num_classes, self.model_name).to(self.device)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        with open(ENCODER_FILE, "rb") as f:
            self.le = pickle.load(f)

        with open(urls_path, "r", encoding="utf-8") as f:
            self.urls: dict[str, Any] = yaml.safe_load(f)

    @classmethod
    def get(cls) -> "IntentRouter":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def route(self, question: str, threshold: float = 0.45) -> dict[str, Any]:
        enc = self.tokenizer(
            question,
            truncation=True,
            padding="max_length",
            max_length=self.max_len,
            return_tensors="pt",
        )
        with torch.no_grad():
            logits = self.model(
                enc["input_ids"].to(self.device),
                enc["attention_mask"].to(self.device),
            )
            probs = torch.softmax(logits, dim=1)[0]
            conf, idx = probs.max(dim=0)

        conf = conf.item()
        if conf < threshold:
            return {"category": None, "confidence": conf, "urls": []}

        category = self.le.inverse_transform([idx.item()])[0]
        url_data = self.urls.get(category, {})

        if isinstance(url_data, dict):
            main_url = url_data.get("url")
            fallback = url_data.get("fallback_urls", [])
            all_urls = ([main_url] if main_url else []) + fallback
        else:
            all_urls = [url_data] if url_data else []

        # Р Т‘Р ВµР Т‘РЎС“Р С— РЎРѓ РЎРѓР С•РЎвЂ¦РЎР‚Р В°Р Р…Р ВµР Р…Р С‘Р ВµР С Р С—Р С•РЎР‚РЎРЏР Т‘Р С”Р В°
        seen: set[str] = set()
        urls = [u for u in all_urls if u and not (u in seen or seen.add(u))]

        return {"category": category, "confidence": conf, "urls": urls}