# Auditoría integral de rendimiento y energía

Fecha: 7 de diciembre de 2026. Esta ampliación conserva el
[informe y las mediciones anteriores](../informe.md) y no repite sus ensayos
de GPU ni su comparación de pantalla. La consulta nueva de Vulkan activó la
GPU como efecto de enumerar dispositivos; se comprobó su retorno a suspensión
y la restauración del recolector.

## Alcance y resultado ejecutivo

El equipo funciona con buen margen de memoria en el instante inspeccionado y
sin evidencia de presión sostenida. La prueba CPU acotada alcanzó un máximo de
76,88 °C, pero no fue una prueba térmica sostenida ni permite descartar
throttling. AMD especifica 95 °C de Tjmax para el 7535HS; nuestro instrumento
abortaba a 85 °C. El usuario ya limpió físicamente la refrigeración: no se
atribuye una causa física a la temperatura observada.

Los hallazgos más accionables siguen siendo el recolector que puede retener
la GPU tras su activación y el kubeconfig K3s de lectura global. Se preparó un
parche aislado para el primero con pruebas que fallan sobre el código actual y
pasan sobre el candidato. También se ejecutó el candidato sobre la GPU real sin
instalarlo. No se aplicó a la sesión ni se probó la ventana EWW o HDMI.

Nix permite hasta 12 trabajos y cada uno puede recibir todos los núcleos
(`cores=0`): hay riesgo de paralelismo anidado, no una demostración de que el
equipo sufra tirones al compilar. La ruta crítica muestra libvirt, pero hay
tres máquinas configuradas y no conviene eliminar su arranque sin estudiar el
autoinicio de redes y dependencias. Podman ya dispone de socket con su servicio
API inactivo: ese diseño ya funciona bajo demanda.

## Evidencia nueva y límites de los instrumentos

El inventario tomó dos instantáneas de `/proc` con 30,38 s entre comienzos y
comparó PID junto con su tiempo de inicio para evitar confundir PID reutilizados.
De 368 procesos observados al final, 366 coincidían con el inicio; solo 70
permitían leer PSS e I/O bajo los permisos disponibles. Los procesos cortos
pueden escapar al muestreo. El CSV contiene `comm`, PID, unidad/cgroup, PSS,
CPU y deltas de I/O y context switches; no contiene argumentos ni entornos.
La CPU expresada en porcentaje de un núcleo no es porcentaje del equipo entero.

Los contadores `write_bytes` se atribuyen a procesos a través de `/proc`; no
son mediciones físicas de NAND, consumo ni escrituras necesariamente realizadas
en el mismo instante. Los cambios de contexto no son wakeups por segundo. La
consulta de descriptores gráficos quedó limitada por permisos en 300 procesos.
No se inspeccionó el contenido de credenciales ni se pidió la contraseña.

En nueve intervalos de un segundo de `vmstat`, excluida la primera fila
acumulada desde el arranque, el promedio fue 6259 interrupciones por segundo,
8942 cambios de contexto por segundo y 95,4 % de CPU global inactiva. Estas
interrupciones no son wakeups atribuibles a procesos; la ventana coincide con
la sesión y la auditoría y no representa todos los escenarios.

### CPU, temperatura y latencia de planificación

Se ejecutaron 12 procesos de cálculo SHA-256, tres fases de 30 s con 15 s entre
ellas. La fase central elevó el `nice` de los trabajadores en 10 puntos; no
tocó el gobernador, boost, voltaje, límites ni firmware. Se registraron las
prioridades efectivas al finalizar. El corte de seguridad comprobaba la
temperatura por segundo; las protecciones normales del hardware siguieron
activas. Cada fase terminó con los 12 trabajadores reportados.

