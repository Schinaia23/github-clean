from pathlib import Path
import tempfile
import unittest

from builder.msi import reset_generated_sections, enhance_installer


class MsiTests(unittest.TestCase):
    def test_enhancements_are_repeatable_and_preserve_uninstall_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'Package/Fragments').mkdir(parents=True)
            (root/'Package/Language').mkdir()
            (root/'Package/Includes.wxi').write_text('<?define Product="ExampleClient" ?>')
            (root/'CustomActions').mkdir()
            actions = root/'Package/Fragments/CustomActions.wxs'
            actions.write_text('<CustomAction Id="CreateStartService" Execute="deferred" Return="ignore" />')
            package = root/'Package/Package.wxs'
            package.write_text('<MajorUpgrade Schedule="afterInstallInitialize" AllowSameVersionUpgrades="yes" />')
            cpp = root/'CustomActions/CustomActions.cpp'
            cleanup = 'void RemoveRuntimeGeneratedFiles() { DeleteRuntimeGeneratedFile(folder, broker); }\n'
            cpp.write_text(cleanup + '''UINT __stdcall CreateStartService(__in MSIHANDLE hInstall)
{
    if (svcBinary == NULL) {
        WcaLog(LOGMSG_STANDARD, "Failed to find binary : %ls", svcParams);
        goto LExit;
    }
    TryCreateStartServiceByShell(svcName, svcBinary, szSvcDisplayName);
LExit:
    return WcaFinalize(SUCCEEDED(hr) ? ERROR_SUCCESS : ERROR_INSTALL_FAILURE);
}
void TryStopDeleteServiceByShell(LPWSTR svcName);
''')
            self.assertEqual(enhance_installer(directory,'it-it'),'it-it')
            self.assertIn('Return="check"',actions.read_text())
            self.assertIn('IgnoreLanguage="yes"',package.read_text())
            self.assertTrue(cpp.read_text().startswith(cleanup))
            self.assertIn('ERROR_SERVICE_REQUEST_TIMEOUT',cpp.read_text())
            self.assertIn('hr = E_INVALIDARG',cpp.read_text())
            first = cpp.read_text()
            enhance_installer(directory,'it-it')
            self.assertEqual(cpp.read_text(),first)
            self.assertEqual(package.read_text().count('IgnoreLanguage'),1)
            import xml.etree.ElementTree as ET
            local = ET.parse(root/'Package/Language/Package.it-it.wxl')
            self.assertEqual(local.getroot().get('Culture'),'it-it')
            entries={e.get('Id'):e.get('Value') for e in local.getroot()}
            self.assertEqual(entries['ProductLanguage'],'1040')
            self.assertEqual(entries['SC_Client'],'ExampleClient')
            self.assertNotIn('[ProductName]',entries['SC_Client_Tray'])

    def test_repeated_preprocessing_removes_only_generated_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "Package"
            (root / "Components").mkdir(parents=True)
            includes = root / "Includes.wxi"
            includes.write_text('branding\n<!--$PreVarsStart$-->\nold version\nold version\n<!--$PreVarsEnd$-->\nkeep\n')
            components = root / "Components/RustDesk.wxs"
            components.write_text('custom action\n<!--$AutoComonentStart$-->\nduplicate files\n<!--$AutoComponentEnd$-->\n')
            self.assertEqual(reset_generated_sections(directory), 2)
            self.assertEqual(includes.read_text(), 'branding\n<!--$PreVarsStart$-->\n<!--$PreVarsEnd$-->\nkeep\n')
            self.assertIn('custom action', components.read_text())
            self.assertNotIn('duplicate files', components.read_text())
            self.assertEqual(reset_generated_sections(directory), 0)

    def test_malformed_markers_fail_without_deleting_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "Package"
            root.mkdir()
            path = root / "Includes.wxi"
            path.write_text('<!--$PreVarsStart$-->\nkeep\n')
            with self.assertRaisesRegex(RuntimeError, "markers"):
                reset_generated_sections(directory)
            self.assertIn('keep', path.read_text())
