# Montaje del laboratorio

La adquisición usa un UNO R4 WiFi, su matriz integrada de 12 × 8, un HC-SR501 y un cable USB de datos. El LCD de 16 × 2 con adaptador I²C es opcional. El ensayo archivado se hizo sin LCD.

| Módulo | Terminal | UNO R4 WiFi |
|---|---|---|
| PIR HC-SR501 | VCC | 5V |
| PIR HC-SR501 | GND | GND |
| PIR HC-SR501 | OUT | D2 |
| LCD 16 × 2 opcional | VCC | 5V |
| LCD 16 × 2 opcional | GND | GND |
| LCD 16 × 2 opcional | SDA | A4 / SDA |
| LCD 16 × 2 opcional | SCL | A5 / SCL |

Con la placa desconectada del USB, identifique cada terminal por la serigrafía del módulo y conecte los cables. El UNO comparte A4 con SDA y A5 con SCL en este bus. [Manual oficial del UNO R4 WiFi](https://docs.arduino.cc/tutorials/uno-r4-wifi/cheat-sheet/)

## Del movimiento al índice M

El PIR responde a variaciones de radiación infrarroja en su campo de visión. La salida digital puede seguir alta durante el tiempo de retención configurado tras una detección. Registre la sensibilidad, la retención, la posición y el modo de disparo cuando compare ensayos. [Ficha del HC-SR501 de Joy-IT](https://joy-it.net/en/products/SEN-HC-SR501)

El sketch espera 60 s desde el arranque. Después lee D2 con `digitalRead` cada 100 ms y conserva las últimas 100 muestras en un búfer circular. Resta del total activo el bit antiguo y suma el nuevo. Con la ventana completa, 65 unos equivalen a M = 0,65. Si se pierde un intervalo de muestreo completo, reconstruye la ventana. El programa usa `millis()` y diferencias de enteros sin signo para las tareas periódicas.

La adquisición representa tiempo con la salida alta. El PIR carece de medición de distancia, conteo de personas, identificación individual y detección de infecciones o contagios.

## Matriz integrada

La última simulación recibida define el objetivo `redondear(96 × I/N)`. El sketch usa `Arduino_LED_Matrix` y actualiza un punto por intervalo de 18 ms hasta alcanzar el objetivo. Así se ve tanto el crecimiento como la disminución. Al perder el enlace conserva la última indicación. [Matriz LED del UNO R4 WiFi](https://docs.arduino.cc/tutorials/uno-r4-wifi/led-matrix/)

Con N = 1000, los valores simulados I = 0, 10, 250, 500 y 1000 corresponden a 0, 1, 24, 48 y 96 puntos tras la transición. Para inspeccionar esas proporciones, abra **Parámetros**, indique I inicial, aplique y espere la siguiente trama válida. La GUI transmite el estado calculado incluso al pausar.

## Conectar el LCD más adelante

Monte el módulo según la tabla y reinicie la placa. El firmware ya contiene el controlador para un adaptador compatible con HD44780 en **0x27**. Comprueba la presencia I²C y el resultado de inicializar 16 columnas y 2 filas. Si su adaptador utiliza otra dirección, ajuste `LCD_ADDRESS` en el sketch y ejecute `python run.py`. [Biblioteca hd44780](https://github.com/duinoWitchery/hd44780)

Cada tres segundos se alternan la actividad y β junto a I/N con el día simulado y el estado de la conexión. Durante la preparación aparecen la cuenta de estabilización y el llenado de la ventana. Para verificarlo, contraste ambas páginas con el panel y, al cerrar la aplicación, compruebe que el LCD muestra «sin enlace» y que la actividad local continúa.