| Fase | Nice efectivo | Millones de operaciones | Temperatura media/máxima | W media/mediana | Latencia p99 |
| --- | ---: | ---: | --- | --- | ---: |
| A1 | -4 | 108,43 | 62,50 / 69,75 °C | 49,97 / 50,51 | 0,47 ms |
| B | 6 | 106,89 | 70,02 / 76,88 °C | 54,85 / 56,58 | 0,12 ms |
| A2 | -4 | 104,39 | 69,76 / 74,75 °C | 51,64 / 53,67 | 0,60 ms |

La latencia es la demora de una sonda Python que intenta despertar cada 10 ms,
no el tiempo entre fotogramas ni la latencia del usuario. Puede recuperar ticks
atrasados, y no se aisló la actividad de la sesión. Las temperaturas iniciales
evolucionaron entre fases. La batería suministra la potencia de todo el equipo;
sus 30 muestras por fase dan p95 aproximados de 67,25, 67,91 y 67,62 W. La
integral aproximada `media × 30 s` es 0,416, 0,457 y 0,430 Wh por fase, no
energía exclusiva de CPU ni energía medida de una tarea real de Nix. No se
puede recomendar `nice`, desactivar boost ni fijar un perfil por estos datos.
La caída de `energy_now` entre la primera y la última muestra de cada fase,
separadas aproximadamente 29,1 s, fue 0,405, 0,439 y 0,404 Wh. Son lecturas
del medidor de batería para el equipo completo, con su cuantización; tampoco
permiten atribuir la diferencia solo a los trabajadores.

La primera tentativa del instrumento falló antes de medir: Python 3.14 utilizó
`forkserver` y el script no protegía el punto de entrada. Se guardó como
`carga_cpu_fallo_inicial.json`, se comprobaron los procesos y se corrigió el
instrumento para usar `fork`. Esa tentativa no se mezcla con las muestras.

### Memoria y presión

- RAM disponible: 25,21 GiB de 30,55 GiB visibles; `Cached` 4,61 GiB. Son
  datos de una instantánea, y caché no es memoria desperdiciada.
- ZRAM: 15,27 GiB de capacidad virtual, `zstd`, prioridad 5; solo unos 1,59 MiB
  sin comprimir estaban ocupados. El contenido comprimido ocupaba 381634 bytes
  y el asignador 1220608 bytes. La relación de datos es 4,39:1; incluyendo la
  asignación es 1,37:1. Con tan poca muestra ninguna permite dimensionar ZRAM.
- `vm.swappiness=180`, `vm.overcommit_memory=1`, `page-cluster=0`; THP y su
  defragmentación en `madvise`; ZSwap deshabilitado. Son estados, no pruebas de
  que los valores sean óptimos. `systemd-oomd` estaba activo.
- PSI de memoria e I/O en esa instantánea mostró medias de 10 s cercanas a 0;
  no se cargaron varias VM ni se forzó presión de memoria. Por tanto no se
  evaluó el comportamiento bajo ese escenario ni se detectó o descartó una fuga.

