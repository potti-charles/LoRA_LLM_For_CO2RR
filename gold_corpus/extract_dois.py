import json
import re
import os
import requests

file_path = r'd:\DFT\electrocatalytic_db\gold_corpus\outcome0702.jsonl'
output_file = r'd:\DFT\electrocatalytic_db\gold_corpus\doi_links.md'

def extract_dois():
    dois = []
    print(f"Reading from {file_path}...")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    with open(output_file, 'w', encoding='utf-8') as out:
        for line in lines:
            try:
                entry = json.loads(line)
                data = entry.get('data', '')
                # Look for Doi: ...
                # The format in the file seems to be "Doi:..." at the end of the text
                match = re.search(r'Doi:\s*(\S+)', data)
                if match:
                    raw_doi = match.group(1)
                    # The dataset appears to use '_' instead of '/' as the DOI separator in some cases?
                    # Typical DOI is 10.xxxx/yyyyy
                    # The file has 10.1021_acs.jpcc...
                    # We will replace the first underscore with a slash if it looks like a prefix separator
                    
                    if '_' in raw_doi and '/' not in raw_doi:
                         clean_doi = raw_doi.replace('_', '/', 1)
                    else:
                         clean_doi = raw_doi

                    if clean_doi.lower() in ['no', 'none', 'nan', 'null']:
                        continue

                    url = f"https://doi.org/{clean_doi}"
                    
                    # Extract title
                    title_match = re.search(r'Title:(.*?)\\n', data)
                    if not title_match:
                         title_match = re.search(r'Title:(.*?)\n', data)
                    
                    title = title_match.group(1).strip() if title_match else "Unknown Title"

                    dois.append((title, url))
                    # out.write(f"{title}\n{url}\n\n")
            except json.JSONDecodeError:
                continue

    # Write to a CSV-like format or Markdown for better readability
    with open(output_file, 'w', encoding='utf-8') as out:
        out.write("# Article List\n\n")
        for title, url in dois:
             out.write(f"- **{title}**\n  <{url}>\n")

    print(f"Found {len(dois)} valid DOIs. Saved list to {output_file}")

    
    # Optional: Check validity of first few to ensure format is correct
    print("Verifying first 5 URLs...")
    for title, url in dois[:5]:
        try:
            r = requests.head(url, allow_redirects=True, timeout=5)
            print(f"[{r.status_code}] {url} -> {r.url}")
        except Exception as e:
            print(f"[Error] {url}: {e}")


if __name__ == "__main__":
    extract_dois()
