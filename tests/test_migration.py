"""SENSE interface migration contracts: preserve behavior, fail closed on ambiguity."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from sense_interface.migration import MigrationError, migrate_file, plan_migration

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "interface" / "migration" / "legacy-hud.client.luau"

SOURCE = '''local Players = game:GetService("Players")
local playerGui = Players.LocalPlayer:WaitForChild("PlayerGui")
local gui = Instance.new("ScreenGui")
gui.Name = "SampleUI"
gui.ResetOnSpawn = false
gui.Parent = playerGui
local frame = Instance.new("Frame")
frame.Name = "HudContainer"
frame.Parent = gui
frame.Position = UDim2.fromScale(0.12, 0.22)
frame.Size = UDim2.new(0.4, 0, 0.3, 15)
frame.BackgroundColor3 = Color3.fromRGB(10, 20, 30)
frame.BackgroundTransparency = 0.2
local button = Instance.new("TextButton")
button.Name = "PressMe"
button.Parent = frame
button.Text = "Press"
button.TextColor3 = Color3.new(1,1,1)
button.Visible = true
button.Font = Enum.Font.GothamBold
local corner = Instance.new("UICorner")
corner.CornerRadius = UDim.new(0, 12)
corner.Parent = button
button.Activated:Connect(function()
    button.Text = "Clicked!"
    print("worked")
end)
'''


class MigrationTests(unittest.TestCase):
    def test_preserves_controller_and_embeds_real_gui(self):
        plan = plan_migration(SOURCE)
        self.assertEqual(plan['report']['converted_nodes'], 4)
        self.assertGreater(plan['report']['converted_static_properties'], 4)
        ctrl = plan['controller']
        self.assertIn('local gui = script.Parent', ctrl)
        self.assertIn('local frame = gui:WaitForChild("HudContainer")', ctrl)
        self.assertIn('local button = frame:WaitForChild("PressMe")', ctrl)
        self.assertIn('local corner = button:WaitForChild("corner")', ctrl)
        self.assertIn('button.Activated:Connect(function()', ctrl)
        self.assertIn('button.Text = "Clicked!"', ctrl)
        self.assertIn('button.Font = Enum.Font.GothamBold', ctrl)
        self.assertNotIn('Instance.new("ScreenGui")', ctrl)
        self.assertNotIn('gui.Parent = playerGui', ctrl)
        root = ET.fromstring(plan['xml'])
        self.assertEqual(len(list(root.iter('Item'))), 5)
        gui = next(x for x in root.iter('Item') if x.attrib['class'] == 'ScreenGui')
        self.assertEqual(gui.find("./Properties/string[@name='Name']").text, 'SampleUI')
        frame = next(x for x in gui.iter('Item') if x.attrib['class'] == 'Frame')
        self.assertEqual(frame.find("./Properties/UDim2[@name='Position']/XS").text, '0.12')
        script = next(x for x in gui.iter('Item') if x.attrib['class'] == 'LocalScript')
        self.assertIn('button.Activated', script.find("./Properties/ProtectedString[@name='Source']").text)

    def test_ignores_comments_and_strings(self):
        source = '''-- local fake = Instance.new("Frame")
local phrase = "Instance.new('Frame')"
--[[
local other = Instance.new("TextButton")
]]
''' + SOURCE
        self.assertEqual(plan_migration(source)['report']['converted_nodes'], 4)

    def test_refuses_nested_control_flow(self):
        with self.assertRaisesRegex(MigrationError, 'control flow'):
            plan_migration('for i = 1, 3 do\n local gui = Instance.new("ScreenGui")\nend')

    def test_refuses_dynamic_class(self):
        with self.assertRaisesRegex(MigrationError, 'unsupported or nested'):
            plan_migration(SOURCE.replace('local frame = Instance.new("Frame")',
                                         'local frame = Instance.new(className)'))

    def test_refuses_computed_parent(self):
        with self.assertRaisesRegex(MigrationError, 'nonstatic parent'):
            plan_migration(SOURCE.replace('button.Parent = frame',
                                         'button.Parent = currentTarget'))

    def test_refuses_duplicate_child_names(self):
        source = SOURCE.replace('button.Name = "PressMe"', 'button.Name = "HudContainer"')
        source = source.replace('button.Parent = frame', 'button.Parent = gui')
        with self.assertRaisesRegex(MigrationError, 'duplicate child Names'):
            plan_migration(source)

    def test_runtime_updates_remain(self):
        text = SOURCE.replace('    button.Text = "Clicked!"',
                              '    button.Visible = false\n    button.Text = "Clicked!"')
        self.assertIn('button.Visible = false', plan_migration(text)['controller'])

    def test_cycle_refused(self):
        with self.assertRaisesRegex(MigrationError, 'cycle|not descendants'):
            plan_migration(SOURCE.replace('frame.Parent = gui', 'frame.Parent = button'))

    def test_non_gui_created_objects_not_deleted(self):
        source = SOURCE + 'local sound = Instance.new("Sound")\nsound.Parent = workspace\n'
        self.assertIn('Instance.new("Sound")', plan_migration(source)['controller'])

    def test_dynamic_props_left_for_runtime(self):
        source = SOURCE.replace('button.Font = Enum.Font.GothamBold',
                                'button.Font = Enum.Font.GothamBold\nbutton.TextSize = settings.font')
        result = plan_migration(source)
        self.assertIn('button.TextSize = settings.font', result['controller'])
        self.assertEqual(len(result['report']['runtime_property_fallbacks']), 2)

    def test_repeated_parent_refused(self):
        text = SOURCE.replace('frame.Parent = gui', 'frame.Parent = gui\nframe.Parent = gui')
        with self.assertRaisesRegex(MigrationError, 'multiple Parent'):
            plan_migration(text)

    def test_side_effect_between_builders_refused(self):
        text = SOURCE.replace('local button = Instance.new("TextButton")',
                              'print(frame:GetChildren())\nlocal button = Instance.new("TextButton")')
        with self.assertRaisesRegex(MigrationError, 'executable logic before last'):
            plan_migration(text)

    def test_late_property_updates_not_moved(self):
        text = SOURCE + 'button.Text = "Later"\n'
        self.assertIn('button.Text = "Later"', plan_migration(text)['controller'])

    def test_no_gui_refused(self):
        for source in ('', 'print("hello")', 'local p = Instance.new("Part")'):
            with self.subTest(source=source), self.assertRaises(MigrationError):
                plan_migration(source)

    def test_dry_run_does_not_write_and_no_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            path = base / 'legacy.client.luau'
            path.write_text(SOURCE, encoding='utf-8')
            dest = base / 'migrated'
            dry = migrate_file(str(path), str(dest), dry_run=True)
            self.assertTrue(dry['dry_run'])
            self.assertFalse(dest.exists())
            report = migrate_file(str(path), str(dest))
            self.assertEqual(report['converted_nodes'], 4)
            self.assertEqual(path.read_text(encoding='utf-8'), SOURCE)
            self.assertEqual(json.loads((dest / 'migration-report.json').read_text())['root']['name'],
                             'SampleUI')
            self.assertTrue((dest / 'MigratedGui.rbxmx').exists())
            with self.assertRaisesRegex(MigrationError, 'overwrite'):
                migrate_file(str(path), str(dest))

    def test_real_example_and_cli(self):
        self.assertTrue(SAMPLE.is_file())
        plan = plan_migration(SAMPLE.read_text(encoding='utf-8'))
        self.assertEqual(plan['report']['root']['name'], 'LegacyStudsHUD')
        self.assertIn('studs += 1', plan['controller'])
        with tempfile.TemporaryDirectory() as directory:
            for extra in (['--dry-run'], []):
                argv = [sys.executable, '-m', 'sense_interface', 'migrate',
                        str(SAMPLE), '--out', directory, *extra]
                result = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=25)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)['converted_nodes'], 5)
            self.assertTrue((Path(directory) / 'MigratedGui.rbxmx').exists())


if __name__ == '__main__':
    unittest.main()
