# Protocolo USB v1

El puerto se abre a 115200 baudios, 8 bits, sin paridad y con un bit de parada. Cada línea contiene un objeto JSON UTF-8 y termina en LF. Se admite CRLF. Los mensajes del proyecto caben en 256 bytes antes de LF. El campo entero `v` fija la versión y `type` identifica el mensaje.

| Dirección | Tipo | Finalidad |
|---|---|---|
| PC → UNO | `hello` | Solicita identidad, versión compatible, firma y disponibilidad del LCD. |
| UNO → PC | `ready` | Confirma que responde el firmware de este proyecto. |
| UNO → PC | `sensor` | Comunica fase del PIR, muestras en ventana y, al completarse, actividad. |
| PC → UNO | `simulation` | Envía el día, el valor continuo de I, N y β para las pantallas. |
| PC → UNO | `ping` | Mantiene vivo el enlace mientras faltan valores utilizables. |

## Ejemplo de intercambio

Estas líneas ilustran el formato. Los números del ejemplo son didácticos.

```jsonl
{"v":1,"type":"hello"}
{"v":1,"type":"ready","firmware":"utp-movilidad","build":"manual","lcd":false}
{"v":1,"type":"sensor","timestamp_ms":12000,"state":"warmup","samples":0,"pir":null,"mobility":null}
{"v":1,"type":"sensor","timestamp_ms":65000,"state":"filling","samples":51,"pir":null,"mobility":null}
{"v":1,"type":"sensor","timestamp_ms":71000,"state":"ready","samples":100,"pir":1,"mobility":0.65}
{"v":1,"type":"simulation","day":12.5,"infected":125.0,"population":1000,"beta":0.34}
{"v":1,"type":"ping"}
```

En `ready`, la identidad debe ser `utp-movilidad` y `build` una cadena no vacía. El compilador del lanzador incorpora una firma `fw_…`. La compilación manual usa `manual`. El estado `ready` del sensor significa que ya hay una ventana completa. El mensaje de disponibilidad del firmware puede llegar mucho antes de esa ventana.

## Campos y tiempos

- `timestamp_ms` es el contador sin signo de 32 bits de la placa. Puede volver a cero al reiniciarla o al completar un ciclo. La GUI utiliza el reloj monotónico del PC para decidir si una muestra sigue vigente.
- `samples` va de 0 a 100. Durante `warmup` vale 0 y en `filling` es menor que 100. En ambas fases, `pir` y `mobility` viajan como nulos. Un cero de actividad solo se interpreta como medición con `state="ready"`.
- La trama válida tiene `pir` entero 0 o 1 y `mobility` entre 0 y 1. El bit PIR es la última lectura. M incluye los 100 bits de la ventana.
- La simulación envía día ≥ 0, N entero positivo, 0 ≤ I ≤ N y β ≥ 0. Los valores deben ser finitos. Los tipos, versión, identidad y campos obligatorios se comprueban antes de utilizar un mensaje.
- El firmware informa cada 500 ms. El PC pregunta por la identidad al abrir el puerto y vuelve a intentarlo durante el reinicio. Una vez conectado transmite la última simulación disponible o un `ping` aproximadamente cada 500 ms.

## Fragmentación y recuperación

Un solo hilo de Python posee el puerto. Acumula los fragmentos hasta LF, procesa varias líneas que lleguen juntas y descarta UTF-8 o JSON inválido. Si se excede el límite, ignora la línea hasta el siguiente LF. El firmware aplica un límite equivalente y un presupuesto de lectura por vuelta para conservar el muestreo de D2.

La GUI congela el avance cuando la última lectura supera 2 s o cuando el PIR reconstruye su ventana. El trabajador cierra el enlace tras 3 s sin tramas de sensor válidas, reintenta y verifica de nuevo el firmware. Si hay identificador USB disponible puede recuperar la misma placa en otro puerto. Un puerto ocupado produce un estado de error y reintentos. El monitor serial del IDE y la aplicación deben utilizar el dispositivo en momentos distintos.

En la placa, 5 s sin un mensaje válido del PC marcan el enlace como perdido. El PIR continúa muestreando. La matriz conserva la última simulación y el LCD disponible muestra el estado del enlace. Al cerrar el escritorio se solicita la salida del trabajador y se cierra el puerto.

