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
```

Revisa que esté bien escrito:

```sh
python -m popucifras mi_instrumento.yaml
```

Las listas y los nombres numerados se cuentan desde 0: el primer oscilador es `osc0`.

Hay un ejemplo más completo en [ejemplos/instrumento.yaml](ejemplos/instrumento.yaml). Todos los campos están explicados en los comentarios de [popucifras/validar.py](popucifras/validar.py).

## Usar desde Python

```python
import popucifras

instrumento = popucifras.leer("mi_instrumento.yaml")
print(instrumento["secciones"])
```
