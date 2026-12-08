# Auditoría experimental del HP Victus

Fecha: 7 de diciembre de 2026, hora de Argentina. Equipo en uso, con batería y
HDMI desconectado. Esta auditoría no cambió la configuración versionada ni
activó una nueva generación de NixOS.

## Resumen ejecutivo

1. El recolector histórico impide que la GPU dedicada vuelva a suspenderse en
   el escenario ensayado después de una activación. Al detenerlo, la GPU pasó a
   D3cold. Cuando ya estaba suspendida, reanudar el recolector no la despertó.
   No son equivalentes despertar un dispositivo y prolongar su actividad.
2. El archivo de acceso administrativo de K3s tiene modo `644`: cualquier
   usuario local que pueda atravesar sus directorios puede leerlo. K3s estaba
   detenido durante la auditoría. Este riesgo no depende del ahorro energético.
3. El brillo estaba al 99 % y la pantalla a 144 Hz durante el ensayo de GPU.
   AMD P-State estaba activo y todas las políticas CPU usaban
   `balance_performance`, aun con batería. Son oportunidades de medición, no
   errores por sí mismas.
4. El modo de referencia para autonomía es la capacidad reportada, 41,568 Wh.
   No hay evidencia suficiente para concluir que el 20,8 % de diferencia con
   los 52,5 Wh nominales sea desgaste, ni para atribuirlo a una función BIOS.

## Inventario y procedencia

- DMI: `Victus by HP Gaming Laptop 15-fb2xxx`, SKU `9Z7L4UA#ABA`, placa
  `8D07`, BIOS F.06. CPU: Ryzen 5 7535HS, 6 núcleos y 12 hilos.
- Memoria visible: aproximadamente 30 GiB de RAM utilizable. La cantidad y
  velocidad físicas de los módulos no se verificaron independientemente.
- PCI: `03:00.0`, AMD `1002:743f`, Navi 24; `08:00.0`, AMD `1002:1681`,
  Rembrandt; controlador `amdgpu` en ambas. La base PCI instalada muestra
  nombres genéricos 6500M y 680M, que no prueban el modelo comercial exacto.
  AMD identifica el 7535HS con Radeon 660M; la RX 6550M corresponde al dato
  del usuario y a la familia, no a una identificación PCI inequívoca.
- RTL8852BE `05:00.0`, controlador `rtw89_8852be`; WD_BLACK SN850X
  `07:00.0`, firmware `620361WD`. Pantalla `eDP-1` conectada al dispositivo
  integrado; `card1-HDMI-A-1`, asociado al dispositivo dedicado, desconectado.
- Kernel `7.3.5`, NixOS `26.11.20261121.2786a2a`, Hyprland `0.57.2`.
  El `flake.lock` fija nixpkgs a `2786a2a72088ecf32aea5b3ec52099e6a7cff78f`.
  La revisión de configuración activa informa el mismo commit de repositorio,
  `ccaf8c2b6455efe70616fd221650510be59058a9`, con sufijo `dirty`: no prueba
  que los archivos de la generación coincidan byte a byte con el árbol actual.
- Batería HP `Primary`: 113 ciclos; `energy_full` y `energy_full_design`
  reportan ambos 41,568 Wh. El dato físico de 52,5 Wh procede del usuario y
  es compatible con la documentación de la familia, no de una lectura física.

## Método y límites de medición

Los CSV contienen tiempos locales y monotónicos, lecturas de potencia en µW y
contadores acumulados del kernel en ms. Se consultaron `runtime_status`,
`runtime_active_time`, `runtime_suspended_time` y `power_state`; no se usaron
sensores de GPU como monitor durante la prueba principal. Antes de cambiar una
fase se comprobaron alimentación y HDMI. Una interrupción ejecuta la cláusula
de restauración del servicio.

La prueba A/B/A esperó 30 s de estabilización y tomó 13 muestras a intervalos
de 10 s durante 120 s por fase. El estado inactivo de B se comprobó además en
systemd. El brillo estaba en 64880/65535 y la pantalla en 144 Hz. LACT estaba
activo. Se mantuvo la sesión abierta, pero la actividad del usuario, ChatGPT,
la auditoría y la carga del equipo no se controlaron; una evaluación Nix ocurrió
durante B. Las diferencias de potencia son orientativas, no un efecto causal
aislado en vatios. Las potencias de batería no miden por separado la GPU.

