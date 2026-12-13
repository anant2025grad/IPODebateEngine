from bs4 import BeautifulSoup, NavigableString, Comment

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

def inspect_anchor(file_path, section_name):
    with open(file_path, 'r', encoding='UTF-8') as f:
        soup = BeautifulSoup(f.read(), 'lxml')

    links = soup.find_all('a', href=True)

    for link in links:
        text = link.get_text(' ', strip=True)

        if text.upper() == section_name.upper():
            href = link['href']

            if not href.startswith('#'):
                continue

            anchor_id = href[1:]

            target = soup.find(id = anchor_id)

            if target is None:
                target = soup.find('a', attrs={'name' : anchor_id})


            print("Section:", text)
            print("Hyperlink:", href)
            print("Anchor ID:", anchor_id)

            if target is not None:
                print("Target tag:", target.name)
                print("Target attributes:", target.attrs)
                print("Target HTML:")
                print(target.prettify()[:1500])

                print("\nParent HTML:")
                print(target.parent.prettify()[:1500])
            else:
                print("Anchor target not found")

            print("-" * 60)


def parse_style(style):
    properties = {}

    for declaration in style.split(';'):
        if ':' not in declaration:
            continue

        key, value = declaration.split(':', 1)
        properties[key.strip()] = value.strip()

    return properties

def discover_sections(file_path):
    with open(file_path, 'r', encoding='UTF-8') as f:
        soup = BeautifulSoup(f.read(), 'lxml')

    fonts = soup.find_all('font', style=True)

    sections = []
    processed_parents = set()

    for font in fonts:
        style = font.get('style', '')

        if (
            'font-size:20pt' in style
            and 'font-weight:bold' in style
            and 'Helvetica' in style
        ):
            parent = font.parent
            parent_id = id(parent)

            if parent_id in processed_parents:
                continue

            text = parent.get_text(' ', strip=True)
            processed_parents.add(parent_id)

            if text:
                sections.append({
                    'heading': text,
                    'style': parse_style(parent.get('style', '')),
                    'container_id': id(parent.parent),
                    'element': parent
                })

    return sections

def parse_coordinate(value):
    if value is None:
        return None

    try:
        return float(value.replace("pt", ""))
    except ValueError:
        return None

def merge_headings(sections):
    merged = []

    for section in sections:
        current_top = parse_coordinate(
            section["style"].get("top")
        )

        if merged:
            previous = merged[-1]

            same_container = (
                section["container_id"] == previous["container_id"]
            )

            if (
                same_container
                and current_top is not None
                and previous["last_top"] is not None
            ):
                distance = current_top - previous["last_top"]

                if 22 <= distance <= 26:
                    previous["heading"] += " " + section["heading"]
                    previous["last_top"] = current_top
                    previous['end_element'] = section["element"]
                    continue

        merged.append({
            "heading": section["heading"],
            "container_id": section["container_id"],
            "start_top": current_top,
            "last_top": current_top,
            'start_element': section["element"],
            'end_element': section["element"],
        })

    return merged

def extract_section(current_section, next_section=None):
    start_element = current_section["end_element"]

    stop_element = (
        next_section["start_element"]
        if next_section is not None
        else None
    )

    text_parts = []

    for element in start_element.next_elements:

        if element is stop_element:
            break

        if not isinstance(element, NavigableString):
            continue

        if isinstance(element, Comment):
            continue

        if any(parent is start_element for parent in element.parents):
            continue

        if any(
            parent.name in ["script", "style", "noscript"]
            for parent in element.parents
        ):
            continue

        text = str(element).strip()

        if text:
            text_parts.append(text)

    return " ".join(text_parts)

if __name__ == "__main__":
    file_path = "assets/Anthropic, PBC - 424(b)(4).html"

    sections = discover_sections(file_path)
    merged_sections = merge_headings(sections)

    print(f"Original headings: {len(sections)}")
    print(f"Merged headings: {len(merged_sections)}")

    for i, section in enumerate(merged_sections, start=1):
        print(f"Section {i}. {section['heading']}")

    for section in merged_sections:
        if (
            section["heading"] == "Risk Factors"
            or section["heading"].startswith("Management’s Discussion")
        ):
            print("\nHeading:", section["heading"])

            print("Start element:")
            print(section["start_element"].get_text(" ", strip=True))

            print("End element:")
            print(section["end_element"].get_text(" ", strip=True))

            print(
                "Same element:",
                section["start_element"] is section["end_element"]
            )

    for i, section in enumerate(merged_sections):
        if section["heading"] == "Risk Factors":
            next_section = merged_sections[i + 1]

            content = extract_section(section, next_section)

            print("\nSection:", section["heading"])
            print("Characters:", len(content))
            print("Words:", len(content.split()))

            print("\nFirst 1500 characters:")
            print(content[:1500])

            print("\nLast 1000 characters:")
            print(content[-1000:])

            break
