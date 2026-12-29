# popucifras

Notación para describir sintetizadores, escrita en YAML.

En desarrollo. Por ahora describe instrumentos: sus secciones, conectores y controles.
Los conjuntos, colecciones de instrumentos que se usan juntos, están pendientes.

## Instalar

```sh
python3 -m venv venv
source venv/bin/activate
pip install git+https://github.com/piruetasxyz/popucifras
```

## Describir un instrumento

Crea un archivo, por ejemplo `mi_instrumento.yaml`:

```yaml
instrumento: mi instrumento

secciones:
  osc0:
    tipo: oscilador
    conectores:
      salida: {direccion: salida, color: amarillo}
    controles:
      tono: {tipo: perilla}

interfaz:
  - fila: [osc0.tono, osc0.salida]
```

Revisa que esté bien escrito:

```sh
python -m popucifras mi_instrumento.yaml
```

Las listas y los nombres numerados se cuentan desde 0: el primer oscilador es `osc0`.

Todos los campos están explicados en los comentarios de [popucifras/validar.py](popucifras/validar.py).

## Dibujar un instrumento

Si el instrumento tiene `interfaz`, se puede dibujar como SVG:

```sh
python -m popucifras.dibujar mi_instrumento.yaml
```

El dibujo queda junto al archivo, en `mi_instrumento.svg`. Para dejarlo en otra parte, agrega la ruta de salida al final. Es un esquema, no un plano a escala.

## Usar desde Python

```python
import popucifras

instrumento = popucifras.leer("mi_instrumento.yaml")
print(instrumento["secciones"])
```
