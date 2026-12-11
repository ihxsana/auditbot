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


def split_top_level_commas(body: str) -> list[str]:
    """Split a CREATE TABLE body on commas outside parentheses and quotes."""
    parts: list[str] = []
    cur: list[str] = []
    depth = 0
    in_sq = False
    in_dq = False
    for ch in body:
        if ch == "'" and not in_dq:
            in_sq = not in_sq
        elif ch == '"' and not in_sq:
            in_dq = not in_dq
        elif not in_sq and not in_dq:
            if ch == '(':
                depth += 1
            elif ch == ')' and depth > 0:
                depth -= 1
            elif ch == ',' and depth == 0:
                parts.append("".join(cur).strip())
                cur = []
                continue
        cur.append(ch)
    if cur:
        tail = "".join(cur).strip()
        if tail:
            parts.append(tail)
    return parts


def find_table_body(ddl: str, table: str) -> str | None:
    """Locate the parenthesized column body for ``table`` in ``ddl``."""
    if not ddl or not table:
        return None
    ddl_clean = re.sub(r'--.*$', '', ddl, flags=re.MULTILINE)
    target_low = table.strip().strip('"').strip('`').lower()
    for _section, tbl_name, _ps, _pe, col_body in parse_ddl_tables(ddl_clean):
        if tbl_name.lower() == target_low:
            return col_body
    return None


def get_column_type(ddl: str, table: str, column: str) -> str:
    """Return the declared SQL type of ``table.column``, or 'unknown'."""
    col_body = find_table_body(ddl, table)
    if not col_body or not column:
        return "unknown"
    col_low = column.strip().strip('"').strip('`').lower()
    for line in split_top_level_commas(col_body):
        m = re.match(r'^["`]?(\w+)["`]?\s+(\w+(?:\s*\([^)]+\))?)', line, re.IGNORECASE)
        if m and m.group(1).lower() == col_low:
            return m.group(2).lower()
    return "unknown"


def get_table_pk(ddl: str, table: str) -> str | None:
    """Return the first declared primary key column name for ``table``, or None."""
    col_body = find_table_body(ddl, table)
    if not col_body:
        return None
    for line in split_top_level_commas(col_body):
        pk_tbl = re.match(
            r'^(?:CONSTRAINT\s+["`]?\w+["`]?\s+)?PRIMARY\s+KEY\s*\(\s*["`]?(\w+)["`]?',
            line,
            re.IGNORECASE,
        )
        if pk_tbl:
            return pk_tbl.group(1)
        if re.search(r'\bPRIMARY\s+KEY\b', line, re.IGNORECASE):
            col_m = re.match(r'^["`]?(\w+)["`]?\s+', line)
            if col_m and col_m.group(1).upper() not in {"PRIMARY", "CONSTRAINT"}:
                return col_m.group(1)
    return None
