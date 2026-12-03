# Metodología y resultados

## Pregunta experimental

¿Cómo cambia la solución de la ecuación del profesor cuando la fracción de actividad medida por el PIR modifica β? La entrada física es el estado digital de D2. La variable de respuesta es I(t), calculada en una población hipotética. Una segunda pregunta, independiente de la calidad del sensado, es cuánto se aproxima RK4 a la solución analítica con parámetros conocidos.

## Procedimiento reproducible

1. Documente el hardware, el puerto, la posición del PIR, el modo de disparo y los ajustes de sensibilidad y retención que pueda observar. Mantenga fijo el montaje entre repeticiones.
2. Conecte el USB, cierre el monitor serial y ejecute `python run.py`. Compruebe el enlace y espere a que el PIR complete la estabilización y su ventana. **Iniciar** puede pulsarse antes; la integración espera datos válidos.
3. Fije N, I₀, γ, β mínima, β máxima, h, duración y velocidad. Para comparar condiciones de movimiento, utilice el mismo juego de parámetros y reinicie el experimento en cada repetición.
4. Registre períodos de reposo y de movimiento frente al PIR. Cambiar la actividad afecta progresivamente a una ventana de 10 segundos. Anote las condiciones observadas por separado para poder interpretar el índice.
5. Exporte el CSV y los PNG al terminar. Compare ventanas con sus marcas `timestamp_pir_ms`. Varias iteraciones pueden usar una misma trama cuando avanza deprisa el reloj simulado.
6. Reproduzca la validación numérica con `python run.py --test`. Para contrastar tres niveles controlados en la misma pantalla, abra **Laboratorio numérico**. Las curvas baja, media y alta usan M fijo de 0,10, 0,50 y 0,90.

### Tres relojes

| Reloj | Interpretación |
|---|---|
| Fecha y hora local | Instante de escritura de la iteración con su desplazamiento UTC. |
| Segundos reales de sesión | Reloj monotónico desde que se preparó o reinició el experimento en el panel. Incluye esperas y pausas. |
| Día simulado | Suma de pasos RK4 realizados con datos válidos. Al pausar o perder la señal, deja de avanzar. |

El contador `timestamp_pir_ms` identifica el momento de la telemetría en el reloj de la placa. La velocidad inicial de 0,5 días/s controla el presupuesto de tiempo simulado. La GUI consume ese presupuesto en pasos h y conserva el remanente mientras recibe datos válidos. Si se pierde la señal descarta el remanente. Para cada paso toma la ventana válida más reciente y mantiene β constante en las cuatro etapas.

### Qué conserva cada archivo

El CSV usa UTF-8, coma como delimitador y punto decimal. Cada fila contiene la fecha y hora, los segundos reales de sesión, el número de iteración, el día inicial y final, h efectivo, el último bit PIR, M, β, γ, N, Iₙ, las cuatro pendientes y el resultado `I_nuevo`. También conserva la fuente, el tiempo de placa y la configuración inicial para reproducir la corrida. `I_nuevo` representa los infectados activos al final de la fila. La tabla del panel muestra las últimas 200 filas en orden inverso.

En modo demostración un generador binario determinista precarga 10 segundos sintéticos para ofrecer una ventana inmediata. Funciona sin USB, identifica la fuente en la pantalla y escribe `demostracion` en el CSV. En ese modo el tiempo de placa queda vacío. El monitor muestra los últimos 180 segundos de adquisición. El PNG de actividad recupera del CSV todas las ventanas utilizadas en la integración, incluso si se exporta mucho después. Las demás gráficas presentan infectados, β, validación y escenarios de referencia.

## Ensayo con hardware del 3 de diciembre de 2026

Se identificó un UNO R4 WiFi en COM6, se compiló el sketch con el core Renesas 1.6.0 y se cargó por USB. La compilación con la firma del proyecto ocupó 72 988 bytes de programa y 9724 bytes de memoria global. El escritorio confirmó el firmware después del reinicio. El montaje funcionó con la matriz integrada y sin LCD.

La corrida utilizó N = 1000, I₀ = 10, γ = 0,15 día⁻¹, β mínima = 0,08, β máxima = 0,48, h = 0,1 día y velocidad de 2 días/s. La primera y la última fila se escribieron a las 05:43:22 y 05:43:52, hora de Panamá. El puesto ya llevaba unos 114,5 s preparado al comenzar la integración. Se conservaron los 600 pasos y sus entradas. [Registro CSV original del ensayo](../data/ensayo_com6_2026-12-03.csv)

| Magnitud | Observación |
|---|---|
| Tramas distintas utilizadas | 61, desde 185 000 hasta 215 000 ms en el reloj del UNO |
| Estado digital PIR | Se registraron tanto 0 como 1 |
| M medido | De 0,00 a 0,35 |
| β derivada | De 0,080 a 0,220 por día |
| Mínimo de I simulado | 5,2493 en el día 23,3 |
| Máximo de I simulado | 20,0532 en el día 59,4 |
| I simulado al día 60 | 19,9935673432 |

![Trayectoria calculada y actividad medida en el ensayo de COM6](ensayo_com6.png)

La curva superior usa días simulados. La inferior usa segundos transcurridos entre las tramas físicas utilizadas. La caída inicial y el repunte posterior se explican por el signo de β(1−I/N)−γ. Al reproducir los 600 pasos con la solución exacta por tramos y la β de cada fila, la mayor diferencia absoluta frente al CSV fue de 8,30 × 10⁻¹¹ personas.

El usuario observó un punto rojo en la matriz. Con I₀ = 10 y N = 1000 corresponden 0,96 puntos antes de redondear. La observación verifica un estado visible de la matriz. La correspondencia óptica de los 96 niveles y la lectura física del LCD quedan pendientes.

## Limitaciones y conclusiones preliminares

- Una sola corrida acredita la cadena D2 → M → β → RK4 → CSV. La orientación del sensor, el retardo de su módulo y la temperatura del entorno pueden cambiar el índice. Los ajustes de sensibilidad y retención del ensayo archivado quedaron sin registrar.
- El PIR aporta presencia de movimiento infrarrojo en un campo de visión. Los puntos de la interfaz son símbolos proporcionales de una población hipotética. La granulosidad es de un símbolo entre un máximo de 240 y de un LED entre 96 en la placa.
- El experimento de pasos sucesivamente menores obtuvo órdenes de 3,934 a 3,983. Esto permite defender la implementación de RK4 independientemente de cualquier hipótesis epidemiológica. [Derivación y tabla de convergencia](modelo_matematico.md)
- El modelo tiene una sola variable y una relación β(M) impuesta por la práctica. La concordancia numérica comprueba el cálculo. La comparación con datos clínicos externos queda pendiente; el proyecto carece de registros de pacientes y de parámetros clínicamente validados.
- Se ejercitaron la desconexión y el cambio de puerto mediante un dispositivo de prueba en memoria. La compilación, carga y adquisición de la corrida archivada utilizaron el UNO físico bajo Windows. La verificación nativa en Linux/CachyOS y la prueba del LCD requieren sus respectivos entornos.

