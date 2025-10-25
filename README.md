SCIAN App (Streamlit)

Aplicación Streamlit autocontenida para explorar el grafo de la Matriz Insumo‑Producto (MIP) por actividades SCIAN. Esta carpeta incluye los datos Parquet necesarios bajo `scianapp/intermediate_data/` para funcionar sin dependencias externas a BD. La app se puede ver en funcionamiento en https://scianapp.dulceai.technology/

Qué permite
- Seleccionar nivel SCIAN (1–4) y una o varias actividades.
- Visualizar principales proveedores y/o clientes (Top N) del primer nivel.
- Expandir proveedores de proveedores o clientes de clientes hasta profundidad 5.

Estructura de datos incluida (intermediate_data)
- Archivos por nivel l{1..4}:
  - `l{nivel}_nodes.parquet`
    - Columnas: `SCIAN_ID` (str), `DESCRIPTOR` (str), y puede incluir `NIVEL_SCIAN` (int)
    - Contiene el catálogo de sectores/actividades SCIAN del nivel.
  - `l{nivel}_edges.parquet`
    - Columnas: `FROM` (str), `TO` (str), `WEIGHT` (float)
    - Representa el grafo dirigido de flujos (coeficientes técnicos) entre actividades:
      - `FROM -> TO` con `WEIGHT` como el coeficiente (intensidad del insumo).
    - Interpretación: proveedores están en aristas que entran a un nodo (`FROM -> centro`), clientes en aristas que salen (`centro -> TO`).

Requisitos e instalación (entorno virtual)
- Requiere Python 3.9+ (recomendado 3.10+)

Instala las dependencias con venv:
```
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r scianapp/requirements.txt
```

Ejecutar la app
```
streamlit run scianapp/app.py
```

Uso
- En la barra lateral:
  - Selecciona Nivel SCIAN (1–4).
  - Elige una o varias actividades (buscador integrado).
  - Ajusta Top N y el umbral mínimo de peso (filtra relaciones débiles).
  - Pulsa “Dibujar grafo” para ver el primer nivel (proveedores/clientes).
- Para expansión:
  - Elige “Proveedores de proveedores” o “Clientes de clientes”.
  - Ajusta Profundidad (2–5) y pulsa “Expandir a profundidad”.

Notas técnicas
- La app prioriza `scianapp/intermediate_data/` para cargar datos; si no existiera, intentará `../intermediate_data` o `./intermediate_data`.
- No usa Kùzu; trabaja directamente con Parquet para máxima portabilidad.
- Colores:
  - Nodo central: naranja.
  - Proveedores: azul (más claro en niveles más profundos).
  - Clientes: rojo/salmón (más claro en niveles más profundos).

Despliegue
- Sube esta carpeta `scianapp/` (incluyendo `intermediate_data/` y `requirements.txt`) a tu repositorio.
- En el servidor/servicio de despliegue, crea un entorno virtual e instala `requirements.txt`.
- Comando de inicio: `streamlit run scianapp/app.py`.

