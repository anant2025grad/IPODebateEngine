
import json
from bs4 import BeautifulSoup, NavigableString, Comment


TARGET_SECTIONS = {
    "The Offering": "offering",
    "Risk Factors": "risk_factors",
    "Use of Proceeds": "use_of_proceeds",
    "Capitalization": "capitalization",
    "Dilution": "dilution",
    "Management’s Discussion and Analysis of Financial Condition and Results of Operations": "management_discussion",
    "Business": "business",
    "Our Governance Structure and Its Goals": "governance",
    "Concurrent Private Placement": "private_placement"
}


def inspect_document(file_path):
    with open(file_path, 'r', encoding='UTF-8') as f:
        soup = BeautifulSoup(f.read(), 'lxml')

    headings = soup.find_all(
        lambda tag: tag.name in [
            'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
            'p', 'div', 'span', 'font', 'a', 'b'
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

            target = soup.find(id=anchor_id)

            if target is None:
                target = soup.find('a', attrs={'name': anchor_id})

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
                    previous["end_element"] = section["element"]
                    continue

        merged.append({
            "heading": section["heading"],
            "container_id": section["container_id"],
            "start_top": current_top,
            "last_top": current_top,
            "start_element": section["element"],
            "end_element": section["element"]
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

    else:
        if stop_element is not None:
            raise ValueError("Next section boundary was not reached.")

    return " ".join(text_parts)


def build_narrative_evidence(merged_sections):
    narrative_evidence = {}

    for i, section in enumerate(merged_sections):

        heading = section["heading"]

        if heading not in TARGET_SECTIONS:
            continue

        key = TARGET_SECTIONS[heading]

        if key in narrative_evidence:
            raise ValueError(f"Duplicate target section: {heading}")

        next_section = (
            merged_sections[i + 1]
            if i + 1 < len(merged_sections)
            else None
        )

        content = extract_section(section, next_section)

        if not content:
            print(f"WARNING: Empty section: {heading}")

        narrative_evidence[key] = {
            "heading": heading,
            "word_count": len(content.split()),
            "character_count": len(content),
            "content": content
        }

    return narrative_evidence


def validate_narrative_evidence(narrative_evidence):
    expected_sections = set(TARGET_SECTIONS.values())
    extracted_sections = set(narrative_evidence.keys())

    missing_sections = expected_sections - extracted_sections

    empty_sections = [
        key
        for key, section in narrative_evidence.items()
        if not section["content"].strip()
    ]

    if missing_sections:
        print("\nWARNING: Missing sections:")

        for section in sorted(missing_sections):
            print(f" - {section}")

    if empty_sections:
        print("\nWARNING: Empty sections:")

        for section in empty_sections:
            print(f" - {section}")

    return not missing_sections and not empty_sections


def export_narrative_evidence(narrative_evidence, file_path):
    evidence = {
        "metadata": {
            "company": "Anthropic, PBC",
            "filing_type": "424B4",
            "source_file": "Anthropic, PBC - 424(b)(4).html",
            "section_count": len(narrative_evidence),
            "total_word_count": sum(
                section["word_count"]
                for section in narrative_evidence.values()
            ),
            "total_character_count": sum(
                section["character_count"]
                for section in narrative_evidence.values()
            )
        },
        "sections": narrative_evidence
    }

    with open(file_path, 'w', encoding='UTF-8') as f:
        json.dump(
            evidence,
            f,
            ensure_ascii=False,
            indent=4,
            allow_nan=False
        )


def main():
    file_path = "assets/Anthropic, PBC - 424(b)(4).html"

    print("Discovering prospectus sections...")

    sections = discover_sections(file_path)
    merged_sections = merge_headings(sections)

    print(f"Original headings: {len(sections)}")
    print(f"Merged headings: {len(merged_sections)}")

    print("\nExtracting narrative evidence...")

    narrative_evidence = build_narrative_evidence(
        merged_sections
    )

    print("\n" + "=" * 60)
    print("NARRATIVE EVIDENCE SUMMARY")
    print("=" * 60)

    for key, section in narrative_evidence.items():
        print(f"\nSection: {key}")
        print(f"Heading: {section['heading']}")
        print(f"Words: {section['word_count']:,}")
        print(f"Characters: {section['character_count']:,}")

    total_words = sum(
        section["word_count"]
        for section in narrative_evidence.values()
    )

    total_characters = sum(
        section["character_count"]
        for section in narrative_evidence.values()
    )

    print("\n" + "=" * 60)
    print(f"Total sections: {len(narrative_evidence)}")
    print(f"Total words: {total_words:,}")
    print(f"Total characters: {total_characters:,}")
    print("=" * 60)

    if validate_narrative_evidence(narrative_evidence):
        print("\nNarrative evidence validation passed.")

        export_narrative_evidence(
            narrative_evidence,
            "narrative_evidence.json"
        )

        print("Narrative evidence successfully exported.")
    else:
        print("\nValidation failed. Evidence was not exported.")


if __name__ == "__main__":
    main()
