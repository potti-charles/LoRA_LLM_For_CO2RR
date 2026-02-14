import fitz
import os
import re

pdf_dir = r'd:\DFT\electrocatalytic_db\gold_corpus\pdfs'
output_file = r'd:\DFT\electrocatalytic_db\data\inference.txt'

def extract_text_from_pdfs():
    if not os.path.exists(pdf_dir):
        print(f"Directory {pdf_dir} does not exist.")
        return
        
    pdf_files = [f for f in os.listdir(pdf_dir) if f.endswith('.pdf')]
    print(f"Found {len(pdf_files)} PDFs in {pdf_dir}")
    
    with open(output_file, 'w', encoding='utf-8') as out:
        for filename in pdf_files:
            filepath = os.path.join(pdf_dir, filename)
            doc = fitz.open(filepath)
            
            full_text = ""
            for page in doc:
                full_text += page.get_text()
                
            # Basic cleaning and tokenization
            # Mimic the tokenization typically used (whitespace split)
            # We treat everything as "O" label for inference
            
            # Simple sentence splitting heuristic (by period, but be careful with scientific notation)
            # For simplicity, we can treat the whole doc as one sequence or split by lines/paragraphs.
            # run_ner.py expects "one word one label per line, empty line for sentence break"
            
            sentences = re.split(r'(?<!\d)\.(?!\d)', full_text.replace('\n', ' '))
            
            for sentence in sentences:
                tokens = sentence.split()
                if not tokens:
                    continue
                    
                for token in tokens:
                    # Clean token?
                    # Keep it simple
                    out.write(f"{token} O\n")
                out.write("\n") # Sentence break
                
            print(f"Processed {filename}")
            
    print(f"Saved inference data to {output_file}")

if __name__ == "__main__":
    extract_text_from_pdfs()
