{
  config,
  lib,
  pkgs,
  ryogamiPackage,
  ...
}:

let
  dotfilesDir = "${config.home.homeDirectory}/projects/nix-config/dotfiles";
  ryogami = ryogamiPackage;
in
{
  programs.firefox = {
    enable = true;
    configPath = ".mozilla/firefox";
  };

  home.pointerCursor = {
    package = pkgs.bibata-cursors;
    name = "Bibata-Modern-Classic";
    size = 24;
    gtk.enable = true;
    x11.enable = true;
    hyprcursor.enable = true;
    enable = true;
  };

  # hyprsunset.conf vive en dotfiles/hypr/ (HM no puede escribir dentro del mkOutOfStoreSymlink).
  services.hyprsunset.enable = true;

  # Notifica a mako los eventos de batería de upower (low/critical/carga).
  services.poweralertd.enable = true;

  # Servicio en vez de exec_cmd del autostart: waybar 0.15.0 crashea al perder el
  # audio y con exec_cmd nadie lo relevanta (14 coredumps entre el 15 y el 28-jul).
  # settings/style quedan vacíos a propósito: así el módulo NO escribe el config y
  # sigue mandando el symlink a dotfiles.
  programs.waybar = {
    enable = true;
    systemd.enable = true;
  };

  # El reloj de waybar no toma la zona de /etc/localtime; el TZ va explícito.
  systemd.user.services.waybar.Service.Environment = [
    "TZ=America/Argentina/Buenos_Aires"
  ];

  # Como unidad y no como exec_cmd del autostart: ese handler corre solo en
  # `hyprland.start`, y tras un rebuild sin reiniciar sesion los binds fallaban
  # en silencio contra un daemon inexistente.
  systemd.user.services.ryogami = {
    Unit = {
      Description = "Ryogami — daemon de wallpaper";
      PartOf = [ "graphical-session.target" ];
      After = [ "graphical-session.target" ];
    };
    Service = {
      Type = "simple";
      ExecStart = "${ryogami}/bin/ryogami daemon";
      Restart = "on-failure";
      RestartSec = "5s";
    };
    Install.WantedBy = [ "graphical-session.target" ];
  };

  # El orden contra el daemon evita el parpadeo inicial (la superficie
  # reintenta sola, pero arranca en vano hasta que el socket existe).
  systemd.user.services.ryogami-surface = {
    Unit = {
      Description = "Ryogami — superficie que pinta el wallpaper";
      Requires = [ "ryogami.service" ];
      After = [
        "ryogami.service"
        "graphical-session.target"
      ];
      PartOf = [ "graphical-session.target" ];
    };
    Service = {
      Type = "simple";
      ExecStart = "${ryogami}/bin/ryogami-surface";
      Restart = "on-failure";
      RestartSec = "5s";
    };
    Install.WantedBy = [ "graphical-session.target" ];
  };

  # El historial sigue tomando muestras aunque la ventana esté cerrada.
  systemd.user.services.victus-monitor = {
    Unit = {
      Description = "Monitor del sistema — historial local";
      PartOf = [ "graphical-session.target" ];
      After = [ "graphical-session.target" ];
    };
    Service = {
      ExecStart = "${pkgs.python3}/bin/python3 ${dotfilesDir}/eww/.config/eww/monitor/collector.py";
      Restart = "on-failure";
      RestartSec = "5s";
      Environment = "PATH=${lib.makeBinPath [ pkgs.systemd ]}";
    };
    Install.WantedBy = [ "graphical-session.target" ];
  };

  dconf.settings."org/gnome/desktop/wm/preferences".button-layout = "appmenu:";

  gtk = {
    enable = true;
    font = {
      name = "Noto Sans";
      size = 10;
    };
    iconTheme = {
      name = "Papirus-Dark";
      package = pkgs.papirus-icon-theme;
    };
    gtk3.extraConfig = {
      gtk-application-prefer-dark-theme = true;
      gtk-decoration-layout = "appmenu:";
    };
    gtk4.extraConfig = {
      gtk-application-prefer-dark-theme = true;
      gtk-decoration-layout = "appmenu:";
    };
  };

  xdg.desktopEntries.nvim = {
    name = "Neovim";
    genericName = "Text Editor";
    comment = "Edit text files";
    exec = "foot -e nvim %F";
    icon = "nvim";
    terminal = false;
    type = "Application";
    categories = [
      "Utility"
      "TextEditor"
      "Development"
    ];
    mimeType = [
      "text/english"
      "text/plain"
      "text/x-makefile"
      "text/x-c++hdr"
      "text/x-c++src"
      "text/x-chdr"
      "text/x-csrc"
      "text/x-java"
      "text/x-moc"
      "text/x-pascal"
      "text/x-tcl"
      "text/x-tex"
      "application/x-shellscript"
      "text/x-c"
      "text/x-c++"
    ];
  };

  xdg.desktopEntries."org.telegram.desktop" = {
    name = "Telegram";
    comment = "New era of messaging";
    icon = "org.telegram.desktop";
    exec = "Telegram -- %U";
    terminal = false;
    type = "Application";
    categories = [
      "Chat"
      "Network"
      "InstantMessaging"
      "Qt"
    ];
    mimeType = [
      "x-scheme-handler/tg"
      "x-scheme-handler/tonsite"
    ];
    startupNotify = true;
    settings = {
      TryExec = "Telegram";
      DBusActivatable = "false";
      StartupWMClass = "TelegramDesktop";
      SingleMainWindow = "true";
      Keywords = "tg;chat;im;messaging;messenger;sms;tdesktop;";
    };
    actions.quit = {
      name = "Quit Telegram";
      exec = "Telegram -quit";
      icon = "application-exit";
    };
  };
  # ─────────────────────────────────────────────────────────────────────
  # El daemon y el selector leen archivos distintos, y escribir en el que no es
  # no da error: da silencio. Se tocan solo las claves estructurales y quedan
  # escribibles, porque el selector guarda ahi sus favoritos; la contrapartida es
  # que editarlas a mano no sobrevive al proximo rebuild. La logica va en un
  # script porque con $DRY_RUN_CMD las redirecciones se ejecutan igual.
  home.activation.ryogamiConfig = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    $DRY_RUN_CMD ${pkgs.writeShellScript "ryogami-config" ''
      set -eu
      daemon_cfg="$HOME/.config/ryoku/ryogami.json"
      picker_cfg="$HOME/.config/ryogami-wall/config.json"

      mkdir -p "$HOME/.config/ryoku" "$HOME/.config/ryogami-wall" "$HOME/Wallpapers"
      [ -f "$daemon_cfg" ] || echo '{}' > "$daemon_cfg"
      [ -f "$picker_cfg" ] || echo '{}' > "$picker_cfg"

      # El daemon NO expande `~`: con "~/Wallpapers" devuelve cero wallpapers y
      # no avisa. Por eso la ruta se interpola absoluta desde Nix.
      ${pkgs.jq}/bin/jq '.paths.wallpaper = "${config.home.homeDirectory}/Wallpapers"
        | .features.matugen = false
        | .features.steam = false' "$daemon_cfg" > "$daemon_cfg.new"
      mv "$daemon_cfg.new" "$daemon_cfg"

      # matugen en false a proposito: sus plantillas escriben temas en
      # ~/.config/{kitty,yazi,qt6ct}. Hoy no rompe nada porque home-manager deja
      # esas rutas de solo lectura, pero no conviene depender de eso.
      ${pkgs.jq}/bin/jq '.paths.wallpaper = "${config.home.homeDirectory}/Wallpapers"
        | .features.matugen = false
        | .features.steam = false
        | .transition = {enabled: true, shader: "random", durationMs: 600}' \
        "$picker_cfg" > "$picker_cfg.new"
      mv "$picker_cfg.new" "$picker_cfg"
    ''}
  '';
}
