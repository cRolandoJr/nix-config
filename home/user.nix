{ username, ... }:

{
  imports = [
    ./shell.nix
    ./desktop.nix
    ./personal-services.nix
    ./packages.nix
    ./environment.nix
  ];

  home.username = username;
  home.homeDirectory = "/home/${username}";
  home.stateVersion = "25.11";

  programs.home-manager.enable = true;
}
