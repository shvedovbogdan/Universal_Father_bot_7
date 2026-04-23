from __future__ import annotations

import os
import platform
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REQ_CORE_FILE = BASE_DIR / 'requirements-core.txt'
REQ_OPTIONAL_FILE = BASE_DIR / 'requirements-optional.txt'
LEGACY_REQ_FILE = BASE_DIR / 'requirements.txt'


def _default_venv_dir() -> Path:
    override = os.getenv('UFB_VENV_DIR', '').strip()
    if override:
        return Path(override)

    if platform.system().lower().startswith('win'):
        local = os.getenv('LOCALAPPDATA', '').strip()
        if local:
            return Path(local) / 'UFB' / 'venv'
    return BASE_DIR / '.venv'


VENV_DIR = _default_venv_dir()


def _venv_python() -> Path:
    if platform.system().lower().startswith('win'):
        return VENV_DIR / 'Scripts' / 'python.exe'
    return VENV_DIR / 'bin' / 'python'


def _pip_install(python_bin: Path, *args: str, optional: bool = False) -> bool:
    cmd = [str(python_bin), '-m', 'pip', 'install', *args]
    try:
        subprocess.check_call(cmd)
        return True
    except subprocess.CalledProcessError as exc:
        if not optional:
            raise
        print(f'[WARN] Optional install failed: {" ".join(args)}')
        print(f'[WARN] pip exit code: {exc.returncode}')
        return False


def _ensure_dirs() -> None:
    (BASE_DIR / 'data').mkdir(parents=True, exist_ok=True)
    (BASE_DIR / 'logs').mkdir(parents=True, exist_ok=True)


def _copy_env_if_needed() -> None:
    env_file = BASE_DIR / '.env'
    example_file = BASE_DIR / '.env.example'
    if not env_file.exists() and example_file.exists():
        env_file.write_text(example_file.read_text(encoding='utf-8'), encoding='utf-8')
        print('.env created from .env.example. Fill BOT_TOKEN before launch.')


def _install_dependencies(python_bin: Path) -> None:
    print('Upgrading pip...')
    subprocess.check_call([str(python_bin), '-m', 'pip', 'install', '--upgrade', 'pip'])

    if REQ_CORE_FILE.exists():
        print('Installing core requirements...')
        subprocess.check_call([str(python_bin), '-m', 'pip', 'install', '-r', str(REQ_CORE_FILE)])
    elif LEGACY_REQ_FILE.exists():
        print('Installing requirements...')
        subprocess.check_call([str(python_bin), '-m', 'pip', 'install', '-r', str(LEGACY_REQ_FILE)])

    if REQ_OPTIONAL_FILE.exists():
        optional_lines = [
            line.strip()
            for line in REQ_OPTIONAL_FILE.read_text(encoding='utf-8').splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        for pkg in optional_lines:
            print(f'Installing optional package: {pkg}')
            ok = _pip_install(python_bin, pkg, optional=True)
            if not ok:
                print('[WARN] Continuing without this optional package.')
                print('[WARN] If you need it later, move the project closer to drive root or enable Windows Long Paths.')


def run() -> None:
    _ensure_dirs()
    _copy_env_if_needed()

    if not VENV_DIR.exists():
        print(f'Creating virtual environment in: {VENV_DIR}')
        VENV_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.check_call([sys.executable, '-m', 'venv', str(VENV_DIR)])

    python_bin = _venv_python()
    if not python_bin.exists():
        raise RuntimeError(f'Python inside virtual environment not found: {python_bin}')

    try:
        _install_dependencies(python_bin)
    except subprocess.CalledProcessError as exc:
        print('[ERROR] Dependency installation failed.')
        print('[HINT] On Windows this may be caused by long file paths.')
        print('[HINT] Try one of these options:')
        print(r'       1. Move the project to a shorter path, for example C:\ufb')
        print('       2. Enable Windows Long Paths')
        print('       3. Re-run launcher after that')
        raise exc

    print('Starting universal bot...')
    subprocess.check_call([str(python_bin), str(BASE_DIR / 'main.py')], cwd=str(BASE_DIR))


if __name__ == '__main__':
    run()
