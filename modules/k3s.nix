{
  config,
  pkgs,
  lib,
  username,
  ...
}:

# k3s single-node. CLI tools y ruta del kubeconfig en home/user.nix.

{
  users.groups.k3s-admin = { };
  users.users.${username}.extraGroups = [ "k3s-admin" ];

  services.k3s = {
    enable = true;

    role = "server";
    # Solo root y el grupo autorizado pueden leer el kubeconfig administrativo.
    extraFlags = [
      "--write-kubeconfig-mode=640"
      "--write-kubeconfig-group=k3s-admin"
    ];
  };

  # Arranque manual: al boot costaba 30s de CPU (el mayor de todos los servicios) y
  # después idlea a 8% de un core + 934 MiB. Prender con `sudo systemctl start k3s.service`.
  systemd.services.k3s.wantedBy = lib.mkForce [ ];

  # 6443 no expuesto. Para acceso externo: networking.firewall.allowedTCPPorts = [ 6443 ];
}
