import json
import os

input_file = r'd:\DFT\electrocatalytic_db\gold_corpus\outcome0702.jsonl'
output_file = r'd:\DFT\electrocatalytic_db\data\instruction_tuning_data.json'

def convert_to_instruction_format():
    if not os.path.exists(input_file):
        print(f"Input file not found: {input_file}")
        return

    instruction_data = []
    
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                entry = json.loads(line)
                
                # Extract Data
                # 'data' field contains "Title: ...\nAbstract: ..."
                # 'label' contains [[start, end, type], ...]
                
                raw_text = entry.get('data', '')
                labels = entry.get('label', [])
                
                if not raw_text or not labels:
                    continue
                
                # Create the "Target" answer from labels
                # We want a structured natural language answer.
                # E.g. "The material is Cu nanoparticles. The method is electrodeposition."
                
                # Group entities by type
                entities = {"material": [], "method": [], "product": [], "Faradaicefficiency": []}
                
                for start, end, label_type in labels:
                    # Extract the text span
                    # Need to be careful with indices. 
                    # The indices in outcome0702.jsonl seem to be character indices into 'data'.
                    entity_text = raw_text[start:end]
                    
                    # Normalize label type (handle variations)
                    norm_type = "other"
                    if "material" in label_type.lower() or "cu" in label_type.lower(): norm_type = "material"
                    elif "method" in label_type.lower() or "defect" in label_type.lower(): norm_type = "method"
                    elif "product" in label_type.lower() or "co" in label_type.lower() or "hcooh" in label_type.lower(): norm_type = "product"
                    elif "faradaic" in label_type.lower() or "fe" in label_type.lower(): norm_type = "Faradaicefficiency"
                    
                    # Add to list if valid
                    if norm_type in entities:
                        entities[norm_type].append(entity_text)

                # Construct the Output Response
                response_parts = []
                if entities["material"]:
                    response_parts.append(f"Materials: {', '.join(set(entities['material']))}")
                if entities["method"]:
                    response_parts.append(f"Methods: {', '.join(set(entities['method']))}")
                if entities["product"]:
                    response_parts.append(f"Products: {', '.join(set(entities['product']))}")
                if entities["Faradaicefficiency"]:
                    response_parts.append(f"Efficiency: {', '.join(set(entities['Faradaicefficiency']))}")
                
                if not response_parts:
                    continue # Skip if no entities found
                    
                output_text = "; ".join(response_parts) + "."

                # Create Instruction Item
                # Format for TinyLlama / Alpaca:
                # {
                #   "instruction": "...",
                #   "input": "...",
                #   "output": "..."
                # }
                
                item = {
                    "instruction": "Identify the electrocatalyst materials, synthesis methods, products, and efficiency metrics from the following text.",
                    "input": raw_text,
                    "output": output_text
                }
                
                instruction_data.append(item)
                
            except Exception as e:
                print(f"Error processing line: {e}")
                continue
                
    # Save to JSON
    with open(output_file, 'w', encoding='utf-8') as out:
        json.dump(instruction_data, out, indent=2, ensure_ascii=False)
        
    print(f"Successfully converted {len(instruction_data)} entries to instruction format.")
    print(f"Saved to {output_file}")

if __name__ == "__main__":
    convert_to_instruction_format()
