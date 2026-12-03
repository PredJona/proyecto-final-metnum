# Observatorio de movilidad y propagación

Proyecto de Métodos Numéricos de la **Universidad Tecnológica de Panamá**. Un Arduino UNO R4 WiFi mide actividad con un PIR HC-SR501. Python convierte la fracción de lecturas activas en una tasa didáctica y resuelve la ecuación del profesor mediante Runge–Kutta de cuarto orden. El montaje funciona con la matriz integrada y admite un LCD I²C opcional.

![Panel en modo demostración con actividad sintética](docs/panel.png)

## Ejecutar

Desde la carpeta que contiene `run.py`, con Python 3.11 o posterior disponible como `python`:

```text
python run.py
```

Conecte el UNO por USB y cierre cualquier monitor serial antes de iniciar. Para el primer arranque físico, instale Arduino CLI, añada su ejecutable al PATH y compruebe `arduino-cli version`. En Windows puede utilizar el instalador MSI. En Linux, incluido CachyOS, puede extraer el binario de su arquitectura en un directorio de su PATH. La primera preparación requiere acceso a Internet. [Instalación oficial de Arduino CLI](https://docs.arduino.cc/arduino-cli/installation/)

| Comando | Uso |
|---|---|
| `python run.py --demo` | Abre el mismo escritorio e inicia una corrida de datos sintéticos sin placa ni Arduino CLI. |
| `python run.py --test` | Ejecuta pytest, la interfaz fuera de pantalla y la reproducción del CSV de referencia. |
| `python run.py --upload` | Compila y vuelve a cargar incluso si la firma coincide. |
| `python run.py --no-upload` | Abre la aplicación después de confirmar el firmware compatible instalado. |
| `python run.py --port COM6` | Selecciona un puerto conocido. En Linux puede ser `/dev/ttyACM0`. |

El lanzador crea `.venv`, comprueba las versiones de las dependencias, instala los paquetes necesarios y usa el intérprete de ese entorno. En modo físico prepara `arduino:renesas_uno`, ArduinoJson 7.4.2 y hd44780 1.3.2. La biblioteca oficial Arduino_LED_Matrix viene con el core. El descubrimiento usa `arduino-cli board list --format json` y filtra por `arduino:renesas_uno:unor4wifi`. Si hay varias placas compatibles, el lanzador presenta una selección numerada.

El firmware comunica por USB una firma derivada del sketch y de las versiones de sus bibliotecas externas. Si coincide, el lanzador reutiliza el firmware. Después de una carga vuelve a enumerar los puertos y espera la confirmación de la placa. Los comandos se ejecutan como listas de argumentos. Bash, Zsh, Fish y PowerShell solo intervienen para iniciar Python.

## Durante una exposición

1. Abra **Panorama**. En modo físico pulse **Iniciar**. La placa dedica unos 60 s a estabilizar el PIR y otros 10 s a llenar su primera ventana. Durante esa espera el día simulado permanece fijo.
2. Observe **Índice de actividad** y **Tasa de contagio β**. La velocidad inicial es de 0,5 días simulados por segundo real. Con datos disponibles, 60 días transcurren en unos dos minutos. El selector permite acelerar o reducir el ritmo.
3. Use **Movilidad y contagio** para comparar la actividad frente a segundos reales con la β aplicada frente a días simulados. **Laboratorio numérico** presenta una referencia de actividad constante y tres escenarios reproducibles.
4. Abra **Tabla de iteraciones** para explicar las cuatro pendientes. **Pausar** detiene la integración y mantiene la adquisición activa. **Reiniciar**, aplicar parámetros o cambiar de fuente conserva el CSV anterior y prepara otro experimento.
5. **Exportar resultados** guarda una copia del CSV y cinco gráficas de 2400 píxeles de ancho en una subcarpeta nueva. El CSV original se escribe en `results/` mientras se ejecuta el ensayo. Los archivos con fuente `demostracion` contienen datos sintéticos.

## Objetivos y arquitectura

El problema de la práctica consiste en relacionar una observación binaria e irregular con una variable continua, y comprobar que el método numérico reproduce la dinámica esperada. El objetivo general es construir y validar esa cadena desde D2 hasta la solución de la ecuación diferencial. Los objetivos específicos son calcular M sobre una ventana conocida, aplicar una ley β(M) configurable, medir el error de RK4 y conservar los datos que permitan reproducir cada paso.

| Componente | Responsabilidad |
|---|---|
| `firmware/propagacion/propagacion.ino` | Adquisición, ventana móvil, protocolo v1, LCD opcional y matriz de 96 puntos. |
| `src/config.py`, `src/core/` | Parámetros, ecuación, referencia analítica, RK4 manual y generador sintético. |
| `src/hardware/` | Arduino CLI, encuadre y validación de mensajes, lectura serial y reconexión en un hilo. |
| `src/ui/`, `src/main.py` | Escritorio PySide6, cinco gráficas PyQtGraph, población proporcional y tabla de pasos. |
| `src/services/exporter.py` | Un CSV por experimento, con fecha local, fuente, parámetros y pendientes. |
| `data/`, `results/` | Captura física de referencia y directorio de salidas de cada sesión. |
| `tests/` | Pruebas del núcleo, protocolo, orquestador, integración de la interfaz y exportación. |

## Resultados y documentación del informe

En el ensayo del 3 de diciembre de 2026, la placa en COM6 aportó 61 tramas de sensor distintas para 600 iteraciones. La movilidad varió de 0 a 0,35. El modelo pasó de 10 a 19,9936 infectados simulados en 60 días. El montaje utilizó la matriz integrada. El usuario observó un punto rojo y confirmó que el LCD estaba ausente. Su funcionamiento visible queda pendiente de ensayo con el módulo conectado. [CSV del ensayo físico](data/ensayo_com6_2026-12-03.csv)

- [Circuito, estabilización y pantallas](docs/circuito.md)
- [Modelo, iteración desarrollada y convergencia](docs/modelo_matematico.md)
- [Protocolo USB y recuperación de errores](docs/protocolo_serial.md)
- [Metodología, resultados, limitaciones y conclusiones](docs/metodologia_experimental.md)

## Resolución de problemas

| Síntoma | Acción |
|---|---|
| Arduino CLI no aparece | Abra una terminal nueva tras añadirlo al PATH y ejecute `arduino-cli version`. |
| No se identifica la placa | Revise el cable USB de datos y ejecute `arduino-cli board list --format json`. Use `--port` si reconoce el dispositivo. |
| Puerto ocupado o acceso denegado | Cierre el monitor del IDE y otras copias de la aplicación. En Linux, consulte los permisos del dispositivo con `ls -l /dev/ttyACM0` y los grupos de su sesión con `id -nG`. El grupo lo determina la distribución. |
| El PIR aparece en espera | Consulte el estado de estabilización/ventana y revise OUT → D2 y la tierra común. Un M válido de cero corresponde a una ventana totalmente inactiva. |
| El LCD conectado está en blanco | Revise dirección, contraste, masa común y SDA/SCL. La detección se realiza al arrancar la placa. |
| En Linux Qt no abre una ventana | Ejecute en una sesión gráfica con el soporte Qt de Wayland o X11/XCB y sus bibliotecas de sistema. `--test` también funciona fuera de pantalla. |

El entorno de verificación fue Windows con Python 3.14.6, Arduino CLI 1.5.1 y core Renesas 1.6.0. El código incluye rutas y arranque para Linux. La ejecución nativa en CachyOS queda pendiente.

## Verificación de la entrega

- `python run.py` identificó el UNO R4 WiFi, compiló, cargó el firmware, confirmó su firma después del reinicio y abrió el panel en COM6. El CSV archivado documenta la corrida física.
- `python run.py --demo` abrió el panel con la etiqueta **Datos sintéticos**. La prueba de arranque comprobó que avanzó la integración, terminó el cálculo de referencia y se escribió el CSV.
- `python run.py --test` pasó **65 pruebas**. Se verificaron las cuatro etapas RK4, el orden de convergencia, casos límite, tramas fragmentadas, pausa, reinicio, reconexión con cambio de puerto mediante un dispositivo en memoria y las cinco imágenes exportadas.
- Durante la validación se ajustó la tabla para actualizar solo las celdas visibles y se corrigió la exportación de actividad para recuperar del CSV el ensayo completo. Así se conserva el intervalo usado por RK4 aunque el monitor de 180 segundos siga recibiendo datos después de finalizar.

