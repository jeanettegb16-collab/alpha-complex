# Guía para presentar Alpha Complex a una persona sin conocimientos técnicos

## ¿Qué es esto, en una sola frase?

> **Es un programa que mira un montón de puntos y descubre qué "forma" tienen, incluso si los puntos están desordenados o con ruido.**

---

## 1. La analogía del alfiler y la burbuja de jabón

Imaginá que tenés un montón de alfileres clavados en una tabla. No sabés si forman algo (un círculo, dos grupos separados, una línea) o si están tirados al azar.

Ahora imaginá que empezás a inflar una burbuja de jabón desde cada alfiler. Al principio cada burbuja es chiquita y no toca a nadie. A medida que las hacés crecer, las burbujas empiezan a chocar entre sí. Primero unos pocos alfileres se conectan. Después un grupo grande. Después tal vez se cierra un círculo. Si seguís creciendo, al final todo queda tapado.

**Eso hace este programa.** La "burbuja" tiene un radio que vos controlás con un deslizador. Y en cada tamaño de burbuja, el programa te dice qué estructura apareció.

---

## 2. ¿Por qué sirve? El problema del ruido

En la vida real, los datos NUNCA son perfectos.

- Un sensor GPS tiene error de metros.
- Una foto de microscopio tiene grano.
- Los datos médicos siempre tienen mediciones espurias.

Si vos dibujás líneas entre todos los puntos cercanos, te sale un enchastre. Si dibujás muy poco, no ves nada. El truco es encontrar la **escala justa** donde la estructura verdadera aparece pero el ruido no.

Este programa encuentra esa escala automáticamente.

---

## 3. Lo que se ve en la pantalla

### Panel central — la imagen

- **Puntos negros** = tus datos originales (alfileres).
- **Líneas azules** = conexiones entre puntos que están lo suficientemente cerca para la burbuja actual.
- **Triángulos celestes** = zonas donde tres puntos forman una vecindad cerrada. Son como "paredes" que empiezan a tapar huecos.

### Panel derecho — los números

| Qué dice | Qué significa en criollo |
|---|---|
| **Puntos** | Cuántos alfileres tenés en total. |
| **Vértices** | Todos los puntos que participan del dibujo (normalmente todos). |
| **Aristas** | Cuántas líneas azules se dibujaron. |
| **Triángulos** | Cuántos triángulos rellenos se formaron. |
| **Agrupaciones (b₀)** | ¿Cuántos grupos separados hay? Si dice 1, todo está conectado. Si dice 15, los puntos están dispersos. |
| **Ciclos (b₁)** | ¿Cuántos "agujeros" o anillos hay? Un círculo da **1**. Dos círculos dan **2**. Una región sólida sin huecos da **0**. |

### La interpretación automática (texto debajo)

El programa escribe solo lo que está pasando:

- *"Identificamos 15 grupos separados"* → Los puntos están dispersos, la burbuja es muy chica.
- *"¡Círculo detectado! Una agrupación conexa con un ciclo persistente"* → Encontraste la estructura real.
- *"La región está completamente rellena"* → La burbuja creció demasiado, ya no se ve la forma.

### Diagrama de persistencia (abajo a la derecha)

Este es EL truco fuerte del programa.

Imaginá que cada estructura que detectás tiene un "nacimiento" (cuándo aparece) y una "muerte" (cuándo desaparece al agrandar la burbuja).

- Si algo nace y muere rápido → **RUIDO** (puntos al azar que se conectaron por casualidad).
- Si algo nace y vive mucho tiempo → **ESTRUCTURA REAL** (el círculo verdadero).

En el gráfico:
- **Puntos azules** = agrupaciones (componentes conexas).
- **Punto rojo** = ciclos (agujeros).
- **Línea diagonal punteada** = si un punto está cerca de esta línea, es ruido.
- **Lejos de la diagonal** = es una señal robusta que no se destruye fácilmente.

**La regla de oro:** el punto rojo que está MUY lejos de la diagonal es el círculo real. Todo lo demás cerca de la diagonal es ruido.

---

## 4. Los cuatro ejemplos incluidos

### Círculo con ruido
Lo más típico. 120 puntos que CASI forman un círculo, más 15 puntos de fondo tirados al azar.

- Con la burbuja chica (radio 0.1): se ven 15 grupitos dispersos.
- Con la burbuja media (radio 0.2–0.35): ¡aparece el círculo! Un solo grupo con un ciclo.
- Con la burbuja grande (radio 0.6): se rellena todo, el ciclo desaparece.

**Mensaje clave:** Aunque los puntos estén sucios, el programa encuentra el círculo en el rango de radios correcto.

### Dos agrupaciones
Dos grupos de puntos bien separados, como dos ciudades distantes.

- Burbuja chica: los puntos de cada ciudad se conectan entre sí, pero las ciudades siguen separadas.
- Burbuja grande: las ciudades se conectan y todo queda como una sola región.

**Mensaje clave:** El programa detecta cuántos grupos hay antes de que se fusionen.

### Dos círculos
Dos anillos separados. Más difícil.

- El programa debe detectar DOS ciclos persistentes en el diagrama.
- En la persistencia aparecen DOS puntos rojos lejos de la diagonal.

**Mensaje clave:** El programa puede contar cuántas estructuras circulares hay.

### Nube aleatoria
Puntos tirados al azar, sin forma.

