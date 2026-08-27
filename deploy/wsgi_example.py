# Paste this into the PythonAnywhere WSGI file
# (Web tab -> "WSGI configuration file" link). Replace YOURUSER and the folder name.
import sys

project = "/home/YOURUSER/joycent-listening-test"
if project not in sys.path:
    sys.path.insert(0, project)

from mos_eval_app import create_app
application = create_app()
