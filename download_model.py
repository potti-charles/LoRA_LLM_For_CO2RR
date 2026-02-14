import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_name = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"

def download_model():
    print(f"Starting download for: {MODEL_name}")
    print("This may take a few minutes depending on your internet connection...")
    
    try:
        # Download Tokenizer
        print("Downloading tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained(MODEL_name)
        print("Tokenizer downloaded successfully.")
        
        # Download Model
        print("Downloading model...")
        model = AutoModelForCausalLM.from_pretrained(
            MODEL_name, 
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto"
        )
        print("Model downloaded and loaded successfully!")
        
        # Save locally (optional, but good for caching confirmation)
        # Transformers caches by default in ~/.cache/huggingface, so no need to explicitly save_pretrained 
        # unless user wants a specific local dir. We will rely on default cache.
        
    except Exception as e:
        print(f"Error downloading model: {e}")

if __name__ == "__main__":
    download_model()
