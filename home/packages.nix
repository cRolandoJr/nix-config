{
  lib,
  pkgs,
  inputs,
  ryogamiPackage,
  ...
}:

let
  ryogami = ryogamiPackage;
  hyprcapture = import ../pkgs/hyprcapture {
    inherit pkgs;
    src = inputs.hyprcapture;
  };
in
{
  # Conserva el orden previo frente a paquetes agregados por módulos de Home Manager.
  home.packages = lib.mkOrder 1100 (
    with pkgs;
    [
      # Escritorio: sesión Hyprland, notificaciones, portapapeles, terminal, archivos
      # Los plugins van por override y no como paquetes sueltos: rofi solo carga
      # los .so que tiene en su propio wrapper.
      (rofi.override {
        plugins = [
          rofi-calc
        ];
      })
      eww
      mako
      hypridle
      hyprlock
      hyprshutdown
      swayosd
      cliphist
      wl-clipboard
      brightnessctl
      ddcutil
      libnotify
      kdePackages.qt6ct
      foot
      thunar
      yazi

      # Capturas de pantalla y grabación
      hyprcapture
      gpu-screen-recorder
      (tesseract.override {
        enableLanguages = [
          "eng"
          "spa"
        ];
      })

      # Multimedia
      vlc
      mpv
      spotify
      sox
      cava

      # Ocio y comunicación
      telegram-desktop
      discord
      google-chrome

      # Productividad
      obsidian
      chatgpt
      tzdata

      # Dev: editores y git
      neovim
      vscode
      antigravity-ide
      opencode
      gh
      lazygit
      codex

      # Dev: CLI
      bat
      eza
      ripgrep
      fd
      httpie
      poppler-utils
      fastfetch
      nix-output-monitor
      just
      postman

      # Infra: secretos
      sops
      ssh-to-age

      # Infra: k3s single-node (modules/k3s.nix; el servicio arranca a mano)
      kubectl
      k9s
      kubernetes-helm

      # Infra: Android
      android-tools
      scrcpy

      # Fuera de nixpkgs
      (callPackage ../pkgs/boundary-desktop.nix { })
      (callPackage ../pkgs/balena-etcher.nix { })
      ryogami

      # Python + CodeGraphContext
      python3
      pdfcraft

      # CGC requiere python3.12 (excluye tree-sitter en 3.13); lowPrio evita colisión
      # con python3 en nombres genéricos (bin/python3, etc.).
      # WORKAROUND nixpkgs 26-jul-2026: tests/test_inject.py de pipx 1.14.0 no collecta con el
      # pytest actual (parametrize con string); el `disabledTests` de nixpkgs es -k y corre
      # post-collection, así que no alcanza. Retirar cuando `pipx` plano vuelva a buildear.
      (pipx.overridePythonAttrs (o: {
        disabledTestPaths = (o.disabledTestPaths or [ ]) ++ [ "tests/test_inject.py" ];
      }))
      (lib.lowPrio python312)

      # CGC (FalkorDB Lite) hace dlopen de libstdc++.so.6, ausente en rutas FHS de NixOS.
      # Este wrapper inyecta gcc-lib solo al proceso CGC; cgc-nix evita colisión con el binario de pipx.
      (writeShellScriptBin "cgc-nix" ''
        export LD_LIBRARY_PATH="${pkgs.stdenv.cc.cc.lib}/lib''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
        # El cliente habla solo por socket Unix; sin esto redislite abría *:6379 en todas las interfaces.
        export FALKORDB_PORT=0
        exec "$HOME/.local/share/pipx/venvs/codegraphcontext/bin/codegraphcontext" "$@"
      '')

      # Neovim toolchain
      gcc
      gnumake
      tree-sitter
      nodejs

      # LSPs
      go
      gopls
      pyright
      rust-analyzer
      typescript-language-server
      vscode-langservers-extracted
      yaml-language-server
      ansible-language-server
      terraform-ls
      helm-ls
      nixd
      bash-language-server
      lua-language-server

      # Formatters
      stylua
      ruff
      gofumpt
      (lib.lowPrio gotools)
      rustfmt
      prettierd
      shfmt
      terraform

      # Linters
      golangci-lint
      eslint_d
      shellcheck
      markdownlint-cli
      yamllint
      ansible-lint
      hadolint
      tflint
    ]
  );

}
