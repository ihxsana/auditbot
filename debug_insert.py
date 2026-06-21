import re as _re
import sys
sys.path.insert(0, '/home/ihxsan/projects/DB-Doc')
from tests.test_schemas import SUPABASE_DDL

_lines = SUPABASE_DDL.split('\n')
print(f"Total lines: {len(_lines)}")
_i = 0
_loops = 0
while _i < len(_lines):
    _loops += 1
    if _loops > 500:
        print(f"LOOP LIMIT at _i={_i}, line={repr(_lines[_i])}")
        break
    _line = _lines[_i].strip()
    _m = _re.match(r'INSERT\s+INTO\s+(?:\w+\.)?(\w+)\s*\(', _line, _re.IGNORECASE)
    if _m:
        _tbl = _m.group(1)
        print(f"INSERT into {_tbl} at line {_i}")
        _paren_start = _line.find('(')
        _depth = 0
        _paren_end = -1
        for _ci, _ch in enumerate(_line[_paren_start:], start=_paren_start):
            if _ch == '(': _depth += 1
            elif _ch == ')':
                _depth -= 1
                if _depth == 0: _paren_end = _ci; break
        if _paren_end == -1:
            print(f"  No matching paren found, skip")
            _i += 1
            continue
        _cols_str = _line[_paren_start+1:_paren_end]
        print(f"  Cols: {_cols_str[:50]}")
        _vals_block_lines = []
        _i += 1
        _inner_loops = 0
        while _i < len(_lines) and ';' not in _lines[_i]:
            _inner_loops += 1
            if _inner_loops > 50:
                print(f"  INNER LOOP LIMIT at _i={_i}, line={repr(_lines[_i][:40])}")
                break
            _vals_block_lines.append(_lines[_i])
            _i += 1
        if _i < len(_lines):
            _vals_block_lines.append(_lines[_i].split(';')[0])
        _i += 1
        print(f"  Values lines: {len(_vals_block_lines)}, next _i={_i}")
    else:
        _i += 1

print(f"Done. loops={_loops}, _i={_i}")
