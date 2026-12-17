from pathlib import Path
from config import root_dir, sample_dir
import os  
import sys 

# Algorithm
# 1. Walk the directory tree, starting from the home directory.
# 2. Skip only large directories that we are sure contain no environments.
# 3. In each directory, check for an environment marker:
#    a pyvenv.cfg file (venv) or a conda-meta/ directory (conda).
# 4. If a marker is found, store the full path of the directory that contains it.
# 5. Return the list of environment paths.

if __name__ =="__main__": 
    pass
