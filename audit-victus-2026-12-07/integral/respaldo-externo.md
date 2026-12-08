# SSD externo de respaldos Btrfs

## Estado verificado el 7 de diciembre de 2026

- SSD externo WD PC SN740 de 512 GB, identificado por serie antes de escribir.
- Una partición GPT `/dev/sdc1`, Btrfs con etiqueta `RESPALDOS`, UUID
  `db8f8c47-d678-4f93-8108-ea8fa6594672`, sin cifrado.
- Montado en `/mnt/respaldos` con `compress=zstd:3` y raíz accesible sólo por
  el usuario `rolando`.
- Los montajes antiguos de `/dev/sda3`, `/dev/sda4`, `/dev/sdb3` y `/dev/sdb4`
  fueron desmontados normalmente. Esos nombres de dispositivo ya no
  identifican el disco nuevo; usar siempre el UUID.
- `victus-current` contiene `Documentos`, `Clases`, `Descargas`, `Vídeos` y
  `projects` desde `/home/rolando`. La primera copia sumó aproximadamente
  13,1 GB de tamaño lógico en los resúmenes de `rsync`. El espacio físico usado
  que mostró `df` fue de 11 GB. Esos valores miden cosas distintas.
- La instantánea de sólo lectura está en
  `/mnt/respaldos/snapshots/victus-2026-12-07T22-51-51`.
- Se restauró el manifiesto de rescate desde la instantánea a `/tmp` y su
  SHA-256 coincidió con el archivo fuente. No se verificaron por hash todos
  los archivos copiados.

## Por qué esta disposición

El subvolumen `victus-current` es una copia independiente que puede actualizarse
con `rsync`. La instantánea de sólo lectura conserva una versión coherente de
esa copia. **La instantánea del mismo SSD no protege contra la pérdida del SSD**:
la independencia viene de que el respaldo vive en un dispositivo distinto del
NVMe interno. Mantener otra copia fuera del equipo sería una capa adicional.

El módulo [respaldo-externo-propuesto.nix](respaldo-externo-propuesto.nix)
declara el montaje por UUID, manual y sin bloquear el arranque cuando el disco
no está conectado. No está importado ni activado. Esto respeta la decisión de
revisar cambios permanentes antes de aplicarlos.

## Uso manual actual

Antes de desconectar el SSD, salir de cualquier directorio abierto en él y
ejecutar:

```zsh
findmnt -M /mnt/respaldos
sudo umount /mnt/respaldos
```

Tras reconectarlo, mientras el módulo aún no esté activado:

```zsh
lsblk -o PATH,MODEL,SERIAL,FSTYPE,LABEL,UUID,MOUNTPOINTS
sudo mount -t btrfs -o compress=zstd:3 /dev/disk/by-uuid/db8f8c47-d678-4f93-8108-ea8fa6594672 /mnt/respaldos
findmnt -M /mnt/respaldos
```

Para recuperar un archivo sin pisar el original:

```zsh
mkdir -p ~/Documentos/Restaurado-prueba
cp /mnt/respaldos/snapshots/victus-2026-12-07T22-51-51/home/rolando/Documentos/Rescate-disco-anterior/inventario-sha256.json ~/Documentos/Restaurado-prueba/
sha256sum ~/Documentos/Restaurado-prueba/inventario-sha256.json ~/Documentos/Rescate-disco-anterior/inventario-sha256.json
```

## Alcance y pendientes

Esta primera copia no incluye el resto de `~`, el sistema, imágenes de VM fuera
de esas carpetas ni datos residentes en volúmenes de contenedores. Tampoco es
automática: requiere conectar el SSD y ejecutar una actualización controlada.
No se ha fijado aún una política de retención; no borrar instantáneas hasta
decidirla. El SSD está sin cifrar: quien lo posea puede leer los datos.

Antes de implementar una tarea automática conviene elegir explícitamente su
alcance y probar una restauración de archivos grandes y de un proyecto. Un
timer no debería crear un directorio local y escribir allí si el disco falta:
debe comprobar el UUID y el punto de montaje antes de cada copia.
