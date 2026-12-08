#!/usr/bin/env python3
"""Comprueba el contrato Nix evaluado, sin iniciar K3s ni leer credenciales."""
import json
import subprocess
import unittest

expression = '''c: {
  groupExists = builtins.hasAttr "k3s-admin" c.users.groups;
  userGroups = c.users.users.rolando.extraGroups;
  flags = c.services.k3s.extraFlags;
  wantedBy = c.systemd.services.k3s.wantedBy;
  kubeconfig = c.home-manager.users.rolando.home.sessionVariables.KUBECONFIG;
}'''

class K3sContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(['nix', '--option', 'allow-import-from-derivation', 'false',
            'eval', '--offline', '--json', '.#nixosConfigurations.victus.config',
            '--apply', expression], capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise RuntimeError(result.stderr)
        cls.config = json.loads(result.stdout)

    def test_kubeconfig_reservado_al_grupo_autorizado(self):
        self.assertTrue(self.config['groupExists'])
        self.assertIn('k3s-admin', self.config['userGroups'])
        self.assertIn('--write-kubeconfig-mode=640', self.config['flags'])
        self.assertIn('--write-kubeconfig-group=k3s-admin', self.config['flags'])
        self.assertNotIn('--write-kubeconfig-mode=644', self.config['flags'])

    def test_conserva_arranque_manual_y_ruta_del_usuario(self):
        self.assertEqual(self.config['wantedBy'], [])
        self.assertEqual(self.config['kubeconfig'], '/etc/rancher/k3s/k3s.yaml')

if __name__ == '__main__':
    unittest.main(verbosity=2)
