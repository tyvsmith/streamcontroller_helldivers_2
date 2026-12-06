import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('migration', Path(__file__).parents[1] / 'tools/migrate-feature.py')
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


class MigrationTests(unittest.TestCase):
    def test_preserves_settings_and_ordinary_actions_with_backup_and_idempotence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / 'pages/HD2.json'
            page.parent.mkdir()
            old = {'keys': {'0x0': {'states': {'0': {'actions': [
                {'id': migration.UPSTREAM + '::AutomaticStratagem', 'settings': {'slot': 3, 'group': 'HD2'}},
                {'id': migration.UPSTREAM + '::MachineGun', 'settings': {}}]}}}}}
            original = json.dumps(old)
            page.write_text(original)
            source = root / 'settings/plugins' / migration.UPSTREAM / 'settings.json'
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps({'settings': {'automatic_stratagems_enabled': True, 'scan_workers': 2, 'key_delay': .03}}))
            target = root / 'settings/plugins' / migration.COMPANION / 'settings.json'
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps({'settings': {'scan_workers': 4}}))
            self.assertEqual(len(migration.migrate(root)), 2)
            self.assertEqual(page.read_text(), original)
            migration.migrate(root, True)
            actions = json.loads(page.read_text())['keys']['0x0']['states']['0']['actions']
            self.assertEqual(actions[0]['id'], migration.COMPANION + '::AutomaticStratagem')
            self.assertEqual(actions[0]['settings'], {'slot': 3, 'group': 'HD2'})
            self.assertEqual(actions[1]['id'], migration.UPSTREAM + '::MachineGun')
            settings = json.loads(target.read_text())['settings']
            self.assertEqual(settings, {'scan_workers': 4, 'automatic_stratagems_enabled': True})
            backups = list((root / 'companion-migration-backups').glob('*/pages/HD2.json'))
            self.assertEqual(backups[0].read_text(), original)
            self.assertEqual(migration.migrate(root, True), [])

    def test_generated_pages_and_state_follow_remapped_contexts(self):
        from companion.automatic_stratagems.scan_state import ScanStateStore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old_dir = root / migration.UPSTREAM / 'temporary-pages'
            new_dir = root / migration.COMPANION / 'temporary-pages'
            old_dir.mkdir(parents=True)
            old_page = old_dir / 'HD2 Scan one.json'
            old_child = old_dir / 'HD2 Scan two.json'
            regular = root / 'pages/HD2.json'
            regular.parent.mkdir()
            regular.write_text(json.dumps({'keys': {'0x0': {'states': {'0': {'actions': [
                {'id': 'page-switch::ChangePage', 'settings': {'page': str(old_page)}}]}}}}}))
            original_regular = regular.read_bytes()
            marker = {'owner': migration.UPSTREAM, 'version': 4, 'deck': 'deck',
                      'source_page': str(regular), 'group': 'HD2',
                      'source_action': {'input_type': 'keys', 'identifier': '0x0', 'state': 0, 'index': 0}}
            page = {'hd2_temporary_scan': marker, 'keys': {'0x0': {'states': {'0': {'actions': [
                {'id': migration.UPSTREAM + '::AutomaticStratagem', 'settings': {'slot': 1}},
                {'id': migration.UPSTREAM + '::Railgun', 'settings': {}}]}}}}}
            old_page.write_text(json.dumps(page))
            page['hd2_temporary_scan']['source_page'] = str(old_page)
            old_child.write_text(json.dumps(page))
            state_dir = root / migration.UPSTREAM / 'scan-state'
            state_dir.mkdir()
            context = {'deck': 'deck', 'page': str(old_page), 'group': 'HD2'}
            old_state = ScanStateStore(state_dir).path(context)
            old_state.write_text(json.dumps({'context': context, 'slots': {'1': {'id': 'Railgun'}}}))
            originals = {path: path.read_bytes() for path in (old_page, old_child, old_state)}
            planned = migration.migrate(root)
            self.assertEqual(len(planned), 4)
            self.assertFalse(new_dir.exists())
            self.assertFalse((root / 'companion-migration-backups').exists())
            migration.migrate(root, True)
            migrated = json.loads((new_dir / old_page.name).read_text())
            self.assertEqual(migrated['hd2_temporary_scan']['owner'], migration.COMPANION)
            actions = migrated['keys']['0x0']['states']['0']['actions']
            self.assertEqual(actions[0]['id'], migration.COMPANION + '::AutomaticStratagem')
            self.assertEqual(actions[1]['id'], migration.UPSTREAM + '::Railgun')
            child = json.loads((new_dir / old_child.name).read_text())
            self.assertEqual(child['hd2_temporary_scan']['source_page'], str(new_dir / old_page.name))
            context['page'] = str(new_dir / old_page.name)
            new_state = ScanStateStore(root / migration.COMPANION / 'scan-state').path(context)
            self.assertNotEqual(new_state.name, old_state.name)
            self.assertEqual(json.loads(new_state.read_text())['context'], context)
            self.assertEqual(json.loads(new_state.read_text())['slots'], {'1': {'id': 'Railgun'}})
            regular_action = json.loads(regular.read_text())['keys']['0x0']['states']['0']['actions'][0]
            self.assertEqual(regular_action['settings']['page'], str(new_dir / old_page.name))
            backups = list((root / 'companion-migration-backups').glob('*/pages/HD2.json'))
            self.assertEqual(backups[0].read_bytes(), original_regular)
            for path, original in originals.items():
                self.assertEqual(path.read_bytes(), original)
            new_state.write_text(json.dumps({'context': context, 'slots': {}}))
            self.assertEqual(migration.migrate(root, True), [])
            self.assertEqual(json.loads(new_state.read_text())['slots'], {})

    def test_conflicting_generated_destination_aborts_before_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / migration.UPSTREAM / 'temporary-pages/cached.json'
            target = root / migration.COMPANION / 'temporary-pages/cached.json'
            source.parent.mkdir(parents=True)
            target.parent.mkdir(parents=True)
            source.write_text(json.dumps({'hd2_temporary_scan': {
                'owner': migration.UPSTREAM, 'source_page': '/pages/original.json'}}))
            target.write_text(json.dumps({'hd2_temporary_scan': {
                'owner': migration.COMPANION, 'source_page': '/pages/different.json'}}))
            original = target.read_bytes()
            with self.assertRaisesRegex(ValueError, 'belongs to another page'):
                migration.migrate(root, True)
            self.assertEqual(target.read_bytes(), original)
            self.assertFalse((root / 'companion-migration-backups').exists())

    def test_default_pages_remap_with_backup_and_unrelated_settings_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / migration.UPSTREAM / 'temporary-pages/cached.json'
            target = root / migration.COMPANION / 'temporary-pages/cached.json'
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps({'hd2_temporary_scan': {
                'owner': migration.UPSTREAM, 'source_page': '/pages/HD2.json'}}))
            settings = root / 'settings/pages.json'
            settings.parent.mkdir()
            original = {'default-pages': {'deck': str(source), 'other': '/pages/other.json'},
                        'unrelated': {'value': str(source), 'enabled': True}}
            settings.write_text(json.dumps(original))
            original_bytes = settings.read_bytes()
            self.assertIn(settings, migration.migrate(root))
            self.assertEqual(settings.read_bytes(), original_bytes)
            migration.migrate(root, True)
            expected = {**original, 'default-pages': {'deck': str(target), 'other': '/pages/other.json'}}
            self.assertEqual(json.loads(settings.read_text()), expected)
            backups = list((root / 'companion-migration-backups').glob('*/settings/pages.json'))
            self.assertEqual(backups[0].read_bytes(), original_bytes)
            self.assertEqual(migration.migrate(root, True), [])
