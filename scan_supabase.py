#!/usr/bin/env python3
"""Scan Supabase DB directly — extract DDL, send to LLM, save raw + parsed."""
import sys, os, json, logging, re
sys.path.insert(0, '/home/ihxsan/projects/DB-Doc')
os.chdir('/home/ihxsan/projects/DB-Doc/auditbot')

logging.basicConfig(level=logging.WARNING,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s')

from auditbot.utils.llm_client import call_llm
from auditbot.agents.analyst import (
    ANALYST_SYSTEM_PROMPT,
    SchemaAnalystAgent,
)

# Re-use the analyst object to avoid code duplication
analyst = SchemaAnalystAgent()

with open('supabase_ddl.sql') as f:
    ddl = f.read()

# 1. Get raw LLM response
print("Calling LLM...")
raw = call_llm(
    system_prompt=ANALYST_SYSTEM_PROMPT,
    user_content=f"Schema to analyze:\n\n{ddl}"
)
print(f"Raw response: {len(raw)} chars")

with open('supabase_raw_response.json', 'w') as f:
    f.write(raw)
print("Saved raw to supabase_raw_response.json")

# 2. Manual parse with every strategy
def manual_parse(text):
    # Strategy 1: direct
    try:
        return json.loads(text.strip())
    except:
        pass
    # Strategy 2: ```json ... ```
    m = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if m:
        try:
            return json.loads(m.group(1).strip())
        except:
            pass
    # Strategy 3: first { ... }
    m = re.search(r'(\{[\s\S]*\})', text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError as e:
            print(f"Strategy 3 failed at: {e}")
            # Try to see if there's content after a valid JSON
            s = m.group(1)
            # Find closing brace
            depth = 0
            for i, c in enumerate(s):
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(s[:i+1])
                        except:
                            print(f"Early close at {i} also failed")
                            break
    return None

result = manual_parse(raw)
if result:
    print(f"\n=== PARSED OK ===")
    print(f"Issues: {len(result.get('issues', []))}")
    print(json.dumps(result.get('summary', {}), indent=2))
    with open('supabase_parsed.json', 'w') as f:
        json.dump(result, f, indent=2, default=str)
    
    # Print all issues
    for iss in result.get('issues', []):
        print(f"  {iss.get('id','?'):>10} | {iss.get('type',''):25s} | {iss.get('table',''):15s}.{iss.get('column','') or '*':20s} | {iss.get('severity',''):6s} | conf={iss.get('confidence',0):.2f}")
        print(f"       {iss.get('reason','')[:120]}")
else:
    print("FAILED to parse. First 500 chars of raw:")
    print(raw[:500])
    print("\nLast 500 chars:")
    print(raw[-500:])
