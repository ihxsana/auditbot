import re

def parse_ddl_tables(schema_ddl: str) -> list[tuple[str, str, int, int, str]]:
    """
    Splits DDL by CREATE TABLE boundaries.
    Returns a list of tuples: (full_section_text, table_name, paren_start_idx, paren_end_idx, columns_body_text)
    """
    table_sections = re.split(
        r'(?=CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?)',
        schema_ddl, flags=re.IGNORECASE
    )
    out = []
    for section in table_sections:
        table_header = re.match(
            r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:"?\w+"?\.)?"?(\w+)"?\s*\(',
            section.strip(), re.IGNORECASE
        )
        if not table_header:
            continue
        table_name = table_header.group(1)

        paren_start = section.find('(')
        if paren_start == -1:
            continue
        
        depth = 0
        paren_end = -1
        for ci, ch in enumerate(section[paren_start:], start=paren_start):
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    paren_end = ci
                    break
        if paren_end == -1:
            continue
        col_body = section[paren_start+1:paren_end]
        out.append((section, table_name, paren_start, paren_end, col_body))
    return out

def get_defined_tables(schema_ddl: str) -> set[str]:
    """Returns a set of lowercase defined table names in the schema."""
    defined_tables = set()
    for m in re.finditer(
        r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:"?\w+"?\.)?"?(\w+)"?\s*\(',
        schema_ddl,
        re.IGNORECASE,
    ):
        defined_tables.add(m.group(1).lower())
    return defined_tables
