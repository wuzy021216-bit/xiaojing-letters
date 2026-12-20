"""Run every offline regression in an isolated process."""
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    folder = Path(__file__).resolve().parent
    checks = sorted(folder.glob('check_*.py'))
    for path in checks:
        print('\n'+path.stem, flush=True)
        subprocess.run([sys.executable,'-B','-X','utf8',str(path)],cwd=folder.parent,check=True)
    print(len(checks),'checks passed')
