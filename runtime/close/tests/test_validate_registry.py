"""validate-registry.ps1 reads the case's own Scope values from the base's rules
(caseValues of .engine-kit/close.json) when -CaseValues is not given; the flag overrides
them. Runs only where PowerShell is present."""

import json
import os
import subprocess
import unittest

from helpers import CLOSE_DIR, Scratch, powershell, write

VALIDATE = os.path.join(os.path.dirname(CLOSE_DIR), 'validate-registry.ps1')


@unittest.skipUnless(powershell(), 'PowerShell is not on PATH: validate-registry.ps1 is not exercised here')
class CaseValuesFromTheBase(Scratch):
    def setUp(self):
        super().setUp()
        self.kb = self.path('kb')
        write(os.path.join(self.kb, 'orders.md'), '# Orders\n\n**Scope**: acme\n\nBody.\n')

    def validate(self, *extra):
        cmd = [powershell(), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', VALIDATE, '-Root', self.kb]
        p = subprocess.run(cmd + list(extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    def close_config(self, data):
        write(os.path.join(self.kb, '.engine-kit', 'close.json'), json.dumps(data))

    def test_without_rules_or_flag_the_case_value_is_unknown(self):
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertIn("unknown Scope value 'acme'", out)

    def test_the_value_comes_from_the_close_configuration(self):
        self.close_config({'caseValues': ['acme']})
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn('case Scope values from .engine-kit/close.json: acme', out)

    def test_the_flag_overrides_the_configuration(self):
        self.close_config({'caseValues': ['acme']})
        code, out = self.validate('-CaseValues', 'other')
        self.assertEqual(code, 1, out)
        self.assertIn("unknown Scope value 'acme'", out)

    def test_an_unreadable_configuration_is_a_usage_error(self):
        write(os.path.join(self.kb, '.engine-kit', 'close.json'), '{"caseValues": ')
        self.assertEqual(self.validate()[0], 2)


if __name__ == '__main__':
    unittest.main()