- No debería haber ningún ciclo persistente.
- En el diagrama de persistencia, todos los puntos rojos están cerca de la diagonal.

**Mensaje clave:** El programa NO inventa patrones donde no los hay.

---

## 5. Modo Demostración (botón "Reproducir evolución")

Apretás un botón y el programa hace todo solo:

1. Empieza con la burbuja chiquita.
2. La va agrandando paso a paso.
3. En cada paso actualiza la imagen, los números y el texto explicativo.
4. Ves cómo aparece el círculo, se mantiene un rato, y después desaparece al rellenarse.

**Ideal para presentaciones:** No tenés que tocar nada, dura ~8 segundos y cuenta la historia completa.

---

## 6. Cargar tus propios datos

Tenés un CSV con dos columnas (X, Y). El programa lo carga y lo analiza como si fuera cualquier otro dataset.

Ejemplos de uso real:
- Coordenadas GPS de eventos en una ciudad.
- Posiciones de células en una imagen microscópica.
- Puntos de interés en un mapa.
- Datos de cualquier sensor que devuelva posiciones 2D.

---

## 7. Resumen para cerrar una presentación (30 segundos)

> "Tenemos datos, y los datos siempre tienen ruido. En vez de dibujar líneas a ojo, este programa usa matemática para encontrar LA ESCALA donde la estructura verdadera aparece. Muestra agrupaciones, cuenta ciclos, y lo más importante: distingue lo que es real de lo que es ruido. El diagrama de persistencia es el detector de mentiras: si un punto está lejos de la diagonal, es una estructura robusta. Si está cerca, es ruido. Así podemos hacer ciencia con datos sucios sin inventar patrones que no existen."

---

## 8. Preguntas que podrían hacer (y respuestas)

**Q: ¿Y si los puntos están en 3D?**
A: El motor matemático soporta cualquier dimensión. La interfaz actual está pensada para 2D porque es más fácil de visualizar, pero la matemática es la misma en 3D, 5D o 100D.

**Q: ¿Por qué no usar simplemente k-means?**
A: k-means te dice "estos puntos pertenecen al grupo A". Pero no te dice "hay un agujero", ni "hay un círculo", ni "esta estructura es robusta al ruido". La topología computacional responde preguntas que el agrupamiento tradicional no puede.

**Q: ¿Es lento?**
A: Para cientos de puntos es instantáneo. Para miles de puntos en alta dimensión puede tardar segundos. Es una implementación de investigación, no un motor industrial optimizado.

**Q: ¿Quién desarrolló la matemática original?**
A: Gunnar Carlsson y sus colegas en Stanford popularizaron la topología computacional aplicada. El algoritmo específico usado aquí fue publicado en *Scientific Reports* (2024) por E. Carlsson y J. Carlsson. El programa es una implementación en Python de ese artículo.

---

## 9. Glosario mínimo (por si preguntan)

| Término | Explicación en una oración |
|---|---|
| **Complejo alfa** | La lista de conexiones entre puntos que aparecen a una escala dada, calculada de forma matemáticamente precisa. |
| **Radio (α)** | El tamaño de la burbuja que crece alrededor de cada punto. |
| **Betti-0** | Cantidad de grupos separados. |
| **Betti-1** | Cantidad de agujeros o ciclos. |
| **Persistencia** | Cuánto tiempo sobrevive una estructura al cambiar la escala. Si sobrevive mucho, es real. |
| **Filtración** | El proceso de ir viendo qué aparece a medida que la burbuja crece. |
| **QP (programación cuadrática)** | La herramienta matemática que usa el programa para encontrar exactamente el mejor punto testigo de cada conexión. |

---

## 10. Ejemplo de demo paso a paso (3 minutos)

**Minuto 0:00** — "Vamos a ver qué forma tiene esta nube de puntos."
Seleccioná "Círculo con ruido".

**Minuto 0:15** — "Acá tenemos 135 puntos. Parecen un círculo, pero está todo sucio."
Explicá que hay puntos de fondo aleatorios.

**Minuto 0:30** — "Vamos a poner la burbuja muy chica (radio = 0.1)."
Mové el slider. Se ven muchos grupitos. "15 grupos separados, ningún ciclo. No vemos nada todavía."

**Minuto 1:00** — "Ahora agrandemos un poco... radio 0.2."
Mové el slider. "¡Ahora tenemos 6 grupos y APARECIÓ un ciclo! Empieza a verse algo."

**Minuto 1:20** — "Radio 0.35. ¡Un solo grupo con un ciclo! El círculo está completo."

**Minuto 1:40** — "Y acá viene lo importante: el diagrama de persistencia."
Señalá el punto rojo lejos de la diagonal. "Este punto rojo lejos de la línea es el círculo real. Todo lo demás cerca de la línea es ruido."

**Minuto 2:00** — "Si seguimos agrandando, el círculo se rellena (radio 0.6). El ciclo desaparece, como cuando tapás un hoyo con cemento."

**Minuto 2:20** — "La clave es que la persistencia nos dice dónde está la señal real, sin depender de que yo "adivine" el radio correcto."

**Minuto 2:40** — "Tocamos el botón de demostración automática y listo."
Apretá "Reproducir evolución".

---

**¡Listo! Con esta guía podés presentar el proyecto a personas de cualquier background sin que se pierdan.**
