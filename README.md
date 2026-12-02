# Alpha Complex Explorer

Aplicación de escritorio para explorar y visualizar el complejo alfa de una nube de puntos. Traduce resultados de topología computacional en panĆƒels interactivos, métricas interpretables y un diagrama de persistencia accesible.

![Alpha Complex GUI](screenshots/alpha_main.png)

## Qué es

El **complejo alfa** es una estructura que revela la forma geométrica de un conjunto de puntos a diferentes escalas. Esta aplicación permite:

- Cargar o generar nubes de puntos (2D).
- Visualizar cómo cambia la estructura del complejo alfa al modificar el radio.
- Detectar automáticamente agrupaciones, ciclos y patrones persistentes.
- Interpretar los resultados sin conocimientos matemáticos avanzados.

## Instalación

### Requisitos

- Windows 10/11 (64 bits)
- Python 3.10 o superior
- Entorno virtual con:
  - `numpy`
  - `daqp` (programación cuadrática dual active-set)
  - `matplotlib`
  - `PySide6` (Qt6 bindings para Python)
  - `scipy` (opcional, ya instalado)

### Pasos

```bash
# Clone o copie el proyecto
# Cree y active un entorno virtual
python -m venv venv
venv\Scripts\activate

# Instale dependencias
pip install -r requirements.txt

# Genere los datasets de demostración
python generate_datasets.py
```

> **Nota para este proyecto:** Si ya tiene el entorno en `C:\alpha\venv\` con las dependencias, puede ejecutar directamente desde allí.

## Ejecución

### Aplicación de escritorio (GUI)

```bash
python app.py
```

O sin ventana de consola en Windows:

```bash
pythonw app.py
```

### Script de demostración original (terminal)

```bash
python demo_alpha.py
```

## Uso

1. **Seleccione un dataset** del panel izquierdo (`Círculo con ruido`, `Dos círculos`, etc.).
2. Ajuste el **radio (α)** con el control deslizante o el campo numérico.
3. Observe el **complejo alfa** en el panel central (vértices, aristas, triángulos).
4. Consulte las **métricas** en el panel derecho: agrupaciones, ciclos, etc.
5. Lea la **interpretación automática** debajo de las métricas.
6. Explore el **diagrama de persistencia** para identificar qué patrones son robustos.
7. Use el botón **Reproducir evolución** para ver cómo cambia la estructura automáticamente.

### Cargar un CSV propio

1. Haga clic en **Cargar CSV...** en el panel izquierdo.
2. Seleccione un archivo con formato `x,y` (la primera fila se ignora como encabezado).
3. El archivo se carga automáticamente y está listo para análisis.

## Datasets incluidos

| Dataset | # puntos | Descripción | Qué demuestra |
|---------|----------|-------------|-------------|
| `circle_noise.csv` | 135 | Círculo con ruido gaussiano (σ=0.05) + fondo | Detección de 1 ciclo robusto |
| `two_clusters.csv` | 120 | Dos gaussianas separadas | Componentes conexas múltiples |
| `two_circles.csv` | 160 | Dos círculos independientes con ruido | Dos ciclos persistentes |
| `random_cloud.csv` | 200 | Puntos uniformes aleatorios | Ausencia de patrones robustos |

## Arquitectura

```
├── alpha_complex.py          # Motor matemático (Carlsson & Carlsson 2024)
├── demo_alpha.py             # Script de demo original
├── app.py                    # Punto de entrada de la GUI
├── generate_datasets.py      # Generador de datasets de ejemplo
├── requirements.txt          # Dependencias
├── datasets/                 # CSV de demostración
└── gui/                      # Paquete de interfaz gráfica
    ├── alpha_engine.py       # Envoltorio del motor matemático
    ├── dataset_manager.py    # Generadores y loader de CSV
    ├── main_window.py        # Ventana principal (layout + lógica)
    ├── renderer.py           # Visualización de matplotlib en Qt
    └── persistence_panel.py  # Diagrama de persistencia embebido
```

## Motor matemático

El cálculo se delega en `alpha_complex.py`, una implementación Python fiel al algoritmo del paper:

> Carlsson, E. & Carlsson, J.  
> "Computing the alpha complex using dual active set quadratic programming"  
> *Scientific Reports* 14, 19824 (2024).  
> https://doi.org/10.1038/s41598-024-63971-3

Los subproblemas de programaĆƒción cuadrática se resuelven con **DAQP** (Arnström et al., 2022).

## Dependencias

| Paquete | Versión mínima | Uso |
|---------|----------------|-----|
| numpy   | 1.25           | Álgebra lineal |
| daqp    | 0.5.0          | Solver QP dual active-set |
| matplotlib | 3.9.0      | Visualización embutida en Qt |
| PySide6 | 6.12.0         | Framework Qt6 para GUI |
| scipy   | 1.13.0         | Auxiliar numérico |

## Capturas de pantalla

### Panel principal con complejo alfa
![Main panel](screenshots/alpha_main.png)

### Diagrama de persistencia
![Persistence](screenshots/alpha_persistence.png)

### Modo demostración automática
![Demo mode](screenshots/alpha_demo_mode.png)

## Licencia

Proyecto académico. El motor matemático implementa un algoritmo de código abierto (Scientific Reports 2024).
