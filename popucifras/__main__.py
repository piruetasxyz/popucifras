"""Uso: python -m popucifras archivo.yaml [otro.yaml ...]"""

import sys

from .validar import ErrorDeFormato, leer


def main(rutas):
    if not rutas:
        print(__doc__, file=sys.stderr)
        return 2
    fallas = 0
    for ruta in rutas:
        try:
            leer(ruta)
            print(f"{ruta}: válido")
        except (ErrorDeFormato, OSError) as error:
            print(error, file=sys.stderr)
            fallas += 1
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
