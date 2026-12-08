# Organización de Home Manager

## Objetivo y límites

Hacer navegable `home/user.nix`, manteniendo la configuración evaluada, los
servicios, los paquetes y los cambios locales existentes. No activar la nueva
generación durante esta etapa. Revisar posibles cambios funcionales por separado.

## Alternativas

- Separar por dominios amplios: menos archivos y responsabilidades visibles.
- Separar por aplicación o servicio: más granularidad, pero más archivos e
  importaciones para una configuración personal con un solo usuario.

Se propone la primera alternativa porque conserva la estructura actual sin
introducir opciones ni abstracciones nuevas.

## División propuesta

- `home/user.nix`: identidad, versión de estado e importaciones.
- `home/shell.nix`: Zsh, Git, Delta, Direnv, FZF, Zoxide y Atuin.
- `home/desktop.nix`: apariencia, Firefox, Waybar, Ryogami, monitor y entradas
  de escritorio.
- `home/personal-services.nix`: SOPS, Pedco y los temporizadores de Ruta Nix.
- `home/packages.nix`: lista de paquetes de usuario y paquetes locales.
- `home/environment.nix`: variables de sesión, enlaces a dotfiles y plugins.

Los nombres son una propuesta; los bloques se ubicarán según sus dependencias
reales. Las importaciones de paquetes y los argumentos se resolverán en el
módulo consumidor, sin cambiar versiones ni prioridades de Nix.

## Verificación

Comparar antes y después los resultados relevantes de Home Manager: paquetes,
servicios, timers, variables, archivos administrados y activación. Ejecutar
formateo y validaciones del proyecto, y construir sin activar si corresponde.
Verificar los cambios preexistentes antes y después. Documentar cualquier
diferencia en vez de asumir que es inocua.

La actividad de un servicio no prueba que sea necesario; tampoco su inactividad
prueba que sobre. Los candidatos a eliminación o adición se presentarán con su
uso, impacto y evidencia antes de cambiar funcionalidad.
