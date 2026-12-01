from bs4 import BeautifulSoup
import re

def inspect_document(file_path):
    with open(file_path, 'r', encoding='UTF-8') as f:
        soup = BeautifulSoup(f.read(), 'lxml')

        headings = soup.find_all(
            lambda tag: tag.name in [
                'h1', 'h2',
                'h3', 'h4',
                'h5', 'h6',
                'p', 'div',
                'span', 'font',
                'a', 'b'
            ]
            and tag.get_text(' ', strip=True).upper() == 'RISK FACTORS'
        )

        print(f'Total Matches Found: {len(headings)}')

        for i, heading in enumerate(headings, start=1):
            print(f'\nMatch #{i}')
            print('-' * 60)

            print("Tag:", heading.name)
            print("Attributes:", heading.attrs)
            print("Text:", heading.get_text(" ", strip=True))

            parent = heading.parent

            print("Parent tag:", parent.name)
            print("Parent attributes:", parent.attrs)

            print("\nSurrounding HTML:")
            print(parent.prettify()[:1000])

    return headings

if __name__ == '__main__':
    inspect_document('assets/Anthropic, PBC - 424(b)(4).html')
