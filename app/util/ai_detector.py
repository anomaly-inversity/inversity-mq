import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from app.core import config
from dataclasses import dataclass

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
classes = ["ai", "human"]
model = None

tokenizer = AutoTokenizer.from_pretrained(config.ai_detector.pretrained)
model_encoder = AutoModelForSequenceClassification.from_pretrained(
    config.ai_detector.pretrained, num_labels=len(classes), dtype=torch.float32
)


class SentenceClassifier(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = model_encoder

    def forward(self, input_ids, attention_mask):
        outputs = self.encoder(input_ids=input_ids, attention_mask=attention_mask)
        return outputs.logits


def encode_document(item, max_length=128, fixed_size=False):
    text = item["content"]

    if fixed_size:
        encoding = tokenizer(
            text,
            truncation=True,
            max_length=max_length,
            padding="max_length",
            return_tensors="pt",
        )
    else:
        encoding = tokenizer(
            text,
            truncation=True,
            max_length=max_length,
            return_offsets_mapping=True,
            padding=False,
        )
        encoding.pop("offset_mapping")

    encoding["lang"] = item["lang"]

    return encoding


def load_model():
    global model

    if model is None:
        model = SentenceClassifier().to(device)
        model.load_state_dict(torch.load(config.ai_detector.path, weights_only=True))

    return model


@dataclass
class PredictOutput:
    label: str
    ai_score: float
    human_score: float


def predicts(data: dict) -> list[PredictOutput]:
    model = load_model()
    encoded_data = [
        encode_document({"content": item["sentence"], "lang": 0}, fixed_size=True)
        for item in data
    ]

    outputs = []

    model.eval()
    with torch.no_grad():
        for item in encoded_data:
            input_ids = item["input_ids"].to(device)
            attention_mask = item["attention_mask"].to(device)

            preds = model(input_ids=input_ids, attention_mask=attention_mask)
            probs = torch.nn.functional.softmax(preds, dim=1)
            label_preds = torch.argmax(preds, dim=1)
            confidence = torch.round(probs * 100, decimals=2)

            outputs.append(
                PredictOutput(
                    label=classes[label_preds.squeeze(0)],
                    ai_score=confidence[0][0].item(),
                    human_score=confidence[0][1].item(),
                )
            )

        return outputs