## Resultados de GPU

### Prueba A/B/A

| Fase | Recolector | Tiempo observado | Suspendida | Activa | Potencia media |
| --- | --- | ---: | ---: | ---: | ---: |
| A1 | activo | 120,15 s | 0,00 s | 120,16 s | 19,19 W |
| B | detenido | 120,10 s | 120,10 s | 0,00 s | 11,95 W |
| A2 | restaurado | 120,18 s | 120,18 s | 0,00 s | 12,76 W |

En A1 las muestras fueron `active`/D0; en B y A2, `suspended`/D3cold.
Los deltas pueden diferir unas milésimas del tiempo de reloj porque los archivos
se leen secuencialmente. Las medias aritméticas usan las 13 lecturas de potencia;
las diferencias de energía entre extremos corresponden aproximadamente a
19,03 W, 12,11 W y 12,79 W. La cuantización del medidor limita estos valores
en intervalos cortos.

A1 y B sugieren que el servicio contribuye a sostener la actividad. A2 descarta
la versión fuerte de la hipótesis: en este estado y kernel, el servicio activo
no despertó de inmediato la GPU ya suspendida. No se debe interpretar la
diferencia A1-B como ahorro neto garantizado.

### Lecturas aisladas y activación controlada

Con el recolector detenido y la GPU en D3cold, una lectura aislada de
`gpu_busy_percent` devolvió errno 16 y la GPU siguió suspendida. Se repitió
con `temp1_input`, con el mismo resultado. El archivo `sensores.json` conserva
las observaciones; no identifica el comportamiento de todos los kernels ni
todos los sensores.

Después se abrió y cerró una vez el render node perteneciente a `03:00.0`.
La GPU pasó a D0. Durante 60,11 s con el recolector activo, el contador sumó
60,11 s activos y 0 s suspendidos. Al detener el recolector, en los siguientes
60,11 s sumó 2,88 s activos y 57,22 s suspendidos; la primera lectura a los
5 s ya mostró D3cold. Medias de batería: 16,04 W y 9,82 W, respectivamente,
con las mismas reservas sobre carga variable. El servicio fue restaurado.

El control positivo de activación y la comparación al detener el servicio
respaldan la retención posterior a una activación. No se aislaron entre sí las
dos lecturas mientras la GPU estaba activa, por lo que no se atribuye el efecto
a una línea de sensor en particular. El código del kernel consultado en la rama
principal usa acceso condicionado al estado activo para `gpu_busy_percent`;
no se pudo verificar allí el fuente exacto 7.3.5 instalado. El ftrace previo
aportado por el usuario no fue repetido ni se contó como captura propia.

## Hallazgos priorizados

### Alta: retención de la GPU por el historial

`home/user.nix:273` inicia `victus-monitor` con el `collector.py` del árbol
local. Se verificó el PID y el `ExecStart` efectivos; el proceso había arrancado
después de la última modificación de los scripts. En `collector.py:37` hay un
`sleep(5)` y en la línea 48 se ejecuta `metrics.py --base` en cada vuelta.
`metrics.py:23` a `:26` identifica ambas GPU y consulta incondicionalmente carga
y temperatura. El autosuspend observado es 5000 ms: los períodos están en la
misma escala. El experimento demuestra el efecto combinado, no cuál lectura lo
causa individualmente.

La interfaz del monitor define además una consulta independiente cada tres
segundos en `monitor/eww.yuck:1`. Es una segunda ruta potencial de consulta si
está en uso; no se estableció que participara en la prueba principal. El script
`scripts/gpu-stat.sh` también lee sensores, pero no se encontró referencia a
él en la configuración EWW inspeccionada; el barrido sí encontró referencias
positivas a `metrics.py` y `media-tick.sh`. No se asume que esté ejecutándose.

### Alta: kubeconfig administrativo legible por otros usuarios