La definición y significado de los tres tamaños de ZRAM se contrastaron con
la [documentación del kernel](https://docs.kernel.org/admin-guide/blockdev/zram.html).
PSI mide tiempo en espera por recursos, no cuánta memoria aparentemente libre
queda: véase [PSI](https://docs.kernel.org/accounting/psi.html).

### Almacenamiento y sistema de archivos

En el host, `/`, `/home`, `/nix` y `/var/log` estaban montados Btrfs `rw`,
`noatime`, `compress=zstd:3` y `discard=async`, coherentes con
`hosts/victus/disk.nix`. La vista inicial del sandbox los mostraba `ro`: era
el montaje aislado de la herramienta, no el estado del host. El planificador
NVMe activo era `none`; `fstrim.timer` semanal coexistía con discard asíncrono.
No se midió si cambiar alguno mejoraría el uso real.

`df` del host mostró aproximadamente 414,36 GB disponibles en el filesystem;
es espacio físico reportado, no tamaño lógico de datos borrables. Se encontraron
siete enlaces de generaciones de sistema, 229 a 235. `nix-env --list-generations`
no pudo abrir el lock por permisos; el conteo se hizo leyendo los nombres de
los enlaces y no demuestra cuánto espacio libera o comparte cada generación.
No se ejecutó GC ni limpieza.

SMART no se pudo leer: `smartctl -H /dev/nvme0` devolvió `Permission denied`.
Por ello no hay resultado de salud, desgaste ni errores NVMe. `smartd` estaba
activo, pero su presencia no es un resultado SMART. La temperatura de NVMe
registrada después de la prueba era 40,85 °C, una instantánea, no un máximo
durante escritura sostenida. APST y ASPM por enlace siguen sin medirse.

El proceso `victus-monitor` acumuló 1204224 bytes de `write_bytes` en 30,38 s
y 0,46 % de un núcleo, en la muestra. Su cuerpo inserta y borra filas en cada
ciclo de cinco segundos. Esto justifica estudiar el costo, pero no atribuir esa
cifra directamente a desgaste físico. El proceso de Codex también escribió
1081344 bytes y es parte de la propia auditoría. La retención de 24 horas,
índice y tamaño de la base se describen en el informe anterior; no se propone
vaciar ni cambiar SQLite sin una prueba comparativa.

### GPU y escritorio

OpenGL con renderizado directo identificó AMD Radeon 660M y Mesa 26.3.1.
`vainfo --display wayland` identificó el driver Mesa para 660M y perfiles de
decodificación H.264, HEVC, VP9 y AV1. Eso demuestra capacidad anunciada, no
que el navegador o reproductor de una sesión concreta la utilice.
Vulkan enumeró RADV para 660M y Navi 24, además de llvmpipe. Que llvmpipe esté
disponible no demuestra renderizado por software en una aplicación activa.
La [ficha HP del modelo 15-fb2063dx](https://cdn.cs.1worldsync.com/syndication/mediaserverredirect/1341db43162268e04f88c32c9507ef4f/original.pdf)
identifica la dedicada como RX 6550M; Mesa la etiqueta RX 6500M y el widget
`monitor/eww.yuck:9` también muestra RX 6500M. La etiqueta del widget es una
corrección de presentación posible, independiente de los drivers y sin impacto
energético demostrado.

En la consulta había dos ventanas y ninguna reportaba XWayland; el proceso
Xwayland seguía presente. eDP estaba a 144 Hz, VRR desactivado y no había
direct scanout activo en esa escena con ventanas. Son estados puntuales: no se
midieron frame pacing, tearing, juegos, fullscreen ni HDMI conectado.

Hyprland tenía descriptores abiertos de la dedicada y, al mismo tiempo, el
kernel la reportaba suspendida. Un descriptor abierto no demuestra actividad
constante. La búsqueda de descriptores no cubrió todos los procesos por
permisos y no sirve para demostrar ausencia global de otros usuarios.

En el [código AMDGPU de Linux 7.3](https://raw.githubusercontent.com/torvalds/linux/v7.3/drivers/gpu/drm/amd/pm/amdgpu_pm.c),
`gpu_busy_percent` llega a una lectura que obtiene acceso solo si el dispositivo
está activo y luego libera la referencia con autosuspend. Es consistente con el
error observado al leer desde D3cold y con la retención observada al sondear una
GPU activa. Es el fuente upstream 7.3, no una comparación del código exacto de
la derivación 7.3.5 instalada; tampoco aísla el efecto de temperatura y carga.

`dotfiles/hypr/.config/hypr/configs/settings.lua` activa blur, sombras,
animaciones y `no_hardware_cursors=true`; `hyprland.lua` carga cuatro plugins.
La configuración demuestra que están habilitados, no su costo energético ni
que sean la causa de microtirones. No se recomienda quitar los efectos ni
reactivar el cursor hardware sin medir y comprobar por qué se eligió así.

Waybar consulta la temperatura CPU cada 2 s y su módulo DND invoca comandos
cada segundo. EWW declara un sondeo de medios de 500 ms; el cuerpo de
`media-tick.sh` ejecuta más de una consulta `playerctl` cuando hay reproductor,
aunque su comentario describa una sola. No se determinó que ese sondeo esté
activo con el hub cerrado ni su impacto en vatios. Sustituirlo por eventos
solo tiene sentido tras medirlo y conservar sus controles.

## Procesos, servicios y prioridades

Las categorías son funcionales y contextuales: A esencial para el entorno
activo; B servicio continuo justificado; C bajo demanda posible o ya usado;
D opcional según uso; E redundante demostrado; F prescindible demostrado;
G problema confirmado. `Pendiente` significa que no hay base para asignar una
categoría sin conocer el uso. La clasificación completa por proceso no sería
honesta con una muestra de 30 s y PSS inaccesible en muchos procesos.

| Elemento | Categoría | Evidencia y decisión |
| --- | --- | --- |
| Hyprland, D-Bus, NetworkManager | A | Soportan la sesión y la conexión actuales. No detener para ahorrar RAM. |
| PipeWire, WirePlumber, portales | A/B | Audio, captura y permisos del escritorio; uso depende de las aplicaciones. |
| smartd, oomd, UPower | B | Salud, presión y batería; activos. Sin diagnóstico que justifique retirarlos. |
| Podman API | C | `podman.socket` activo y `podman.service` inactivo; activación existente. |
| K3s y Ollama | C | Declarados y detenidos; inicio manual preservado. |
| Libvirt | C, candidato | Servicio y socket activos; tres VM definidas, ninguna corriendo en la consulta. Revisar autostart antes de cambiarlo. |
| LACT | D, pendiente | Activo; puede gestionar GPU o ventiladores. No se leyeron sus ajustes ni se recomienda apagarlo. |
| Bluetooth, KDE Connect, Blueman | D | Funciones disponibles; no hay medición de consumo ni prueba de que no se usen. |
| Ryogami y sus dos procesos Quickshell | D, usados | Uno pinta y otro gestiona selector; no se demostró duplicación. |
| `victus-monitor` | G | Retención de GPU probada; también registra historial y tiene usuario real. |
| Redis en cgroup de aplicación | Pendiente | PSS observado 263,3 MiB; la pertenencia al cgroup no prueba su consumidor ni que sobre. |
| Procesos Electron/ChatGPT/Codex | Pendiente | PSS compartido y aplicación en uso; no inferir fuga ni duplicación solo por varios procesos. |

El inventario de unidades, sockets y timers está en los archivos
`unidades_*.txt`, `archivos_unidad_*.txt`, `sockets_*.txt` y
`timers_sistema.txt`; los timers de usuario figuran en el informe previo.
El autostart no puede limitarse a `/etc/xdg/autostart`: la sesión tiene varios
directorios en `XDG_CONFIG_DIRS`, y systemd registró Blueman y KDE Connect por
sus unidades de autostart. No se han clasificado todos los paths ni demostrado
procesos huérfanos, fugas o servicios sobrantes tras cerrar aplicaciones.

En libvirt, las unidades reales muestran `libvirtd.service` habilitado y
`TriggeredBy=libvirtd.socket`; `libvirt-guests` está habilitado. La
[documentación de libvirt](https://libvirt.org/daemons.html) admite activación
por socket cuando no se necesitan objetos con autostart, y advierte que el
socket administrativo concede privilegios amplios. `onBoot = "ignore"` en
`modules/virtualisation.nix` no demuestra que redes u otros objetos no tengan
autostart. Antes de cambiarlo hay que enumerar esas dependencias y probar VM,
redes, apagado y arranque. No se detuvo ninguna VM ni contenedor.

En USB, la cámara HP y la radio Bluetooth aparecían en `auto/suspended`; el
receptor inalámbrico Logitech estaba en `on/active`. Que el servicio Bluetooth
esté activo no implica que su radio USB esté despierta permanentemente. No se
recomienda forzar autosuspend del receptor sin probar teclado o ratón, latencia
y reanudación. Son estados puntuales, no mediciones por dispositivo en vatios.

## Arranque, NixOS y Home Manager

`systemd-analyze time` reportó 24,497 s totales: firmware 6,604, cargador
3,711, kernel 1,444, initrd 6,872 y userspace 5,863 s. `graphical.target` se
alcanzó a 5,861 s de userspace. La cadena señala `libvirtd.service` con
2,089 s y `NetworkManager.service` con 638 ms. `blame` incluye dispositivos
detectados en paralelo: no se deben sumar esos tiempos ni considerarlos todos
bloqueos. No se midieron el tiempo hasta escritorio utilizable, inicio de apps
ni apagado.

El flake actual pasó `nix flake check --offline --no-build --no-update-lock-file`.
El registro termina en `all checks passed!`, pero `--no-build` solo evalúa y
no ejecuta las comprobaciones ni compila los paquetes. La generación activa
informaba revisión `dirty`, por lo que la evaluación del árbol actual no prueba
una coincidencia byte a byte. No se actualizaron las entradas del lock.

La evaluación separada de `environment.systemPackages` terminó; la de paquetes
Home Manager falló en modo offline después de intentar construir derivaciones
durante la evaluación. La opción `--offline` no impide *import from derivation*:
la suposición inicial de que esa consulta no podía iniciar builds fue errónea.
Se conserva el resultado parcial en `paquetes_nix.json`; no se dispone de una
comparación completa de duplicados. No se activó una generación. El reintento
con construcciones de evaluación deshabilitadas fue interrumpido por el usuario.

Configuración efectiva de Nix observada: `max-jobs=12`, `cores=0`,
`auto-optimise-store=true` y sandbox habilitado. La
[documentación de Nix](https://nix.dev/manual/nix/2.34/advanced-topics/cores-vs-jobs.html)
explica que cada derivación puede intentar usar todos los núcleos y coincidir
con otras; la concurrencia efectiva depende de las derivaciones. Comparar una
compilación representativa con límites temporales de jobs/cores, misma caché y
temperatura, mientras se mide interacción, antes de modificar los valores
declarativos. `nice` de un cliente no necesariamente controla todos los
builders lanzados por el daemon: verificar cgroups y procesos reales.

Las políticas de GC semanal, siete días de retención y snapshots horarios
están declaradas en `modules/base.nix` y `modules/btrbk.nix`. Se observó un
timer de snapshot previsto para las 18:00; no se lo deshabilitó. Los datos no
justifican reducir retención ni borrar generaciones. La compresión Btrfs hace
que tamaños lógicos y espacio físico no sean intercambiables.

## Diseño de perfiles y control de recursos

No hay evidencia de que se necesiten cuatro perfiles persistentes. Propongo
dos políticas de alimentación —portátil y escritorio— y dos *modos de carga*
opcionales, trabajo intensivo y juego, que actúan sobre la tarea concreta. El
modo de trabajo no debe limitar la sesión gráfica ni desactivar KVM o red; el
modo juego puede aprovechar GameMode ya habilitado, sujeto a verificación de
su efecto. Mantener una salida manual y restauración tras desconexión de CA,
cambio de sesión y fallo.

| Mecanismo | Ventaja | Límite para esta máquina |
| --- | --- | --- |
| Kernel y systemd nativos | Menos componentes; EPP `dynamic` está anunciado. | No se verificó su comportamiento real CA/batería ni una integración de pantalla. |
| Power Profiles Daemon | Perfiles simples mediante D-Bus. | No asumir que conmutará automáticamente todas las políticas por alimentación. |
| TLP | Ajustes diferenciados de CPU, radio y dispositivos por CA/batería. | Más controles y posibles interacciones; requiere ensayos de red, GPU y VM. |
| TuneD | Perfiles extensibles y compatibilidad opcional con API PPD. | Más superficie para mantener; no hay beneficio demostrado aquí. |

Usar como máximo un gestor que escriba las mismas políticas. NixOS señala el
conflicto PPD/TLP; los proyectos [TLP](https://linrunner.de/tlp/faq/conflicts.html)
y [TuneD](https://github.com/redhat-performance/tuned) documentan conflictos
entre gestores. LACT debe evaluarse por sus valores reales antes de combinarlo
con una política sobre la misma GPU. La recomendación inicial es no instalar
ninguno hasta medir EPP por carga y resolver la telemetría de la dedicada.

Para dar prioridad al escritorio, cgroups v2 permite pesos relativos: el peso
comparte recursos entre hijos activos del mismo padre, no garantiza latencia
ni afecta necesariamente a procesos que estén en otro árbol. Verificar primero
la ubicación real de builders, VM y sesión; después ensayar una slice para
trabajos opt-in, sin imponer límites sobre todo el daemon. `CPUWeight` e
`IOWeight` tienen significado distinto a un tope duro. Referencias:
[kernel cgroups v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) y
[systemd resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

La selección de GPU debe mantenerse por aplicación, con HDMI funcional.
[Mesa documenta `DRI_PRIME`](https://docs.mesa3d.org/envvars.html) para elegir
dispositivo; falta comprobar un programa real y la pantalla externa. Los 60 Hz
en batería son una preferencia solicitada, pero el ensayo previo no demostró
ahorro. El controlador de pantalla debe observar los eventos de alimentación
y la sesión activa, verificar el modo aplicado y respetar HDMI, tapa y elección
manual; no se ha implementado ese controlador.

## Parche y plan de implantación

`monitor_gpu.patch` modifica solo la recopilación de la GPU dedicada: deja
temperatura y carga como no disponibles y conserva la lectura de la integrada.
Es una concesión funcional explícita: se pierde la telemetría automática de la
dedicada también mientras está en uso. Si se necesita, diseñar una consulta
manual con aviso y medición del impacto. Un simple chequeo previo de
`runtime_status` no elimina la carrera ni la posible prolongación del autosuspend.

La prueba `test_monitor_gpu.py` ejecuta el código real contra un sysfs temporal.
Dos FIFO detectan las lecturas de carga y temperatura dedicadas. Las dos pruebas
fallaron con el código original; un control positivo liberó cada FIFO y ambas
terminaron con los valores esperados; las dos pasaron con `metrics_propuesto.py`.
También se comprobó `patch --dry-run`. La prueba no sustituye una medición real
con HDMI, juegos y la ventana EWW abierta.

Se ejecutó después un A/B/A en hardware con el recolector detenido, invocando
cada cinco segundos el original, el candidato y el original. Se activó la GPU
al comienzo de A1 y otra vez al comienzo de A2; no se modificaron los archivos
activos. En unos 60 s por fase, los contadores registraron:

| Fase | Script | Tiempo activo | Tiempo suspendido | Potencia media |
| --- | --- | ---: | ---: | ---: |
| A1 | original | 60,02 s | 0,00 s | 18,96 W |
| B | candidato | 5,92 s | 54,07 s | 14,18 W |
| A2 | original | 60,02 s | 0,00 s | 19,76 W |

La potencia es de toda la laptop, con carga de sesión no controlada; las
diferencias no son una estimación causal precisa. El servicio se restauró
activo después de esperar la suspensión. `parche_gpu_hardware.csv` contiene
los datos. Este resultado valida la ruta de muestreo en el hardware real, no
la integración completa del servicio ni el comportamiento con HDMI conectado.

1. Revisar el costo funcional del parche y, si se acepta, aplicarlo en una
   rama; probar GPU en reposo, tras activación, con HDMI y con aplicación real.
   Revertir el diff y reiniciar el servicio restaura el comportamiento anterior.
2. Corregir K3s con grupo administrativo y `0640`; validar con usuarios autorizado
   y no autorizado, y comprobar herramientas. Coordinar el reinicio del servicio.
3. Corregir los comandos heredados de tapa para la interfaz Lua y probar un
   procedimiento de recuperación con y sin externo. No aplicar un cambio de
   refresco automático hasta validar los eventos y preferencias de la sesión.
4. Medir compilaciones y VM con carga reproducible, PSI y latencia de escritorio;
   comparar jobs/cores y slices temporales antes de declararlos.
5. Con acceso administrativo y una ventana acordada, comprobar SMART, APST,
   ASPM, sueño/reanudación, consumo de radios y límites de carga compatibles.
   Conservar las generaciones de NixOS necesarias para volver atrás.

## Verificaciones que siguen abiertas

No se ha completado una auditoría exhaustiva de todos los procesos, paths,
perfiles ni paquetes. Faltan wakeups atribuidos, interrupciones por fuente,
frame pacing, throttling y frecuencias efectivas bajo carga prolongada; SMART,
desgaste y errores NVMe; análisis de fugas durante horas; pruebas de memoria con
VM y contenedores; red y radios en A/B; juego, HDMI, PRIME real y suspensión.
`/sys/kernel/tracing/available_events` y su equivalente en debugfs respondieron
`EACCES`. La consulta SMART también fue denegada, y `sudo -n true` indicó que
necesita contraseña. No se intentó eludir esos límites.

No se han medido cambios de configuración EPP/boost ni se ha demostrado ahorro
de TLP, PPD o TuneD; tampoco se han actualizado BIOS, firmware o paquetes. Se
mantuvieron los servicios y funcionalidades existentes. La prueba de pantalla
anterior y los resultados de batería se conservan en el informe inicial.

## Tabla de decisiones

| Problema | Causa | Evidencia | Solución | Beneficio | Riesgo | Prioridad | Validación |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GPU retenida activa | Lecturas periódicas combinadas con autosuspend | A/B/A original/candidato/original en hardware | Parche que omite sensores dedicados | Suspensión tras actividad | Pierde telemetría automática | Alta | Unitario y hardware; faltan EWW y HDMI |
| Kubeconfig público local | Modo `644` y ruta transitable | `stat`, `namei`, contrato K3s | Grupo dedicado y `0640` | Restringe acceso local | Romper herramientas si no se integra | Alta | Diagnóstico confirmado; solución pendiente |
| Tapa usa sintaxis antigua | Configuración Lua con `keyword monitor` | Respuesta `unknown request` | Evaluar regla Lua y probar recuperación | Recuperar flujo de tapa | Pantalla externa/interna | Media | Comando reproducido; flujo físico pendiente |
| Paralelismo Nix potencial | 12 jobs y cores ilimitados por job | Configuración y documentación | Medir límites temporales y cgroups | Posible fluidez | Builds más lentas | Media | Riesgo teórico; sin benchmark real |
| Libvirt en ruta de arranque | Servicio habilitado | Cadena crítica y unidades | Evaluar socket y autostart | Posible menor arranque | Fallo de redes o VM | Media | Posibilidad documentada; no probada |
| Escrituras del recolector | Inserción y limpieza frecuentes | 1,20 MB atribuidos en 30 s | Medir lotes y limpieza menos frecuente | Posible menor I/O | Pérdida de muestras, complejidad | Baja | Medición puntual; ahorro no demostrado |
| Temperatura y CPU | Carga y política variables | Máximo 76,88 °C en 30 s | Ensayo sostenido y carga representativa | Identificar límites reales | Ruido y calentamiento controlado | Pendiente | Sin evidencia de throttling ni de ausencia |
| Consumo de efectos | Blur, sombras y animaciones habilitados | Configuración; sin A/B | Medir antes de modificar | Evitar pérdida visual sin beneficio | Experiencia menos atractiva | Baja | No cuantificado |
