"""Prepare the scanner environment during Store install/update, never during scans."""
import os
from pathlib import Path
import subprocess
import venv


def main():
    root = Path(__file__).resolve().parent
    environment = root / '.venv'
    try:
        venv.EnvBuilder(with_pip=True).create(environment)
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        subprocess.run([str(environment / 'bin/python'), '-m', 'pip', 'install',
                        '-r', str(root / 'scanner-requirements.txt')], env=env, check=True)
    except Exception as error:
        print(f'Companion scanner setup failed: {error}. Rerun __install__.py with StreamController Python to retry.', flush=True)


if __name__ == '__main__':
    main()
