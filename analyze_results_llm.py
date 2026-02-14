import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
import os
import re

# Configuration
# TinyLlama is a great small model (1.1B parameters) that fits in modest consumer hardware
# You can also try "microsoft/phi-2" (2.7B) if you have more VRAM
MODEL_name = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
INPUT_FILE = r'd:\DFT\electrocatalytic_db\out_base_method\entity_results.txt'
OUTPUT_REPORT = r'd:\DFT\electrocatalytic_db\analysis_report.md'

def analyze_with_llm():
    if not os.path.exists(INPUT_FILE):
        print(f"Input file not found: {INPUT_FILE}")
        print("Please run the NER inference step first.")
        return

    print(f"Loading model: {MODEL_name}...")
    try:
        tokenizer = AutoTokenizer.from_pretrained(MODEL_name)
        model = AutoModelForCausalLM.from_pretrained(
            MODEL_name, 
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto"
        )
        pipe = pipeline("text-generation", model=model, tokenizer=tokenizer)
    except Exception as e:
        print(f"Error loading model: {e}")
        return

    # Parse entity_results.txt
    # Format from run_ner.py is:
    # Text
    # Entity1 Entity2 ~start end
    # Example:
    # Cu nanoparticles were synthesized by electrodeposition.
    # Cu nanoparticles material electrodeposition method
    
    extracted_tuples = []
    current_sentence = None
    
    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        content = f.read()

    lines = content.split('\n')
    for i, line in enumerate(lines):
        line = line.strip()
        if not line: continue
        
        # Heuristic: Odd lines are sentences, Even lines are entities (in simple case, but run_ner output is tricky)
        # Actually run_ner.py writes:
        # writer.write(text+'\n')
        # ... logic for entities ...
        # writer.write('\n')
        # So it's alternating blocks.
        
        # Let's extract lines that contain keywords like "material", "method", "product", "efficiency"
        # And try to group them.
        
        if "material" in line or "method" in line or "efficiency" in line or "product" in line:
            # Clean up the span indices (e.g. "~10 20")
            clean_line = re.sub(r'~\d+ \d+', '', line)
            extracted_tuples.append(clean_line)

    # Summarize top findings
    summary_text = "\n".join(extracted_tuples[:50]) # Take top 50 findings for context limit
    
    prompt = f"""
    You are an expert material scientist. Below are extracted entities from recent literature on electrocatalytic CO2 reduction.
    Focus on:
    1. High-efficiency catalysts (Material).
    2. Effective synthesis techniques (Method).
    3. Target products (Product).

    Extracted Data:
    {summary_text}

    Question: Summarize the most promising catalyst synthesis methods found in these excerpts. Which method appears to yield the best results?
    """
    
    formatted_prompt = f"<|system|>\nYou are a helpful chemistry research assistant.<|end|>\n<|user|>\n{prompt}\n<|assistant|>"
    
    print("Generating analysis...")
    # Use pipeline for generation
    generator = pipeline('text-generation', model=MODEL_name, device_map="auto")
    outputs = generator(
        formatted_prompt, 
        max_new_tokens=512, 
        do_sample=True, 
        temperature=0.7, 
        top_k=50, 
        top_p=0.95
    )
    
    generated_text = outputs[0]['generated_text']
    
    # Extract just the answer part
    answer = generated_text.split("<|assistant|>")[-1].strip()
    
    print("\n--- LLM Analysis ---")
    print(answer)
    
    with open(OUTPUT_REPORT, 'w', encoding='utf-8') as f:
        f.write(f"# Automated Literature Analysis Report\n\n")
        f.write(f"**Model:** {MODEL_name}\n\n")
        f.write(f"## Analysis\n{answer}\n")
        
    print(f"\nReport saved to {OUTPUT_REPORT}")

if __name__ == "__main__":
    analyze_with_llm()
