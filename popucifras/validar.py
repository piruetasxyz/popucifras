"""Formato de instrumento: especificación, lectura y validación.

Borrador. Un archivo YAML describe un instrumento: lo que existe en él,
sin parches ni tiempo. Un instrumento se compone de módulos, y cada módulo
tiene conectores y controles. Ejemplo completo: ejemplos/instrumento.yaml

Los campos de cada nivel están documentados abajo, junto a su definición.
Todos los valores de texto que YAML pueda confundir van entre comillas:
"2" (número), "no", "on", "off", "yes" (valores lógicos).
"""

import re
from pathlib import Path

import yaml

# Dirección de un conector:
#   entrada, salida   recibe o entrega señal
#   ambas             puede hacer las dos cosas
#   ninguna           no es entrada ni salida
#   desconocida       todavía no se sabe
DIRECCIONES = ("entrada", "salida", "ambas", "ninguna", "desconocida")

# Nombres de módulos, conectores y controles: minúsculas, números y _,
# sin tildes, y empiezan con una letra.
NOMBRE = re.compile(r"[a-z][a-z0-9_]*")

# Conexión interna, ya hecha dentro del instrumento:
#   osc1.salida -> eco.entrada_interna   con dirección
#   osc1.nodo -- osc2.nodo               sin dirección
# El módulo debe existir. El punto puede no tener conector en el panel.
CONEXION = re.compile(r"(\S+)\s+(->|--)\s+(\S+)")

# Instrumento:
#   instrumento   obligatorio, nombre
#   fabricante    quién lo hizo
#   version       texto entre comillas, por ejemplo "2"
#   modulos       obligatorio, al menos uno
#   internas      lista de conexiones internas
#   notas         texto libre
CAMPOS_INSTRUMENTO = {"instrumento", "fabricante", "version", "modulos", "internas", "notas"}

# Módulo:
#   tipo         obligatorio, qué función cumple; "desconocido" es válido
#   conectores   puntos donde se conecta un cable
#   controles    lo que se toca, gira o presiona
#   notas        texto libre
# Un conector y un control del mismo módulo no pueden llamarse igual.
CAMPOS_MODULO = {"tipo", "conectores", "controles", "notas"}

# Conector:
#   direccion   obligatorio, una de DIRECCIONES
#   clase       por ejemplo banana
#   color       el que se ve en el panel; su significado va en direccion
#   notas       texto libre
CAMPOS_CONECTOR = {"direccion", "clase", "color", "notas"}

# Control:
#   tipo    obligatorio, por ejemplo perilla, interruptor, barra
#   gesto   por ejemplo presion
#   notas   texto libre
CAMPOS_CONTROL = {"tipo", "gesto", "notas"}


class ErrorDeFormato(ValueError):
    """El archivo no cumple el formato. `errores` contiene todos los mensajes."""

    def __init__(self, origen, errores):
        self.errores = errores
        super().__init__(f"{origen}:\n" + "\n".join(f"  - {e}" for e in errores))


class _Cargador(yaml.SafeLoader):
    """SafeLoader que rechaza claves repetidas en vez de quedarse con la última."""

    def construct_mapping(self, node, deep=False):
        vistas = set()
        for clave, _ in node.value:
            if clave.value in vistas:
                raise yaml.constructor.ConstructorError(
                    None, None, f"clave repetida: '{clave.value}'", clave.start_mark
                )
            vistas.add(clave.value)
        return super().construct_mapping(node, deep)


def leer(ruta):
    """Lee un instrumento y lo devuelve como dict, o lanza ErrorDeFormato."""
    try:
        datos = yaml.load(Path(ruta).read_text(encoding="utf-8"), Loader=_Cargador)
    except yaml.YAMLError as error:
        raise ErrorDeFormato(ruta, [f"YAML inválido: {error}"]) from error
    errores = validar(datos)
    if errores:
        raise ErrorDeFormato(ruta, errores)
    return datos