`modules/k3s.nix:11` a `:20` configura `--write-kubeconfig-mode=644`, y el
archivo real presenta ese modo. `namei -l` mostró directorios transitables por
otros usuarios en toda la ruta. Según K3s, ese archivo concede acceso
administrativo al clúster. No se probó con otra cuenta el acceso efectivo al
archivo o a la API.
La alternativa es un grupo administrativo específico y modo `0640`, usando
`--write-kubeconfig-group`, tras comprobar los usuarios y herramientas que lo
necesitan. Evitar copias de certificados porque K3s los renueva al arrancar.

### Media: cambio de modo y eventos de tapa

La pantalla ofrece 1920x1080 a 144 y 60 Hz. El primer intento de medición usó
`hyprctl keyword monitor`, devolvió `unknown request` y no cambió el modo;
se verificó 144 Hz después. Los bindings de tapa de
`dotfiles/hypr/.config/hypr/configs/binds.lua:275` a `:283` emplean el mismo
comando heredado. La incompatibilidad del comando está reproducida; el flujo
físico completo de cerrar y abrir la tapa no se probó.

Con `hyprctl eval` se realizó después una comparación exploratoria
144/60/144 Hz. Cada fase tuvo 30 s de estabilización y 60 s de muestreo,
con brillo 64880/65535 y batería; las medias fueron 12,45, 13,14 y 12,68 W.
Las estimaciones por caída de energía fueron 13,16, 12,45 y 12,44 W. La
actividad de la sesión y las lecturas de batería variaron, y el intervalo es
demasiado corto para atribuir una diferencia al refresco. El modo se restauró
a 144 Hz; los datos están en `pantalla_aba.csv`.

### Media: política energética por confirmar con ensayos

- AMD P-State: modo `active`, driver `amd-pstate-epp`, gobernador `powersave`,
  boost activado y EPP `balance_performance` en las 12 políticas. La lista
  disponible incluye `balance_power`, `power` y `dynamic`. El gobernador
  `powersave` no implica frecuencia fija ni boost desactivado.
- ASPM: política global `default`; no se midió la negociación por enlace.
  No se justifica forzar `pcie_aspm=force`.
- NVMe: `default_ps_max_latency_us=100000`; el PCI del NVMe está `on/active`.
  Eso no demuestra que APST esté activo ni inactivo: es un mecanismo distinto.
- Wi-Fi: NetworkManager efectivo tiene `wifi.powersave=2`, coherente con
  `modules/network.nix:10`. El driver y la conexión estaban activos; no se
  midieron latencia, estabilidad ni ahorro de habilitar power save. Bluetooth
  estaba habilitado. Los parámetros rtw89 de deshabilitación de ASPM y PS
  reportaron `N`, lo que no prueba por sí solo los estados alcanzados.
- USB: autosuspend global de 2 s; hay dispositivos en `auto` y uno en `on`.
  No se midió la energía individual ni se recomienda cambiar todos en bloque.
- CPU idle: driver `acpi_idle`, gobernador `menu`; POLL, C1, C2 y C3 estaban
  habilitados. En 30,02 s con 12 CPU lógicas, los contadores sumaron 320,51
  CPU-segundos en C3, 20,94 en C2 y 0,74 en C1. Esto es aproximadamente 89 %
  del tiempo lógico disponible en C3, en esa ventana y con lecturas secuenciales;
  no equivale a residencia del paquete ni a consumo. `usage` cuenta entradas
  en idle, no wakeups atribuidos a procesos. Datos en `cpuidle.csv`.
- Suspensión del sistema: `/sys/power/mem_sleep` ofrece únicamente `s2idle`.
  No se realizó un ciclo suspend/resume ni se midió drenaje durante sueño.
- En la consulta de systemd no había unidades fallidas de sistema ni de usuario.
  K3s y Ollama estaban inactivos; LACT, Bluetooth y NetworkManager, activos.
  La evaluación offline del flake actual dio TLP y PPD deshabilitados, LACT
  habilitado, `wifi.powersave = false` y `cpuFreqGovernor = null`. Es evaluación
  del árbol actual; la generación arrancada tiene revisión `dirty`.

### Baja: duplicación de trabajo y persistencia

El recolector recorre `/proc` cada ciclo, crea un Python hijo y ejecuta
`systemctl --failed` desde `metrics.py:34`, aunque `--base` solo necesite una
parte de los resultados. Además inserta y elimina filas antiguas en cada vuelta.
El intervalo de 5 s implica como máximo unas 17.280 muestras por día si la
máquina permanece activa; no se midió el costo físico de escritura. La base
inspeccionada tenía 2725 filas y 876544 bytes, con `journal_mode=delete`.
No hay evidencia para afirmar que SQLite o su tamaño sean un problema actual.

