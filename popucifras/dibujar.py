"""Dibuja la interfaz de un instrumento como SVG.

Uso: python -m popucifras.dibujar archivo.yaml [salida.svg]

Sin salida.svg, el dibujo queda junto al archivo, con el mismo nombre.

Es un esquema, no un plano a escala: los bloques de la interfaz se apilan de
arriba hacia abajo, en el orden del archivo.
"""

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from .validar import ErrorDeFormato, leer

# Colores de conectores. Uno que no esté aquí se dibuja blanco con borde punteado.
COLORES = {
    "amarillo": "#f2c230",
    "azul": "#2f7fe0",
    "blanco": "#ffffff",
    "cafe": "#7a4a2b",
    "café": "#7a4a2b",
    "celeste": "#7cc4f0",
    "gris": "#b4b8b8",
    "morado": "#7d4bb3",
    "naranja": "#f47a35",
    "naranjo": "#f47a35",
    "negro": "#222222",
    "rojo": "#d0263a",
    "rosado": "#f08cb4",
    "verde": "#2fa565",
}

TINTA = "#222222"
MARGEN = 24
ALTO_ETIQUETA = 32          # sección y nombre
ALTO_ETIQUETA_CORTA = 20    # solo nombre
ALTO_ENCABEZADO = 18
SEPARACION = 20

# Cada elemento va con su nombre en una caja tenue. Los que están seguidos en
# una columna, o si no en una fila, y son de la misma sección comparten además
# una franja de fondo, con el nombre de la sección arriba, una sola vez.
RELLENO = 6
ENTRE_CAJAS = 6
FRANJA = "#dfe4e9"
BORDE_CAJA = "#d5d9dd"

# Alto de cada tipo de control. Los demás usan ALTO_COMUN.
ALTOS = {"barra": 130, "deslizador": 110, "perilla": 48}
ALTO_COMUN = 40


def dibujar(datos):
    """Recibe un instrumento ya validado y devuelve el SVG como texto."""
    if not datos.get("interfaz"):
        raise ValueError("el instrumento no tiene 'interfaz', no hay nada que dibujar")

    puntos = {
        f"{nombre}.{clave}": (campo, elemento)
        for nombre, seccion in datos["secciones"].items()
        for campo in ("conectores", "controles")
        for clave, elemento in (seccion.get(campo) or {}).items()
    }
    bloques = [_filas(bloque) for bloque in datos["interfaz"]]
    usados = [p for filas in bloques for fila in filas for p in fila if p is not None]
    columnas = max(len(fila) for filas in bloques for fila in filas)
    largo = max((len(parte) for p in usados for parte in p.split(".")), default=0)
    celda = max(88, largo * 7 + 24)
    ancho = max(columnas * celda + 2 * MARGEN, 420)

    cuerpo = []
    y = MARGEN + 18
    titulo = " · ".join(t for t in (datos["instrumento"], datos.get("fabricante")) if t)
    cuerpo.append(_texto(ancho / 2, y, titulo, 18, peso="bold"))
    y += SEPARACION

    for filas in bloques:
        limites = []
        elementos = []
        grupos = _grupos(filas)
        agrupados = {posicion for grupo in grupos for posicion in grupo}
        for f, fila in enumerate(filas):
            # El nombre del grupo va arriba. Si ahí hay un espacio vacío, lo aprovecha.
            if any(g[0][0] == f and (f == 0 or any(filas[f - 1][c] for fg, c in g if fg == f)) for g in grupos):
                y += ALTO_ENCABEZADO
            corta = all(p is None or (f, c) in agrupados for c, p in enumerate(fila))
            alto_etiqueta = ALTO_ETIQUETA_CORTA if corta else ALTO_ETIQUETA
            alto = max((_alto(*puntos[p]) for p in fila if p is not None), default=ALTO_COMUN)
            limites.append((y, y + alto + alto_etiqueta + 2 * RELLENO))
            y += RELLENO
            x = _izquierda(ancho, fila, celda) + celda / 2
            for c, punto in enumerate(fila):
                if punto is not None:
                    campo, elemento = puntos[punto]
                    figura = _conector if campo == "conectores" else _control
                    elementos.append(_caja(x, *limites[-1], celda))
                    elementos.append(figura(x, y + alto / 2, elemento))
                    salida = elemento.get("direccion") == "salida"
                    elementos.append(_etiqueta(
                        x, y + alto + alto_etiqueta, celda, punto, salida, (f, c) not in agrupados))
                x += celda
            y = limites[-1][1] + ENTRE_CAJAS
        cuerpo += _franjas(filas, grupos, limites, _izquierda(ancho, filas[0], celda), celda)
        cuerpo += elementos
        y += SEPARACION

    if any(puntos[p][1].get("direccion") == "salida" for p in usados):
        cuerpo.append(_texto(ancho / 2, y, "nombre en fondo oscuro: salida", 11))
        y += 18
    faltan = [p for p in puntos if p not in usados]
    if faltan:
        for linea in _lineas("fuera del dibujo: " + ", ".join(faltan), int((ancho - 2 * MARGEN) / 6)):
            cuerpo.append(_texto(ancho / 2, y, linea, 11))
            y += 15
    alto_total = y + MARGEN / 2

    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho:g} {alto_total:g}" '
        f'width="{ancho:g}" height="{alto_total:g}" font-family="Helvetica, Arial, sans-serif">',
        f"<title>{escape(titulo)}</title>",
        f'<rect width="{ancho:g}" height="{alto_total:g}" fill="#ffffff"/>',
        *cuerpo,
        "</svg>",
        "",
    ])


