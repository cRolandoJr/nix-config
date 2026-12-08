{
  config,
  inputs,
  pkgs,
  ...
}:

let
  dotfilesDir = "${config.home.homeDirectory}/projects/nix-config/dotfiles";
  hyprcapture = import ../pkgs/hyprcapture {
    inherit pkgs;
    src = inputs.hyprcapture;
  };
  hymission = import ../pkgs/hymission {
    inherit pkgs;
    src = inputs.hymission;
  };
in
{
  home.sessionPath = [ "$HOME/.local/bin" ];

  home.sessionVariables = {
    NIXOS_OZONE_WL = "1";
    ELECTRON_OZONE_PLATFORM_HINT = "wayland";
    MOZ_ENABLE_WAYLAND = "1";
    QT_QPA_PLATFORM = "wayland;xcb";
    QT_WAYLAND_DISABLE_WINDOWDECORATION = "1";
    QT_AUTO_SCREEN_SCALE_FACTOR = "0";
    QT_STYLE_OVERRIDE = "Fusion";
    QT_QPA_PLATFORMTHEME = "qt6ct";
    EDITOR = "nvim";
    VISUAL = "nvim";
    ANDROID_SDK_ROOT = "${config.home.homeDirectory}/Android/Sdk";
    ANDROID_HOME = "${config.home.homeDirectory}/Android/Sdk";
    MOODLE_URL = "https://pedco.uncoma.edu.ar/webservice/rest/server.php";

    NH_ROM = "1"; # nh pipea el build por nix-output-monitor
    KUBECONFIG = "/etc/rancher/k3s/k3s.yaml"; # permisos y grupo en modules/k3s.nix
    GOVERNANCE_USER_HANDLE = "rc"; # sin esto los scripts de gama23 resuelven a roddy
  };

  xdg.configFile = {
    "hypr".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/hypr/.config/hypr";

    "waybar".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/waybar/.config/waybar";

    "eww".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/eww/.config/eww";

    "cliphist".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/cliphist/.config/cliphist";

    "rofi".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/rofi/.config/rofi";

    "fastfetch".source =
      config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/fastfetch/.config/fastfetch";

    "nvim".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/nvim/.config/nvim";

    "quickshell".source =
      config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/quickshell/.config/quickshell";

    "foot".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/foot/.config/foot";

    "mako".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/mako/.config/mako";

    "qt6ct".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/qt6ct/.config/qt6ct";

    "yazi".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/yazi/.config/yazi";

    "opencode".source = config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/opencode/.config/opencode";
  };

  home.file.".config/starship.toml".source =
    config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/starship/.config/starship.toml";

  # markdownlint-cli lee ~/.markdownlintrc (verificado): apaga largo de línea y estilo de tablas.
  home.file.".markdownlintrc".source =
    config.lib.file.mkOutOfStoreSymlink "${dotfilesDir}/markdownlint/.markdownlintrc";

  home.file.".local/lib/hyprland/libhyprcapture.so".source = "${hyprcapture}/lib/libhyprcapture.so";

  home.file.".local/lib/hyprland/libhymission.so".source = "${hymission}/lib/libhymission.so";

  home.file.".local/lib/hyprland/libhyprfocus.so".source =
    "${pkgs.hyprlandPlugins.hyprfocus}/lib/libhyprfocus.so";

  home.file.".local/lib/hyprland/libhyprbars.so".source =
    "${pkgs.hyprlandPlugins.hyprbars}/lib/libhyprbars.so";

  home.file.".local/bin/hymission-search-input".source =
    "${hymission}/libexec/hymission-search-input";

  # El .desktop por defecto de nixpkgs usa `Terminal=true` y `Exec=nvim %F`, lo que
  # hace que launchers/file managers caigan en `xterm` (fondo blanco y fuente fea).
  # Forzamos `foot` explícitamente para que siempre abra con tu tema y fuente.
}
