# Seguimiento de Home Manager y K3s

## Escrituras del historial

La base real no se modificó. Se crearon bases sintéticas con 4490 filas y se
ejecutaron 120 inserciones, con journal `delete` y `synchronous=FULL`, en tres
repeticiones por estrategia. Los valores son medianas de `write_bytes` del
proceso, no bytes físicos escritos a la NAND ni energía medida.

| Estrategia | Mediana de escrituras | Muestras visibles tras insertar 11 |
| --- | ---: | ---: |
| Una transacción por muestra | 35.704.832 bytes | 11 |
| Una transacción por 3 muestras | 10.358.784 bytes | 9 |
| Una transacción por 12 muestras | 3.002.368 bytes | 0 |

Las muestras sintéticas se ejecutaron seguidas, no cada cinco segundos; el
ensayo sirve para comparar operaciones SQLite, no consumo durante diez minutos
reales. Con el intervalo actual, lotes de tres retrasarían la primera muestra
aproximadamente diez segundos y lotes de doce unos 55 segundos. Un cierre
inesperado podría perder las muestras todavía no confirmadas. El sidebar lee
la última fila confirmada de SQLite, por lo que ese retraso es visible.

No se cambió el recolector ni el esquema. Elegir la frecuencia requiere decidir
entre menor escritura y la frescura de los datos. Datos completos:
`sqlite_benchmark.json` y `sqlite_benchmark3.json`.

## K3s

La propuesta en `modules/k3s.nix` crea el grupo `k3s-admin`, agrega al usuario
configurado y establece las opciones nativas de K3s para grupo y modo `640`.
`home/user.nix` conserva la misma ruta `KUBECONFIG`; solo se actualizó el
comentario. El servicio sigue configurado para arranque manual.

Una prueba de la configuración evaluada falló antes del cambio y pasó después:
comprueba la existencia del grupo, la pertenencia, ambas opciones, la ruta y el
arranque manual. La versión de K3s instalada anuncia ambas opciones. En su
[código fuente de esa versión](https://raw.githubusercontent.com/k3s-io/k3s/v1.36.6%2Bk3s1/pkg/server/server.go),
`writeKubeConfig` aplica el modo y el grupo después de escribir el archivo.

**El cambio todavía no está activado.** En la última comprobación, el archivo
real seguía en `root:root` y modo `644`, y K3s estaba inactivo. La pertenencia
al grupo no se incorpora automáticamente a las sesiones ya abiertas; hay que
renovar la sesión o sus credenciales de grupo. Tras activar la configuración y
arrancar K3s se debe comprobar el modo, grupo y acceso de un usuario autorizado
y uno no autorizado, sin imprimir el kubeconfig.

Se intentó construir el sistema con `nix build --offline --no-link`, limitando
la concurrencia. Se interrumpió al comprobar que pretendía resolver varias
fuentes y podía convertirse en una construcción extensa. `--offline` desactiva
sustitutos binarios y reutiliza información cacheada; no garantiza que un
constructor de salida fija no intente acceder a la red. No se sabe si hubo
descargas efectivas. Se verificó que no quedaron compiladores ni descargadores
activos. El log está en `k3s_nixos_build.log`; no se activó una generación.

Después se construyó la generación completa usando los sustitutos configurados,
sin actualizar el lock ni activarla. El resultado existe y pasó
`nix-store --check-validity`; la salida de construcción está en
`k3s_nixos_build_cache.log`. La generación incluye la configuración completa
del árbol de trabajo, por lo que debe revisarse antes de activarla.

## Paquetes

La evaluación completa de `home.packages` con IFD deshabilitado falló al llegar
a `hyprcapture-source`. Para evitar builds se consultaron las referencias de los
perfiles **ya instalados**, descendiendo al `home-manager-path` interno.

Se observaron 291 referencias directas del perfil de sistema, 130 del perfil de
Home Manager y seis rutas de store idénticas en ambos: Git, Zsh y sus páginas de
manual, `nix-zsh-completions`, `man-db` y `shared-mime-info`. Python en Home y
la lista del sistema sirvieron de controles positivos.

Compartir exactamente una ruta no crea dos copias de ese objeto en el store.
Git está declarado en `modules/base.nix` y Home Manager configura `programs.git`;
Zsh participa en la configuración de sistema y de usuario. No se recomienda
quitar esas declaraciones sin demostrar que se conserva su función. La
comparación no detecta todos los casos de versiones distintas, salidas
indirectas o cambios de la configuración todavía no activados.