def _filas(bloque):
    """Lleva cualquier bloque de interfaz a una lista de filas."""
    tipo, contenido = next(iter(bloque.items()))
    if tipo == "matriz":
        return contenido
    if tipo == "columna":
        return [[punto] for punto in contenido]
    return [contenido]


def _izquierda(ancho, fila, celda):
    """Borde izquierdo de una fila centrada en el dibujo."""
    return (ancho - len(fila) * celda) / 2


def _grupos(filas):
    """Grupos de dos o más elementos seguidos de una misma sección.

    Cada grupo es una lista de posiciones (fila, columna). Primero se buscan
    en las columnas, saltando los espacios vacíos, y después en las filas con
    lo que quedó sin agrupar.
    """
    alto, ancho = len(filas), len(filas[0])
    columnas = [[(f, c) for f in range(alto) if filas[f][c]] for c in range(ancho)]
    grupos = [g for linea in columnas for g in _seguidos(filas, linea, set())]
    agrupados = {posicion for grupo in grupos for posicion in grupo}
    for f in range(alto):
        grupos += _seguidos(filas, [(f, c) for c in range(ancho)], agrupados)
    return grupos


def _seguidos(filas, linea, excluidos):
    grupos = []
    anterior = None
    for f, c in linea:
        punto = filas[f][c]
        seccion = punto.split(".")[0] if punto and (f, c) not in excluidos else None
        if seccion and seccion == anterior:
            grupos[-1].append((f, c))
        elif seccion:
            grupos.append([(f, c)])
        anterior = seccion
    return [grupo for grupo in grupos if len(grupo) > 1]


def _franjas(filas, grupos, limites, izquierda, celda):
    """La franja de cada grupo, con el nombre de su sección arriba."""
    franjas = []
    for grupo in grupos:
        (f0, c0), (f1, c1) = grupo[0], grupo[-1]
        x, ancho = izquierda + c0 * celda, (c1 - c0 + 1) * celda
        arriba, abajo = limites[f0][0] - ALTO_ENCABEZADO, limites[f1][1] + 3
        franjas.append(
            f'<rect x="{x + 1:g}" y="{arriba:g}" width="{ancho - 2:g}" '
            f'height="{abajo - arriba:g}" rx="8" fill="{FRANJA}"/>'
        )
        seccion = filas[f0][c0].split(".")[0]
        franjas.append(_texto(x + ancho / 2, limites[f0][0] - 5, seccion, 11, peso="bold"))
    return franjas


