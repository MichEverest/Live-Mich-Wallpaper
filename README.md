# Live Mich Wallpaper

Usa videos como fondo de escritorio animado en **Linux Mint (Cinnamon, X11)**.

La app guarda una biblioteca de videos y reproduce el que elijas detrás de los iconos del
escritorio con [mpv](https://mpv.io/). Los iconos y el menú del clic derecho de Nemo siguen
funcionando. El wallpaper sigue activo aunque cierres la ventana de la app, y vuelve a arrancar
solo al iniciar sesión.

> Por ahora solo funciona en Linux Mint con Cinnamon sobre X11. No es compatible con Wayland.

## Requisitos

- Linux Mint con Cinnamon (X11)
- Python 3.10 o superior
- Paquetes de apt: `mpv`, `python3-gi`, `python3-gi-cairo`, `python3-cairo`, `gir1.2-gtk-3.0`,
  `gir1.2-wnck-3.0`

No necesita paquetes de pip.

## Instalación

```bash
./install.sh
```

El instalador:

1. instala las dependencias con `sudo apt install`;
2. copia el paquete a `~/.local/share/live-mich-wallpaper/app/`;
3. instala el icono en `~/.local/share/icons/hicolor/`;
4. crea el lanzador `~/.local/share/applications/live-mich-wallpaper.desktop`.

Después, busca **Live Mich Wallpaper** en el menú de aplicaciones.

Para ejecutarla sin instalar, desde la carpeta del proyecto:

```bash
env PYTHONPATH=src python3 -m live_mich_wallpaper
```

## Uso

| Botón | Qué hace |
|---|---|
| **Añadir video** | Elige un video, ponle nombre (si lo dejas vacío, se usa el nombre del archivo) y una descripción opcional. El video se copia a la carpeta de datos de la app. |
| **Aplicar** | Pone el wallpaper seleccionado como fondo y activa el arranque automático al iniciar sesión. |
| **Eliminar** | Tras pedir confirmación, borra el wallpaper y su copia del video. Si estaba activo, primero lo desactiva. |
| **Desactivar** | Detiene el wallpaper animado y quita el arranque automático. |

La línea de arriba indica qué wallpaper está activo, y en la lista aparece marcado con **● Activo**.

### Ahorro de calor y energía

- **Limitar a 30 fps (menos calor):** interruptor de la ventana principal, activado por defecto.
  Si lo apagas, el video se reproduce a sus fps originales (por ejemplo 60). El cambio se aplica
  al momento y se guarda en `settings.json`.
- **Pausa automática:** cuando una ventana maximizada o a pantalla completa tapa el escritorio,
  el video se pausa y la tarjeta gráfica deja de trabajar en él. Se reanuda solo al volver a
  verse el escritorio.
- mpv usa siempre el perfil `fast` (escalado bilineal), que en las pruebas redujo a menos de la
  mitad el consumo extra de la GPU sin diferencia visible en un fondo de pantalla.

## Desinstalación

```bash
./uninstall.sh
```

Detiene el wallpaper y borra el arranque automático, el lanzador, el icono y la app. Antes de borrar tus
videos y la biblioteca, pide confirmación.

## Cómo funciona

- **Interfaz** (`python3 -m live_mich_wallpaper`): ventana GTK 3 para gestionar la biblioteca.
- **Daemon** (`python3 -m live_mich_wallpaper --daemon`): proceso en segundo plano que crea una
  ventana de tipo `DESKTOP` del tamaño del monitor principal e incrusta mpv en ella con `--wid`.
  Solo puede haber un daemon a la vez.
- Al aplicar un wallpaper se crea `~/.config/autostart/live-mich-wallpaper.desktop`, que lanza el
  daemon 4 segundos después de iniciar sesión.

Datos en `~/.local/share/live-mich-wallpaper/`:

| Ruta | Contenido |
|---|---|
| `videos/` | Copias de los videos (`<id>_<nombre original>`) |
| `library.json` | Biblioteca: `{"items": [{"id", "name", "description", "file"}], "active": id \| null}` |
| `daemon.pid` | PID del daemon en ejecución |
| `daemon.log` | Registro del daemon y de mpv |
| `settings.json` | Ajustes (`limit_fps`) |
| `mpv.sock` | Socket de control de mpv mientras se reproduce |
| `app/` | Copia instalada del paquete |

## Estructura del proyecto

```
├── pyproject.toml            Metadatos, configuración de ruff y pytest
├── install.sh / uninstall.sh
├── src/live_mich_wallpaper/
│   ├── __main__.py           Elige entre interfaz y daemon según los argumentos
│   ├── constants.py          Nombres, rutas, tiempos y opciones de mpv
│   ├── files.py              Escritura atómica y borrado de archivos
│   ├── library.py            Wallpaper y Library: la biblioteca en library.json
│   ├── settings.py           Ajustes guardados en settings.json
│   ├── mpv_ipc.py            Órdenes a mpv por su socket (pausa)
│   ├── desktop_cover.py      Detecta si una ventana maximizada tapa el escritorio
│   ├── autostart.py          Archivo de autoinicio
│   ├── daemon_control.py     PID, arranque y parada del daemon, comprobación de mpv
│   ├── nemo.py               Lectura y restauración de org.nemo.desktop desktop-layout
│   ├── wallpaper_window.py   Modo --daemon: ventana DESKTOP + mpv
│   ├── assets/icons/         Icono de la app en tamaños de 16 a 512 px
│   └── ui/
│       ├── main_window.py    Ventana principal
│       ├── add_dialog.py     Diálogo «Añadir video»
│       └── dialogs.py        Mensajes y confirmaciones
└── tests/
    ├── test_library.py
    └── test_settings.py
```

## Desarrollo

Las herramientas de desarrollo se instalan aparte, por ejemplo en un entorno virtual que vea los
paquetes del sistema (para PyGObject):

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install ruff pytest
```

Tests y calidad del código:

```bash
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

Los tests usan carpetas temporales y no tocan tu carpeta personal.

## Problemas conocidos

### Iconos y clic derecho en Cinnamon

En Cinnamon, los iconos y el menú del clic derecho del escritorio los dibuja una ventana de
`nemo-desktop`. Si la ventana del video queda encima, desaparecen. Por eso, el daemon:

- usa una ventana de tipo `DESKTOP` y **no** llama a `set_keep_below`, que la subiría por encima
  de la capa donde vive Nemo;
- deja pasar todos los clics al escritorio (región de entrada vacía);
- 1,5 s después de mostrarse, cambia `org.nemo.desktop desktop-layout` a `false::false` y,
  1,2 s después, restaura el valor original. Así Nemo recrea su ventana por encima de la nuestra.

Si el daemon se cierra durante esos segundos, restaura el valor original antes de salir. Si aun
así los iconos no vuelven, restáuralos a mano:

```bash
gsettings set org.nemo.desktop desktop-layout 'true::false'
```

### El equipo se calienta o se apaga solo (iMac con GPU AMD)

En algunos iMac la GPU ya está cerca de su límite (110 °C) con un fondo estático: la memoria de
vídeo se queda a máxima frecuencia y el ventilador no sube lo suficiente. Un video encima puede
llevarla al apagado de protección. Además de usar el límite de 30 fps:

```bash
cat /sys/class/hwmon/hwmon*/temp1_input
echo 3200 | sudo tee /sys/devices/platform/applesmc.768/fan1_min
echo low | sudo tee /sys/class/drm/card1/device/power_dpm_force_performance_level
```

La primera línea muestra las temperaturas (en milésimas de grado). La segunda sube la velocidad
mínima del ventilador y la tercera pone la GPU en bajo consumo. Las dos últimas se pierden al
reiniciar.

### Dónde mirar si algo falla

El registro está en `~/.local/share/live-mich-wallpaper/daemon.log`. La línea
`Cannot load libcuda.so.1` es un aviso de mpv al probar la aceleración por hardware y es
inofensiva.

Para comprobar que no quedan procesos:

```bash
pgrep -a mpv
pgrep -af "live_mich_wallpaper --daemon"
```
