# Plan de organización de Home Manager

**Objetivo:** dividir `home/user.nix` según el diseño aprobado sin cambios
funcionales ni activación del sistema.

**Diseño:** `diseno-home-manager.md` en este directorio.

**Restricciones:** conservar cambios locales, secretos y enlaces existentes;
no eliminar servicios ni paquetes; no activar generaciones ni crear commits.

## Pasos

- [x] Guardar una referencia evaluada del sistema completo y de las opciones de
  Home Manager relevantes, incluyendo los cambios locales actuales.
- [x] Mover los bloques a los cinco módulos aprobados y dejar identidad e
  importaciones en `home/user.nix`.
- [x] Comparar la referencia con la configuración reorganizada: generación,
  paquetes, servicios, temporizadores, variables y archivos.
- [x] Ejecutar formato, análisis estático y construcción sin activación cuando
  los recursos y permisos lo permitan.
- [x] Revisar los servicios y configuraciones contra el uso real; informar
  candidatos de cambio funcional con su evidencia y limitaciones.

## Resultado de la comparación

La primera extracción cambió el orden del contenido de Zsh y de la lista de
paquetes. Las prioridades de orden explícitas restauraron la derivación completa
original. Las dos copias temporales produjeron la misma derivación de sistema.
El flake Git del repositorio produjo también la misma derivación registrada
antes de la reorganización: `s3dqj35j0izp93wg1cr9mxmdcvpk3al5`.

La construcción terminó correctamente sin activar la generación. Se usó
`git add -N` para que Nix vea los cinco archivos nuevos; eso no incorpora su
contenido al índice para un commit. Se preservaron los cambios previos de GPU,
Hyprland y K3s.