Dos procesos Quickshell estaban activos, pero se verificó que uno es la
superficie de wallpaper y el otro el selector de Ryogami. No son dos
superficies de fondo duplicadas: Hyprland mostró una sola. El temporizador de
16 ms de `Backdrop.qml` se rearma al cargar imágenes; leer solo su intervalo
no demuestra una animación continua. No se midió su consumo.

`modules/gpu-amd.nix:21` habilita LACT, pero no define sus ajustes. El archivo
efectivo `/etc/lact/config.yaml` es regular y no un enlace al store. Se
inspeccionaron sus metadatos, no sus valores: antes de declararlos hay que
identificar qué controles se usan y cómo conservar las curvas deseadas.

## Consumo y autonomía

Con la capacidad llena reportada y potencia constante, la división
`41,568 Wh / W` da una autonomía teórica de aproximadamente 2,17 h a 19,19 W,
3,48 h a 11,95 W y 3,26 h a 12,76 W. No son pruebas de descarga completa:
no incluyen reserva, variación de carga, curva de batería ni degradación del
medidor. Con 52,5 Wh nominales la misma división no sería una predicción de
autonomía actual. Las mediciones previas de 14,86 a 16,74 W son antecedentes
aportados por el usuario, no observaciones reproducidas en esta sesión.

## Diseño propuesto

### Corrección mínima primero

Evitar las lecturas de sensores de la dedicada en el historial automático.
El indicador puede representar `suspended` mediante el atributo runtime PM y
mostrar la carga y temperatura dedicadas como no disponibles. Es preferible
retirar esas consultas del ciclo a usar un `if runtime_status == active`:
comprobar el estado y luego leer el sensor introduce una carrera, y consultar
repetidamente una GPU activa podría renovar su autosuspend.

Ejemplo conceptual para insertar inmediatamente después de obtener `key` y
antes de leer `gpu_busy_percent` o `temp1_input`; la línea actual que combina
esas operaciones debe separarse. Está sujeto a revisión y pruebas:

```python
if key == "dgpu":
    values["dgpu_temp"] = "—"
    values["dgpu_load"] = "—"
    continue
```

El código existente de la iGPU puede seguir después de esa rama. La vista del
monitor debe usar la misma política; si se requiere telemetría dedicada real,
exponer una acción explícita y avisar que puede prolongar la actividad. El
valor ausente debe quedar como `NULL` en SQLite, no como 0 °C ni 0 %.

Prueba de aceptación: abrir y cerrar el render node, comparar tiempo activo y
suspendido durante varios minutos con servicio y ventana habilitados; repetir
con HDMI conectado y una aplicación PRIME real para verificar la utilidad de
la GPU y el monitor externo. La implementación de ejemplo no fue aplicada ni
validada como parche.

### Arquitectura si se justifica por consumidores reales

Un único proceso de muestreo podría mantener una instantánea en memoria y
publicarla a EWW; el historial sería un consumidor de esa misma muestra. La
ventaja es una sola fuente de datos y menos procesos; el costo es mantener un
protocolo y reconexión. Primero aplicar la corrección mínima y medir el costo
real. Conservar SQLite y su índice actual; considerar escrituras agrupadas o
limpieza menos frecuente solo si se mide un problema. Los eventos de batería,
red o systemd pueden sustituir sondeos donde exista un consumidor concreto.

### Políticas de alimentación y pantalla

Comparar un gestor, no activar varios a la vez. Power Profiles Daemon ofrece
perfiles simples; TLP permite más ajustes por CA/batería, con más superficie de
interacción y validación. El módulo NixOS declara conflicto entre PPD y TLP.
La selección debe comprobar compatibilidad con LACT, la sesión y cargas KVM;
no se ha demostrado ningún conflicto particular con LACT aquí. Para EPP,
comparar `balance_performance`, `balance_power` y, si procede, `dynamic` con
la misma carga y mediciones de latencia, compilación, VM y consumo. No desactivar
boost por defecto: puede reducir potencia instantánea y alargar el trabajo.

