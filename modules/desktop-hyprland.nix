{
  config,
  pkgs,
  lib,
  ...
}:

let
  # El copo ocupa el espacio a la izquierda del formulario de Astronaut.
  sddmWallpaper =
    pkgs.runCommand "sddm-wallpaper-nixos.png"
      {
        nativeBuildInputs = [ pkgs.imagemagick ];
      }
      ''
        magick -size 1920x1080 gradient:'#11151c-#090b10' \
          "${../dotfiles/fastfetch/.config/fastfetch/logos/nixos-graphite.png}" \
          -gravity center -geometry -400+0 -composite "$out"
      '';

  # Definido una vez, referenciado en extraPackages Y systemPackages.
  # Sin la entry en systemPackages el theme no queda visible para SDDM (cae a Maui).
  sddmAstronaut =
    (pkgs.sddm-astronaut.override {
      embeddedTheme = "astronaut";
      themeConfig = {
        Background = "${sddmWallpaper}";
        FormPosition = "right";
        HeaderText = ""; # el wallpaper ya incluye el logo; texto aquí lo duplicaría
        AccentColor = "#93A8C4";
        TimeTextColor = "#E1E8F3";
        DateTextColor = "#A4B6CE";
        DimBackground = "0.0";
        FullBlur = "";
        PartialBlur = "false";
        CropBackground = "true";
      };
    }).overrideAttrs
      (previous: {
        postInstall = (previous.postInstall or "") + ''
          substituteInPlace "$out/share/sddm/themes/sddm-astronaut-theme/Main.qml" \
            --replace-fail 'anchors.right: config.FormPosition == "right" ? parent.right : undefined' \
            'anchors.right: config.FormPosition == "right" ? parent.right : undefined
                anchors.rightMargin: config.FormPosition == "right" ? parent.width * 0.14 : 0'
        '';
      });
in
{
  # No modificar los .desktop generados: unificar "Hyprland" y "Hyprland (uwsm-managed)"
  # rompe la inicialización de UWSM (sale RC 0 pero el compositor nunca arranca).
  programs.hyprland = {
    enable = true;
    withUWSM = true;
  };

  services.xserver.enable = true; # solo para SDDM greeter; sesión Hyprland es Wayland

  services.displayManager.sddm = {
    enable = true;
    wayland.enable = false;
    theme = "sddm-astronaut-theme";
    extraPackages = [
      sddmAstronaut
      pkgs.kdePackages.qtmultimedia
    ];
    settings.General.InputMethod = ""; # deshabilita qtvirtualkeyboard (cubre la pantalla por default)
  };

  services.xserver.xkb = {
    layout = "us";
    variant = "";
  };

  # Sin config.hyprland explícito, Electron/Chrome usan el picker GTK.
  xdg.portal = {
    enable = true;
    config.hyprland = {
      default = [
        "hyprland"
        "gtk"
      ];
      "org.freedesktop.impl.portal.ScreenCast" = [ "hyprland" ];
      "org.freedesktop.impl.portal.Screenshot" = [ "hyprland" ];
    };
    extraPortals = with pkgs; [
      xdg-desktop-portal-hyprland
      xdg-desktop-portal-gtk
    ];
  };

  # xdph es Type=dbus sin WantedBy: si nadie activa su bus name, el picker de
  # captura nunca aparece. Forzar WantedBy lo levanta junto con la sesión.
  systemd.user.services.xdg-desktop-portal-hyprland.wantedBy = [ "graphical-session.target" ];

  # Sin Flatpak ni AppImages el document portal no tiene consumidor, y sin
  # fusermount3 falla al montar /run/user/1000/doc (unit en failed permanente).
  # enable=false = mask (symlink a /dev/null). Revertir si algún día una app
  # sandboxeada no puede abrir/guardar archivos.
  systemd.user.units."xdg-document-portal.service".enable = false;

  security.polkit.enable = true;

  # Secret Service (org.freedesktop.secrets) + desbloqueo automático al iniciar sesión en SDDM.
  # gcr-ssh-agent se deshabilita para no chocar con programs.ssh.startAgent en base.nix.
  services.gnome.gnome-keyring.enable = true;
  services.gnome.gcr-ssh-agent.enable = false;
  security.pam.services.sddm.enableGnomeKeyring = true;

  systemd.packages = [ pkgs.hyprpolkitagent ];
  systemd.user.services.hyprpolkitagent.wantedBy = [ "graphical-session.target" ];

  environment.systemPackages = with pkgs; [
    hyprpolkitagent
    baobab
    kdePackages.kdeconnect-kde

    sddmAstronaut # también en sddm.extraPackages (ver let)
  ];

  systemd.user.services.notify-layout = {
    description = "Hyprland keyboard layout change notifier";
    wantedBy = [ "graphical-session.target" ];
    after = [ "graphical-session.target" ];
    partOf = [ "graphical-session.target" ];
    path = with pkgs; [
      bash
      nmap
      libnotify
    ];
    serviceConfig = {
      Type = "simple";
      ExecStart = "%h/.config/hypr/scripts/notify-layout.sh"; # %h = $HOME (specifier systemd)
      Restart = "on-failure";
      RestartSec = 5;
    };
    # El rate-limit va en [Unit], no en [Service]: ahí systemd lo ignora en
    # silencio y queda el default de 10s, que con RestartSec=5 nunca se alcanza.
    unitConfig = {
      StartLimitBurst = 5;
      StartLimitIntervalSec = 60;
    };
  };

  networking.firewall = {
    # KDEConnect
    allowedTCPPortRanges = [
      {
        from = 1714;
        to = 1764;
      }
    ];
    allowedUDPPortRanges = [
      {
        from = 1714;
        to = 1764;
      }
    ];
  };
}
