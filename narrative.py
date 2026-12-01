from bs4 import BeautifulSoup
import re

def inspect_document(file_path):
    with open(file_path, 'r', encoding='UTF-8') as f:
        soup = BeautifulSoup(f, 'html.parser')

        heading = soup.find_all(
            lambda x: x.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'div', 'span']
            and x.get_text(strip=True).upper() == 'RISK FACTORS'
        )
        section_text = []

    return heading

print(inspect_document('assets/Anthropic, PBC - 424(b)(4).html'))
