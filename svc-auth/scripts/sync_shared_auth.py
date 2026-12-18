"""Copia a biblioteca canônica shared/kealex_auth para app/shared_auth.

Uso:
  python scripts/sync_shared_auth.py          # copia
  python scripts/sync_shared_auth.py --check  # falha (código 1) se as cópias divergirem

Rode após qualquer mudança em hubKealex/shared/kealex_auth. Não edite app/shared_auth.
"""

import shutil
import sys
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = SERVICE_ROOT.parent / "shared" / "kealex_auth" / "kealex_auth"
TARGET_DIR = SERVICE_ROOT / "app" / "shared_auth"
FILES = ("__init__.py", "tokens.py")


def main(argv: list[str]) -> int:
    if not SOURCE_DIR.is_dir():
        print("Biblioteca canônica não encontrada em shared/kealex_auth", file=sys.stderr)
        return 2
    check_only = "--check" in argv
    diverged = []
    for name in FILES:
        source = SOURCE_DIR / name
        target = TARGET_DIR / name
        same = target.exists() and source.read_bytes() == target.read_bytes()
        if check_only:
            if not same:
                diverged.append(name)
            continue
        TARGET_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        print(f"copiado: {name}")
    if check_only and diverged:
        print("Cópias divergentes da fonte canônica: " + ", ".join(diverged), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
