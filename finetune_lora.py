import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model, TaskType
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
)
from trl import SFTConfig, SFTTrainer
import os
import re

# Configuration
MODEL_NAME = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
DATA_FILE = r"d:\DFT\electrocatalytic_db\data\instruction_tuning_data_json.json"
OUTPUT_DIR = r"d:\DFT\electrocatalytic_db\lora_checkpoints_json"


def find_latest_checkpoint(output_dir):
    if not os.path.isdir(output_dir):
        return None
    checkpoints = []
    for name in os.listdir(output_dir):
        match = re.match(r"checkpoint-(\d+)$", name)
        if match:
            checkpoints.append((int(match.group(1)), os.path.join(output_dir, name)))
    if not checkpoints:
        return None
    checkpoints.sort(key=lambda x: x[0])
    return checkpoints[-1][1]

def train():
    print("Loading tokenizer and model...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenizer.pad_token = tokenizer.eos_token # Fix padding token

    # Load Model (in 8-bit or 4-bit if possible, avoiding bitsandbytes dependency issues on Windows by using standard float16 for now)
    # Windows bitsandbytes support can be tricky. Defaulting to float16 which fits 1.1B model easily on most cards.
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_NAME,
        dtype=torch.float16,
        device_map="auto"
    )

    # LoRA Configuration
    peft_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        inference_mode=False,
        r=8,              # Rank
        lora_alpha=32,    # Alpha
        lora_dropout=0.1,  # Dropout
        target_modules=["q_proj", "v_proj"] # Target attention layers (standard for Llama)
    )

    model = get_peft_model(model, peft_config)
    model.print_trainable_parameters()

    # Load Dataset
    print("Loading dataset...")
    dataset = load_dataset("json", data_files=DATA_FILE, split="train")

    def formatting_prompts_func(example):
        return (
            "<|system|>\n"
            "You are a chemistry IE assistant. Return only strict JSON with keys: materials, products, efficiency. "
            "Each value must be an array of strings. Do not output any extra text.\n"
            "<|end|>\n"
            f"<|user|>\n{example['instruction']}\n\n"
            f"Context:\n{example['input']}<|end|>\n"
            f"<|assistant|>\n{example['output']}<|end|>"
        )

    # Training Arguments
    training_args = SFTConfig(
        output_dir=OUTPUT_DIR,
        per_device_train_batch_size=2,
        gradient_accumulation_steps=4,
        num_train_epochs=3,
        learning_rate=2e-4,
        logging_steps=10,
        save_steps=100,
        fp16=True if torch.cuda.is_available() else False,
        optim="adamw_torch",
        max_length=1024
    )

    # Trainer
    trainer = SFTTrainer(
        model=model,
        train_dataset=dataset,
        formatting_func=formatting_prompts_func,
        processing_class=tokenizer,
        args=training_args,
    )

    print("Starting training...")
    resume_ckpt = find_latest_checkpoint(OUTPUT_DIR)
    if resume_ckpt:
        print(f"Resuming from checkpoint: {resume_ckpt}")
    trainer.train(resume_from_checkpoint=resume_ckpt)
    
    print("Training complete. Saving model...")
    trainer.save_model(OUTPUT_DIR)
    print(f"LoRA adapters saved to {OUTPUT_DIR}")

if __name__ == "__main__":
    train()
