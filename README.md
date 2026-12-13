# 📡 WiFi Radar v1.0

**Convierte tu Android en un radar WiFi real utilizando Termux.**

WiFi Radar es una herramienta gratuita desarrollada por **TodoReal** que permite analizar la intensidad de tu conexión WiFi mediante un radar interactivo en la terminal de Android.

Incluye mediciones reales de señal, animaciones estilo hacker, alertas sonoras, brújula y detección de movimiento para ayudarte a identificar las zonas de tu casa donde recibes mejor cobertura.

No necesita root.

## Características

- **Radar circular animado:** interfaz de terminal con barrido estilo hacker.
- **Mediciones reales:** muestra la intensidad de tu conexión WiFi en dBm.
- **Alertas sonoras:** los pitidos cambian según la intensidad de la señal.
- **Detección de pasos:** utiliza el acelerómetro del teléfono para estimar desplazamientos.
- **Brújula:** detecta los cambios de orientación del dispositivo.
- **Mejores señales:** registra las tres mejores intensidades detectadas.
- **Indicadores de colores:** distingue zonas con señal fuerte, media o débil.
- **Orientación aproximada:** ofrece indicaciones para regresar a una zona donde se registró mejor señal.
- **Sin root:** funciona mediante Termux y Termux:API.

## Requisitos

- Un teléfono Android.
- Termux instalado.
- La aplicación complementaria Termux:API.
- Conexión a una red WiFi.
- Python 3.
- Sensores de orientación y acelerómetro compatibles para las funciones de movimiento.

**Importante:** Termux y Termux:API deben instalarse desde fuentes compatibles. No mezcles versiones de distintas distribuciones.

## Instalación

### 1. Actualizar Termux

Abre Termux y ejecuta:

```bash
pkg update && pkg upgrade -y
```

### 2. Instalar las dependencias

```bash
pkg install python termux-api curl -y
```

También necesitas tener instalada la aplicación Android **Termux:API**, que permite acceder a las funciones del dispositivo.

### 3. Conceder acceso al almacenamiento

```bash
termux-setup-storage
```

Acepta el permiso cuando Android lo solicite.

### 4. Descargar WiFi Radar

```bash
curl -fL https://raw.githubusercontent.com/TodoReal/wifiradar/main/wifiradar.py -o ~/wifiradar.py
```

### 5. Iniciar el radar

Para ayudar a mantener activos los procesos de Termux:

```bash
termux-wake-lock
```

Ahora ejecuta:

```bash
python ~/wifiradar.py
```

¡Listo! El radar comenzará a analizar tu conexión WiFi.

## Controles

| Tecla | Función |
|---|---|
| `B` | Activar o desactivar los pitidos |
| `R` | Reiniciar el recorrido y las mediciones guardadas |
| `Q` | Salir de WiFi Radar |

Al terminar, puedes liberar el bloqueo de suspensión:

```bash
termux-wake-unlock
```

## ¿Cómo interpretar la señal WiFi?

La intensidad WiFi se expresa en **dBm**. Cuanto más cerca de cero sea el valor, más fuerte será la señal recibida.

| Señal | Interpretación aproximada |
|---|---|
| -30 dBm | Excelente |
| -40 dBm | Muy fuerte |
| -50 dBm | Buena |
| -60 dBm | Aceptable |
| -70 dBm | Débil |
| -80 dBm | Muy débil |
| -90 dBm | Extremadamente débil |

**Ejemplo:** una señal de -40 dBm es más fuerte que una de -75 dBm.

La intensidad de señal no representa directamente la velocidad de Internet.

## ¿Cómo funciona el radar?

WiFi Radar combina tres fuentes de información:

1. **WiFi:** obtiene la intensidad real de la red a la que está conectado el teléfono.
2. **Brújula:** identifica la orientación del dispositivo.
3. **Acelerómetro:** analiza las variaciones de movimiento para estimar los pasos.

Con esta información, el programa registra zonas donde se recibieron mejores señales y ofrece indicaciones aproximadas para regresar.

**Aclaración importante:** WiFi Radar no detecta la ubicación exacta del router ni utiliza GPS para posicionarlo. Los puntos y las flechas son estimaciones que pueden acumular errores.

## Solución de problemas

### No aparecen mediciones WiFi

Comprueba que el teléfono esté conectado a una red WiFi y ejecuta:

```bash
termux-wifi-connectioninfo
```

Verifica que Termux:API tenga los permisos necesarios.

### No funciona la brújula o el acelerómetro

Consulta los sensores disponibles:

```bash
termux-sensor -l
```

La versión 1.0 utiliza los sensores `orientation` y `lsm6dso_acc`. Estos nombres pueden variar dependiendo del fabricante del teléfono.

### El radar se detiene inesperadamente

Comprueba que Android no tenga restricciones de batería para Termux y Termux:API.

También puedes activar:

```bash
termux-wake-lock
```

Este comando ayuda a mantener la CPU activa, pero no garantiza que Android nunca interrumpa la aplicación.

### No se escuchan los pitidos

Revisa el volumen multimedia y comprueba que Termux:API tenga acceso al reproductor multimedia.

## Limitaciones

- Solo analiza la intensidad WiFi de la conexión activa.
- No muestra la posición real del router.
- La detección de pasos puede confundir movimientos del teléfono con desplazamientos.
- La compatibilidad de los sensores puede variar entre dispositivos.
- Las indicaciones de regreso son aproximadas.
- La aplicación necesita acceso a las funciones de Termux:API.

## Privacidad

WiFi Radar ejecuta las mediciones en tu dispositivo y no requiere una cuenta de usuario.

El código de esta versión no incluye una función para enviar las mediciones a un servidor externo. Sin embargo, utiliza las funciones de Android expuestas mediante Termux:API.

## Proyecto

**Nombre:** WiFi Radar  
**Versión:** 1.0  
**Desarrollador:** TodoReal  
**Plataforma:** Android / Termux  
**Lenguaje:** Python

**Sitio web:** https://todoreal.com

**Repositorio:** https://github.com/TodoReal/wifiradar

---
