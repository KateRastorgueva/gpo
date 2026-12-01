import torch
from pathlib import Path
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = Path("_local/models/qwen/base")
ADAPTER = Path("_local/models/qwen/adapter")
OUTPUT = Path("_local/models/qwen/merged")

if OUTPUT.exists() and any(OUTPUT.iterdir()):
    raise RuntimeError(f"Папка {OUTPUT} уже не пустая. Останавливаемся.")

OUTPUT.mkdir(parents=True, exist_ok=True)
torch.set_num_threads(6)

print("1. Загружаем базовую Qwen в BF16...", flush=True)

model = AutoModelForCausalLM.from_pretrained(
    BASE,
    torch_dtype=torch.bfloat16,
    low_cpu_mem_usage=True,
    device_map="cpu",
)

print("2. Подключаем LoRA-адаптер...", flush=True)
model = PeftModel.from_pretrained(model, ADAPTER)

print("3. Объединяем веса...", flush=True)
model = model.merge_and_unload(safe_merge=True)

print("4. Сохраняем объединённую модель...", flush=True)
model.save_pretrained(
    OUTPUT,
    safe_serialization=True,
    max_shard_size="2GB",
)

tokenizer = AutoTokenizer.from_pretrained(BASE)
tokenizer.save_pretrained(OUTPUT)

print("ГОТОВО! Объединённая модель сохранена:", OUTPUT.resolve())