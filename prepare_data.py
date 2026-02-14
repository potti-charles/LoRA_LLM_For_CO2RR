import json
import os
import random
from sklearn.model_selection import train_test_split

input_file = r'd:\DFT\electrocatalytic_db\gold_corpus\outcome0702.jsonl'
output_dir = r'd:\DFT\electrocatalytic_db\data'

def tokenize_and_tag(text, labels):
    # Sort labels by start index
    labels.sort(key=lambda x: x[0])
    
    tokens = text.split()
    token_tags = []
    
    char_cursor = 0
    
    for token in tokens:
        # Find token start (skip whitespace)
        try:
            start_index = text.index(token, char_cursor)
        except ValueError:
            # Should not happen if split() works correctly implies token sits in text
            print(f"Warning: Token '{token}' not found after index {char_cursor}")
            start_index = char_cursor # Fallback
            
        end_index = start_index + len(token)
        char_cursor = end_index
        
        tag = 'O'
        for label_start, label_end, label_type in labels:
            # Check overlap
            if start_index >= label_start and start_index < label_end:
                 if start_index == label_start:
                     tag = f"B-{label_type}"
                 else:
                     tag = f"I-{label_type}"
                 break # Assume non-overlapping labels
            elif start_index >= label_end:
                continue
            elif end_index > label_start and start_index < label_start:
                # Token bridges the start of a label (rare if tokenization is good)
                tag = f"B-{label_type}" # or ignore
                break
                
        token_tags.append((token, tag))
        
    return token_tags

def process_data():
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    data_entries = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                entry = json.loads(line)
                data_entries.append(entry)
            except:
                continue
                
    print(f"Loaded {len(data_entries)} entries.")
    
    # Split data
    train, test = train_test_split(data_entries, test_size=0.2, random_state=42)
    dev, test = train_test_split(test, test_size=0.5, random_state=42)
    
    datasets = {'new_train.txt': train, 'new_dev.txt': dev, 'new_test.txt': test}
    
    for filename, entries in datasets.items():
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as out:
            for entry in entries:
                text = entry['data']
                labels = entry.get('label', [])
                
                # Check formatting validity
                if not isinstance(labels, list):
                     labels = []
                
                # Filter valid labels [start, end, type]
                valid_labels = [l for l in labels if isinstance(l, list) and len(l) == 3]
                
                # Define mappings
                method_labels = ['defect', 'alloy','structure control', 'interface modification', 'atomic level dispersion', 'composite', 'surface modification', 'surface/interface modification']
                material_labels = ['Cu', 'Cu/C', 'CuOx', 'CuSx', 'CuNx', 'Cu-M', 'CuMOx', 'Cu-MOF', 'Cu(Ox)-M(OH)x', 'Cu-molecular complex', 'Cu-LDH', 'CuMSx', 'CuPx', 'M+CuOx', 'Cu-MXene', 'Cu-MOx', 'Cu molecular complex', 'CuI', 'CuSex', 'CuOx-MOx', 'Cu-MSx']
                product_labels = ['CO', 'HCOOH', 'HCHO', 'CH4', 'CH3OH', 'C2H4', 'C2H5OH', 'acetone', 'C2+', 'propanol', 'syngas', 'C2H6', 'propanal', 'CH3COOH', 'CH3CHO', 'Syngas']
                
                mapped_labels_list = []
                for start, end, ltype in valid_labels:
                    coarse_type = "O"
                    if ltype in method_labels:
                        coarse_type = "method"
                    elif ltype in material_labels:
                        coarse_type = "material"
                    elif ltype in product_labels:
                        coarse_type = "product"
                    elif "Faradaic" in ltype or ltype == "VE": # Assuming VE is unlikely but possible
                        coarse_type = "Faradaicefficiency"
                    else:
                        # Fallback heuristic
                        if ltype.startswith('Cu'):
                             coarse_type = "material"
                        elif ltype in ['FE', 'total FE']:
                             coarse_type = "Faradaicefficiency"
                        else:
                             # print(f"Unknown label type: {ltype}")
                             continue # Skip unknown types to avoid noise

                    if coarse_type != "O":
                        mapped_labels_list.append((start, end, coarse_type)) # Use tuple

                token_tags = tokenize_and_tag(text, mapped_labels_list) # use mapped_labels_list
                
                for token, tag in token_tags:
                    out.write(f"{token} {tag}\n")
                out.write("\n") # Sentence separator
                
    print("Data preparation complete.")

if __name__ == "__main__":
    process_data()