def _caja(x, arriba, abajo, celda):
    return (
        f'<rect x="{x - celda / 2 + 5:g}" y="{arriba:g}" width="{celda - 10:g}" '
        f'height="{abajo - arriba:g}" rx="6" fill="#ffffff" stroke="{BORDE_CAJA}"/>'
    )


def _alto(campo, elemento):
    return 44 if campo == "conectores" else ALTOS.get(elemento["tipo"], ALTO_COMUN)


def _conector(x, y, conector):
    relleno = COLORES.get(conector.get("color"))
    borde = "" if relleno else ' stroke-dasharray="3 2"'
    return (
        f'<circle cx="{x:g}" cy="{y:g}" r="17" fill="{relleno or "#ffffff"}" stroke="{TINTA}"{borde}/>'
        f'<circle cx="{x:g}" cy="{y:g}" r="7" fill="{TINTA}" stroke="#ffffff"/>'
    )


def _control(x, y, control):
    tipo = control["tipo"]
    if tipo == "perilla":
        return (
            f'<circle cx="{x:g}" cy="{y:g}" r="20" fill="{TINTA}"/>'
            f'<line x1="{x:g}" y1="{y - 6:g}" x2="{x:g}" y2="{y - 17:g}" stroke="#ffffff" stroke-width="3"/>'
        )
    if tipo == "deslizador":
        return (
            f'<rect x="{x - 3:g}" y="{y - 48:g}" width="6" height="96" rx="3" fill="{TINTA}"/>'
            f'<rect x="{x - 12:g}" y="{y - 6:g}" width="24" height="12" rx="2" fill="#ffffff" stroke="{TINTA}"/>'
        )
    if tipo == "barra":
        return (
            f'<rect x="{x - 28:g}" y="{y - 60:g}" width="56" height="120" rx="3" '
            f'fill="#e3bd86" stroke="{TINTA}"/>'
        )
    return (
        f'<rect x="{x - 36:g}" y="{y - 14:g}" width="72" height="28" rx="4" fill="#eeeeee" stroke="{TINTA}"/>'
        + _texto(x, y + 3, tipo, 9)
    )


def _etiqueta(x, abajo, celda, punto, salida, con_seccion):
    """Nombre, y sección si hace falta. Las salidas van sobre fondo oscuro."""
    seccion, nombre = punto.split(".")
    partes = []
    if con_seccion:
        partes.append(_texto(x, abajo - 22, seccion, 9, color="#666666"))
    if salida:
        partes.append(
            f'<rect x="{x - celda / 2 + 10:g}" y="{abajo - 19:g}" width="{celda - 20:g}" '
            f'height="15" rx="3" fill="{TINTA}"/>'
        )
    partes.append(_texto(x, abajo - 8, nombre, 11, color="#ffffff" if salida else TINTA))
    return "".join(partes)


def _texto(x, y, texto, porte, color=TINTA, peso="normal"):
    return (
        f'<text x="{x:g}" y="{y:g}" font-size="{porte}" font-weight="{peso}" '
        f'fill="{color}" text-anchor="middle">{escape(texto)}</text>'
    )


def _lineas(texto, largo):
    """Corta el texto en líneas de hasta `largo` caracteres, sin partir palabras."""
    lineas = [""]
    for palabra in texto.split():
        if lineas[-1] and len(lineas[-1]) + 1 + len(palabra) > largo:
            lineas.append("")
        lineas[-1] = f"{lineas[-1]} {palabra}".strip()
    return lineas


def main(argumentos):
    if len(argumentos) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    entrada = Path(argumentos[0])
    salida = Path(argumentos[1]) if len(argumentos) == 2 else entrada.with_suffix(".svg")
    if salida.resolve() == entrada.resolve():
        print(f"{salida}: la salida no puede ser el mismo archivo de entrada", file=sys.stderr)
        return 2
    try:
        salida.write_text(dibujar(leer(entrada)), encoding="utf-8")
    except (ErrorDeFormato, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"{entrada}: {error}", file=sys.stderr)
        return 1
    print(salida)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
