import os
import re
import time
import requests
import random
from bs4 import BeautifulSoup

# Configuration
input_file = r'd:\DFT\electrocatalytic_db\gold_corpus\doi_links.md'
output_dir = r'd:\DFT\electrocatalytic_db\gold_corpus\pdfs'
user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'

def download_pdfs(limit=5):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    print(f"Reading from {input_file}...")
    
    entries = []
    current_title = None
    
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('- **'):
                current_title = line[4:-2] # Remove '- **' and '**'
            elif line.startswith('<https://doi.org/') and current_title:
                url = line[1:-1] # Remove '<' and '>'
                entries.append((current_title, url))
                current_title = None

    print(f"Found {len(entries)} articles. Processing the first {limit}...")

    success_count = 0
    headers = {
        'User-Agent': user_agent,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Referer': 'https://scholar.google.com/',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'cross-site',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }

    for i, (title, doi_url) in enumerate(entries[:limit]):
        # Sanitize filename
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)[:150]
        pdf_path = os.path.join(output_dir, f"{safe_title}.pdf")
        
        if os.path.exists(pdf_path):
            print(f"[{i+1}/{limit}] Skipping existing: {safe_title}")
            continue

        print(f"[{i+1}/{limit}] Processing: {title}")
        print(f"  -> DOI: {doi_url}")
        
        try:
            # 1. Resolve DOI to Landing Page
            print("  -> Fetching landing page...")
            session = requests.Session()
            resp = session.get(doi_url, headers=headers, allow_redirects=True, timeout=15)
            
            print(f"  -> Landing Page Status: {resp.status_code}")
            if resp.status_code != 200:
                print(f"  -> Failed to load page.")
                continue

            # 2. Parse HTML for PDF Meta Tag
            soup = BeautifulSoup(resp.text, 'html.parser')
            pdf_meta = soup.find('meta', {'name': 'citation_pdf_url'})
            
            if not pdf_meta:
                # Try finding standard PDF link patterns if meta tag is missing
                pdf_link = soup.find('a', href=re.compile(r'.*\.pdf$'))
                if pdf_link:
                    pdf_url = pdf_link['href']
                    # Handle relative URLs
                    if not pdf_url.startswith('http'):
                        from urllib.parse import urljoin
                        pdf_url = urljoin(resp.url, pdf_url)
                else:
                    print(f"  -> No PDF link found in metadata.")
                    # Save HTML for inspection
                    debug_file = os.path.join(output_dir, f"debug_{safe_title[:20]}.html")
                    with open(debug_file, "w", encoding="utf-8") as f:
                        f.write(resp.text)
                    print(f"  -> Saved debug HTML to {debug_file}")
                    continue
            else:
                pdf_url = pdf_meta['content']

            print(f"  -> Found PDF URL: {pdf_url}")

            # 3. Download PDF
            print("  -> Downloading PDF...")
            pdf_resp = session.get(pdf_url, headers=headers, stream=True, timeout=30)
            
            if pdf_resp.status_code == 200 and 'application/pdf' in pdf_resp.headers.get('Content-Type', ''):
                with open(pdf_path, 'wb') as f:
                    for chunk in pdf_resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                print(f"  -> Saved to {pdf_path}")
                success_count += 1
            else:
                print(f"  -> Failed to download PDF (Status: {pdf_resp.status_code}, Type: {pdf_resp.headers.get('Content-Type')})")
                if pdf_resp.status_code == 403:
                     print("  -> Access Forbidden (403). Maybe IP not authorized or blocking Python requests.")

        except Exception as e:
            print(f"  -> Error: {e}")
        
        # Be polite to the server
        sleep_time = random.uniform(5, 15)
        print(f"  -> Sleeping for {sleep_time:.2f}s...")
        time.sleep(sleep_time)

    print(f"\nDownload complete. Successfully downloaded {success_count} PDFs.")

if __name__ == "__main__":
    # Process all articles
    download_pdfs(limit=1000)
