# Propuesta para importar desde hosts/victus/default.nix tras revisión.
# UUID del SSD externo WD SN740, Btrfs sin cifrado.
{ _ }:
{
  fileSystems."/mnt/respaldos" = {
    device = "/dev/disk/by-uuid/db8f8c47-d678-4f93-8108-ea8fa6594672";
    fsType = "btrfs";
    options = [
      "noauto"
      "nofail"
      "compress=zstd:3"
    ];
  };
}
