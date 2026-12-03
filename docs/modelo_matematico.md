# Ecuación del profesor y método RK4

## Formulación

La variable de estado es I(t), número continuo de infectados activos en una población fija N. El tiempo se mide en días. La ecuación solicitada es

```text
dI/dt = β I (1 − I/N) − γ I = (β − γ) I − (β/N) I².
```

Es una ecuación logística con recuperación. Está relacionada matemáticamente con SIS al escribir S = N − I y devolver las recuperaciones al grupo susceptible. El título de la práctica utiliza «SIR simplificado». El cálculo tiene una sola variable de estado y carece de un compartimento R independiente. Durante la integración se mantienen los decimales de I; el redondeo se reserva para las visualizaciones que lo requieren.

| Parámetro inicial | Valor y unidad |
|---|---|
| N, I₀ | 1000 y 10 personas |
| γ | 0,15 día⁻¹ |
| β mínima, β máxima | 0,08 y 0,48 día⁻¹ |
| h, T | 0,1 días y 60 días |

Para M = lecturas activas / lecturas totales, la hipótesis es β = β mínima + (β máxima − β mínima) M. Con los valores iniciales resulta β = 0,08 + 0,40 M. Las tasas son didácticas y configurables. Carecen de calibración clínica.

Con β y γ constantes, I = 0 es equilibrio. Para β > γ existe otro equilibrio positivo, I* = N(1 − γ/β). Una trayectoria con I por debajo de I* y por encima de cero crece. Para β ≤ γ y tasas positivas, I desciende hasta aproximarse a cero. El indicador del panel toma el signo de la derivada en el estado actual para mostrar crecimiento, descenso o equilibrio.

## Referencia analítica

Escriba r = β − γ y a = β/N. Para I₀ > 0, la sustitución u = 1/I conduce a u′ + r u = a. Al integrar con u(0) = 1/I₀ se obtiene

```text
r ≠ 0:   I(t) = I₀ exp(rt) / [1 + (a I₀/r)(exp(rt) − 1)].
r = 0:   I(t) = I₀ / (1 + a I₀ t).
I₀ = 0:  I(t) = 0.
```

El código usa `expm1` cerca de r = 0. Para r > 0 reescribe la fracción con exp(−rt), evitando el desbordamiento en tiempos grandes. La gráfica de validación fija M = 0,50 durante su experimento de referencia. La trayectoria del PIR admite una β diferente en cada paso. Para reproducirla con la solución exacta se debe aplicar esta última por tramos con la β de cada fila.

## Un paso completo

En el paso n se fija la β obtenida de la última ventana válida y se evalúa f(t,I) = βI(1−I/N) − γI cuatro veces. Las k son pendientes en personas/día.

```text
k₁ = f(tₙ, Iₙ)
k₂ = f(tₙ + h/2, Iₙ + h k₁/2)
k₃ = f(tₙ + h/2, Iₙ + h k₂/2)
k₄ = f(tₙ + h,   Iₙ + h k₃)
Iₙ₊₁ = Iₙ + h (k₁ + 2k₂ + 2k₃ + k₄)/6
```

Tome M = 0,50, β = 0,28, γ = 0,15, N = 1000, t₀ = 0, I₀ = 10 y h = 0,1. Entonces f(t,I) = 0,13 I − 0,00028 I².

| Etapa | Tiempo (días) | I evaluada | Sustitución y pendiente (personas/día) |
|---|---:|---:|---|
| k₁ | 0,00 | 10,0000000000 | 0,13(10) − 0,00028(10)² = 1,2720000000 |
| k₂ | 0,05 | 10 + 0,05 k₁ = 10,0636000000 | f(0,05; 10,0636000000) = 1,2799107074 |
| k₃ | 0,05 | 10 + 0,05 k₂ = 10,0639955354 | f(0,05; 10,0639955354) = 1,2799598979 |
| k₄ | 0,10 | 10 + 0,10 k₃ = 10,1279959898 | f(0,10; 10,1279959898) = 1,2879181139 |

Al ponderar las pendientes se obtiene I₁ = 10 + (0,1/6)(1,2720000000 + 2·1,2799107074 + 2·1,2799598979 + 1,2879181139) = **10,1279943221**. Se conservan los valores internos sin truncar. Si T no es múltiplo de h, el último paso se acorta hasta T.

## Convergencia y escenarios calculados

Se fijaron las condiciones anteriores y se comparó I(20) con la solución exacta en el mismo día. El orden observado entre dos errores sucesivos es log₂(Eₕ/Eₕ/₂). El error global de RK4 clásico para esta función suave es de orden h⁴.

| h (días) | I(20) por RK4 | Error absoluto (personas) | Orden observado |
|---:|---:|---:|---:|
| 1 | 106,142954199 | 2,976 × 10⁻⁴ | — |
| 0,5 | 106,143232294 | 1,947 × 10⁻⁵ | 3,934 |
| 0,25 | 106,143250522 | 1,245 × 10⁻⁶ | 3,967 |
| 0,125 | 106,143251688 | 7,874 × 10⁻⁸ | 3,983 |

Con h = 0,1 días y los parámetros iniciales, los escenarios controlados ofrecen una segunda comparación.

| Actividad fija M | β (día⁻¹) | I(60) por RK4 | I(60) analítica |
|---:|---:|---:|---:|
| 0,10 | 0,12 | 1,5995819683 | 1,5995819683 |
| 0,50 | 0,28 | 455,8015720608 | 455,8015720684 |
| 0,90 | 0,44 | 659,0897218848 | 659,0897218849 |

La interfaz valida 0 ≤ I₀ ≤ N, tasas no negativas y pasos positivos. Limita cada corrida a 100 000 pasos y usa la condición conservadora min(h,T)(β máxima + γ) ≤ 1. Si el usuario solicita un paso excesivo, puede reducir h desde **Parámetros**. El integrador conserva la ecuación original en todos los pasos.

