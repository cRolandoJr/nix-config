{
  config,
  inputs,
  lib,
  pkgs,
  ...
}:

let
  pedcoBot = inputs.pedco-bot.packages.${pkgs.stdenv.hostPlatform.system}.pedco-bot;
in
{
  imports = [ inputs.sops-nix.homeManagerModules.sops ];

  sops = {
    age.sshKeyPaths = [ "${config.home.homeDirectory}/.ssh/id_ed25519" ];
    secrets = {
      TG_TOKEN.sopsFile = ../secrets/pedco.yaml;
      # AES-256 base64 (32 bytes). NO cambiar sin migrar la DB.
      SECRET_KEY.sopsFile = ../secrets/pedco.yaml;
      MOODLE_TOKEN.sopsFile = ../secrets/pedco.yaml;
    };
    # Los units piden un EnvironmentFile, no secretos sueltos: el template los
    # compone en un archivo que solo existe descifrado en runtime.
    templates."pedco.env".content = ''
      TG_TOKEN=${config.sops.placeholder.TG_TOKEN}
      SECRET_KEY=${config.sops.placeholder.SECRET_KEY}
    '';
  };

  # Bot de Telegram (Pedco): daemon + avisos 8/20h. Binario pineado al store
  # desde inputs.pedco-bot (reemplaza el unit y el nix-profile imperativos).
  systemd.user.services.pedco-bot = {
    Unit = {
      Description = "Pedco Bot (daemon Telegram)";
      # sops-nix.service renderiza el EnvironmentFile: sin este orden, el daemon
      # arranca antes de que exista y falla al bootear.
      Wants = [
        "network-online.target"
        "sops-nix.service"
      ];
      After = [
        "network-online.target"
        "sops-nix.service"
      ];
    };
    Service = {
      Type = "simple";
      WorkingDirectory = "%h/projects/scraper-pedco";
      EnvironmentFile = config.sops.templates."pedco.env".path;
      ExecStart = "${pedcoBot}/bin/pedco-bot";
      Restart = "always";
      RestartSec = "5s";
      NoNewPrivileges = true;
      PrivateTmp = true;
    };
    Install.WantedBy = [ "default.target" ];
  };

  # Oneshot disparado por el timer (sin WantedBy propio): una ronda y sale.
  systemd.user.services.pedco-bot-notify = {
    Unit = {
      Description = "Pedco Bot — ronda de avisos (oneshot)";
      After = [ "sops-nix.service" ];
      # Al despertar, el catch-up corre antes de que haya red; reintentar en vez de perder la ronda.
      StartLimitIntervalSec = "30min";
      StartLimitBurst = 5;
    };
    Service = {
      Type = "oneshot";
      WorkingDirectory = "%h/projects/scraper-pedco";
      EnvironmentFile = config.sops.templates."pedco.env".path;
      ExecStart = "${pedcoBot}/bin/pedco-bot notify";
      Restart = "on-failure";
      RestartSec = "2min";
      NoNewPrivileges = true;
      PrivateTmp = true;
    };
  };

  # Persistent=true: si la laptop estaba apagada/suspendida a las 8/20h, dispara
  # el aviso al volver — el catch-up que al cron interno le faltaba.
  systemd.user.timers.pedco-bot-notify = {
    Unit.Description = "Pedco Bot — avisos 8:00 y 20:00 (con catch-up)";
    Timer = {
      OnCalendar = [
        "*-*-* 08:00:00"
        "*-*-* 20:00:00"
      ];
      Persistent = true;
      RandomizedDelaySec = "30";
    };
    Install.WantedBy = [ "timers.target" ];
  };

  # Ruta Nix — aviso diario por Telegram: 09:00 "hoy te toca" y 20:00 "¿cumpliste el checkpoint?".
  # Lee la fila de hoy en Ruta-Nix/Calendario.md (vault) y usa el mismo bot y token que pedco-bot.
  # Sin fila para hoy, el script sale en silencio. Mismo patrón oneshot + timer que pedco-bot-notify.
  systemd.user.services.ruta-nix-manana = {
    Unit = {
      Description = "Ruta Nix — aviso de la mañana (tarea y checkpoint)";
      After = [ "sops-nix.service" ];
      StartLimitIntervalSec = "30min";
      StartLimitBurst = 5;
    };
    Service = {
      Type = "oneshot";
      EnvironmentFile = config.sops.templates."pedco.env".path;
      Environment = "PATH=${
        lib.makeBinPath [
          pkgs.coreutils
          pkgs.gnugrep
          pkgs.gnused
          pkgs.gawk
          pkgs.curl
        ]
      }";
      ExecStart = ''${pkgs.bash}/bin/bash "%h/Documentos/Obsidian Vault/Ruta-Nix/herramientas/notificar.sh" manana'';
      Restart = "on-failure";
      RestartSec = "2min";
      NoNewPrivileges = true;
      PrivateTmp = true;
    };
  };

  systemd.user.services.ruta-nix-noche = {
    Unit = {
      Description = "Ruta Nix — aviso de la noche (¿checkpoint cumplido?)";
      After = [ "sops-nix.service" ];
      StartLimitIntervalSec = "30min";
      StartLimitBurst = 5;
    };
    Service = {
      Type = "oneshot";
      EnvironmentFile = config.sops.templates."pedco.env".path;
      Environment = "PATH=${
        lib.makeBinPath [
          pkgs.coreutils
          pkgs.gnugrep
          pkgs.gnused
          pkgs.gawk
          pkgs.curl
        ]
      }";
      ExecStart = ''${pkgs.bash}/bin/bash "%h/Documentos/Obsidian Vault/Ruta-Nix/herramientas/notificar.sh" noche'';
      Restart = "on-failure";
      RestartSec = "2min";
      NoNewPrivileges = true;
      PrivateTmp = true;
    };
  };

  systemd.user.timers.ruta-nix-manana = {
    Unit.Description = "Ruta Nix — 09:00 (con catch-up)";
    Timer = {
      OnCalendar = "*-*-* 09:00:00";
      Persistent = true;
      RandomizedDelaySec = "30";
    };
    Install.WantedBy = [ "timers.target" ];
  };

  systemd.user.timers.ruta-nix-noche = {
    Unit.Description = "Ruta Nix — 20:00 (con catch-up)";
    Timer = {
      OnCalendar = "*-*-* 20:00:00";
      Persistent = true;
      RandomizedDelaySec = "30";
    };
    Install.WantedBy = [ "timers.target" ];
  };

}