def validar(datos):
    """Devuelve la lista de errores de un instrumento; vacía si es válido."""
    if not isinstance(datos, dict):
        return ["el archivo debe contener un mapa de campos"]
    errores = []
    _campos(datos, CAMPOS_INSTRUMENTO, "instrumento", errores)
    _texto(datos, "instrumento", "instrumento", errores, obligatorio=True)
    for campo in ("fabricante", "version", "notas"):
        _texto(datos, campo, "instrumento", errores)

    modulos = _mapa(datos, "modulos", "instrumento", errores)
    if not modulos:
        errores.append("instrumento: 'modulos' debe tener al menos un módulo")
    for nombre, modulo in modulos.items():
        if _entrada(nombre, modulo, "modulos", errores):
            _validar_modulo(nombre, modulo, errores)
    _validar_internas(datos.get("internas"), modulos, errores)
    return errores


def _validar_modulo(nombre, modulo, errores):
    _campos(modulo, CAMPOS_MODULO, nombre, errores)
    _texto(modulo, "tipo", nombre, errores, obligatorio=True)
    _texto(modulo, "notas", nombre, errores)
    conectores = _mapa(modulo, "conectores", nombre, errores)
    controles = _mapa(modulo, "controles", nombre, errores)
    for repetido in [c for c in conectores if c in controles]:
        errores.append(f"{nombre}.{repetido}: el nombre está en conectores y en controles")

    for clave, conector in conectores.items():
        lugar = f"{nombre}.{clave}"
        if not _entrada(clave, conector, f"{nombre}.conectores", errores):
            continue
        _campos(conector, CAMPOS_CONECTOR, lugar, errores)
        for campo in ("clase", "color", "notas"):
            _texto(conector, campo, lugar, errores)
        if conector.get("direccion") not in DIRECCIONES:
            errores.append(f"{lugar}: 'direccion' debe ser una de: {', '.join(DIRECCIONES)}")

    for clave, control in controles.items():
        lugar = f"{nombre}.{clave}"
        if not _entrada(clave, control, f"{nombre}.controles", errores):
            continue
        _campos(control, CAMPOS_CONTROL, lugar, errores)
        _texto(control, "tipo", lugar, errores, obligatorio=True)
        for campo in ("gesto", "notas"):
            _texto(control, campo, lugar, errores)


def _validar_internas(internas, modulos, errores):
    if internas is None:
        return
    if not isinstance(internas, list):
        errores.append("internas: debe ser una lista de conexiones")
        return
    for conexion in internas:
        partido = CONEXION.fullmatch(conexion) if isinstance(conexion, str) else None
        if not partido:
            errores.append(f"internas: '{conexion}' debe tener la forma 'a.b -> c.d' o 'a.b -- c.d'")
            continue
        for punto in (partido[1], partido[3]):
            modulo, _, resto = punto.partition(".")
            if not NOMBRE.fullmatch(resto):
                errores.append(f"internas: '{punto}' debe tener la forma 'modulo.punto'")
            elif modulo not in modulos:
                errores.append(f"internas: '{punto}' usa un módulo que no existe: '{modulo}'")


def _entrada(nombre, valor, lugar, errores):
    """Revisa el nombre y que el valor sea un mapa. Devuelve si se puede seguir."""
    if not isinstance(nombre, str):
        errores.append(f"{lugar}: YAML leyó un nombre como {nombre!r}; escríbelo entre comillas")
        return False
    if not NOMBRE.fullmatch(nombre):
        errores.append(f"{lugar}: nombre inválido '{nombre}' (usa minúsculas, números y _, sin tildes)")
    if not isinstance(valor, dict):
        errores.append(f"{lugar}.{nombre}: debe ser un mapa de campos")
        return False
    return True


def _mapa(datos, campo, lugar, errores):
    valor = datos.get(campo)
    if valor is None:
        return {}
    if not isinstance(valor, dict):
        errores.append(f"{lugar}: '{campo}' debe ser un mapa")
        return {}
    return valor


def _campos(datos, permitidos, lugar, errores):
    for campo in datos:
        if campo not in permitidos:
            errores.append(f"{lugar}: campo desconocido '{campo}'")


def _texto(datos, campo, lugar, errores, obligatorio=False):
    valor = datos.get(campo)
    if valor is None:
        if obligatorio:
            errores.append(f"{lugar}: falta '{campo}'")
    elif not isinstance(valor, str):
        errores.append(f"{lugar}: '{campo}' debe ser texto, YAML leyó {valor!r}; usa comillas")
    elif obligatorio and not valor.strip():
        errores.append(f"{lugar}: '{campo}' está vacío")
