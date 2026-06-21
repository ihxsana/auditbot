import sys, os, re, logging
logging.basicConfig(level=logging.WARNING)
sys.path.insert(0, '/home/ihxsan/projects/DB-Doc')
os.chdir('/home/ihxsan/projects/DB-Doc/auditbot')

from auditbot.agents.analyst import SchemaAnalystAgent
from tests.test_schemas import ECOMMERCE_DDL

import signal
def timeout_handler(signum, frame):
    import traceback
    traceback.print_stack(frame)
    sys.exit(1)
signal.signal(signal.SIGALRM, timeout_handler)
signal.alarm(5)

print("Starting...")
a = SchemaAnalystAgent()
r = {'issues': [], 'summary': {'total': 0, 'high': 0, 'medium': 0, 'low': 0}}
r = a._post_process_issues(r, ECOMMERCE_DDL)
print("Done:", len(r['issues']))