La selección 60/144 Hz debe respetar la preferencia y el modo externo, verificar
el resultado efectivo y restaurar 144 Hz al volver a CA o mediante una opción
manual. El ensayo exploratorio no establece un ahorro reproducible. Conservar
el encaminamiento HDMI y PRIME; no deshabilitar el PCI ni imponer una política
que interrumpa una VM o una carga.

Para la batería, consultar primero qué controles expone realmente el firmware.
No se verificó una interfaz de umbral funcional ni el estado de Adaptive Battery
Optimizer. La automatización no debe inventar límites de carga ni escribir un
atributo inexistente. Comprobar la BIOS con el procedimiento de HP y evaluar
una descarga controlada solo cuando sea oportuno.

## Fases, riesgos y reversión

1. Ajustar el recolector y la vista en una rama o parche revisable. Medir con
   y sin interfaz abierta, con GPU en uso y en reposo. Volver al archivo anterior
   y reiniciar el servicio de usuario revierte el cambio; la historia existente
   no requiere migración si sigue admitiendo `NULL`.
2. Corregir el acceso de K3s con grupo restringido y `0640`, comprobando tanto
   acceso de Rolando como denegación de una cuenta ajena. Conservar la opción
   actual hasta verificar el flujo de trabajo y reiniciar K3s en una ventana
   elegida; las credenciales nunca deben copiarse al repositorio.
3. Corregir los bindings de tapa para la interfaz Lua de Hyprland y probar con
   y sin externo, con una vía de recuperación del panel interno. Probar 60/144
   con restauración automática y medición comparable antes de automatizar.
4. Comparar políticas EPP y un único gestor de energía, con pruebas de red,
   audio, Bluetooth, NVMe, KVM, compilación y juegos. Cada opción debe revertir
   explícitamente al valor observado. Mantener la generación anterior de NixOS.
5. En una ventana acordada, ensayar s2idle, reanudación y consumo durante una
   duración conocida; verificar periféricos y GPU después. No se probó un modo
   de sueño profundo que el firmware no anuncia.

## Fuentes y verificaciones pendientes

- [Runtime PM del kernel](https://docs.kernel.org/power/runtime_pm.html).
- [AMD P-State y EPP](https://docs.kernel.org/admin-guide/pm/amd-pstate.html).
- [Código AMDGPU consultado](https://raw.githubusercontent.com/torvalds/linux/master/drivers/gpu/drm/amd/pm/amdgpu_pm.c):
  referencia de la rama principal, no copia verificada del kernel instalado.
- [Módulo NixOS de perfiles](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/hardware/power-profiles-daemon.nix)
  y [módulo TLP](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/hardware/tlp.nix).
  Se evaluó `services.power-profiles-daemon.enable = false` con el flake local;
  el código enlazado es la rama principal y puede cambiar.
- [Kubeconfig de K3s](https://docs.k3s.io/cluster-access) y
  [opciones de grupo y modo](https://docs.k3s.io/cli/server).
- [Hyprland: comandos dinámicos](https://wiki.hypr.land/configuring/core/advanced-configuration/using-hyprctl/)
  y [modos de monitor](https://wiki.hypr.land/0.57.0/configuring/core/monitors/modes/).
- [HP Adaptive Battery Optimizer](https://support.hp.com/pt-pt/document/ish_9908083-9908127-16?fallbackLocale=us-en&validated=true)
  y [especificaciones de la familia HP](https://support.hp.com/pl-pl/document/ish_9926481-9944455-16).
- [AMD identifica 660M para el 7535HS](https://www.amd.com/content/dam/amd/en/documents/partner-hub/ryzen/ryzen-consumer-master-quick-reference-competitive.pdf).

Pendiente: medición reproducible de wakeups, APST y ASPM
por enlace; controles de batería/BIOS, consumo de Wi-Fi/Bluetooth/USB,
wallpaper y animaciones; ensayo completo HDMI, KVM, cargas DevOps y sueño.
También falta una evaluación del impacto de TLP/PPD y firmware específico.
El acceso sin contraseña no ofrecía privilegios generales para ftrace o pruebas
de administración; no se solicitó ni se utilizó la contraseña del usuario.
