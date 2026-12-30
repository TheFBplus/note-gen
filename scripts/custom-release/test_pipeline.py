"""运行 python3 scripts/custom-release/test_pipeline.py；Git 测试全程使用临时本地仓库。"""
import argparse
import base64
import importlib.util
import io
import json
import os
import re
from pathlib import Path
import struct
import tempfile
import tarfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('pipeline', Path(__file__).with_name('pipeline.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class PipelineTests(unittest.TestCase):
    def test_macos_keeps_app_for_architecture_check_and_collects_only_dmg(self):
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/custom-dev-build.yml').read_text()
        self.assertIn('runner: macos-15-intel\n            target: aarch64-apple-darwin\n            platform: macos-arm64', workflow)
        self.assertIn('--target \"$BUILD_TARGET\"', workflow)
        macos = workflow.split('target: aarch64-apple-darwin', 1)[1].split('runs-on:', 1)[0]
        bundles = re.search(r'bundle:\s*([^\n]+)', macos).group(1).split(',')
        self.assertEqual(set(bundles), {'app', 'dmg'})
        target = self.root / 'source/src-tauri/target/aarch64-apple-darwin/release/bundle'
        app = target / 'macos/NoteGen.app'
        app.mkdir(parents=True)
        executable = app / 'Contents/MacOS/note-gen'
        executable.parent.mkdir(parents=True)
        executable.write_bytes(b'fixture-executable')
        executable.chmod(0o755)
        (app / 'current-binary').symlink_to('Contents/MacOS/note-gen')
        dmg = target / 'dmg/NoteGen.dmg'
        dmg.parent.mkdir()
        dmg.write_bytes(b'fixture-dmg')
        p.save(self.root / 'metadata.json', {'version': '0.39.1-custom.42'})
        with patch.object(p, 'run') as command, patch.object(p, 'verify_macos_dmg') as verify:
            command.return_value.stdout = 'arm64\n'
            p.collect(self.args(platform='macos-arm64'))
            self.assertEqual([c.args for c in command.call_args_list], [
                ('lipo', '-archs', str(app / 'Contents/MacOS/note-gen')),
                ('lipo', '-archs', str(app / 'Contents/Resources/resources/ocr/notegen-ocr-vision')),
            ])
        verify.assert_called_once_with(app, dmg)
        packages = list((self.root / 'packages').iterdir())
        self.assertEqual({f.suffix for f in packages}, {'.dmg', '.gz'})
        self.assertEqual(next(f for f in packages if f.suffix == '.dmg').read_bytes(), b'fixture-dmg')
        with tarfile.open(next(f for f in packages if f.suffix == '.gz')) as archive:
            self.assertIn('NoteGen.app', archive.getnames())
            self.assertEqual(archive.getmember('NoteGen.app/Contents/MacOS/note-gen').mode, 0o755)
            self.assertTrue(archive.getmember('NoteGen.app/current-binary').issym())

    def test_macos_wrong_architecture_does_not_collect_installer(self):
        app = self.root / 'source/src-tauri/target/aarch64-apple-darwin/release/bundle/macos/NoteGen.app'
        app.mkdir(parents=True)
        p.save(self.root / 'metadata.json', {'version': '0.39.1-custom.42'})
        with patch.object(p, 'run') as command:
            command.return_value.stdout = 'x86_64\n'
            with self.assertRaisesRegex(p.PipelineError, 'Expected arm64 Mach-O'):
                p.collect(self.args(platform='macos-arm64'))
        self.assertEqual(list((self.root / 'packages').iterdir()), [])

    def test_macos_intel_ocr_helper_is_rejected_even_with_arm64_main(self):
        app = self.root / 'source/src-tauri/target/aarch64-apple-darwin/release/bundle/macos/NoteGen.app'
        app.mkdir(parents=True)
        p.save(self.root / 'metadata.json', {'version': '0.39.1-custom.42'})
        def architecture(*args):
            return argparse.Namespace(stdout='x86_64\n' if args[-1].endswith('notegen-ocr-vision') else 'arm64\n')
        with patch.object(p, 'run', side_effect=architecture):
            with self.assertRaisesRegex(p.PipelineError, 'Expected arm64 Mach-O:.*notegen-ocr-vision'):
                p.collect(self.args(platform='macos-arm64'))
        self.assertEqual(list((self.root / 'packages').iterdir()), [])

    def test_macos_signature_or_image_mismatch_stops_collection(self):
        app = self.root / 'NoteGen.app'
        app.mkdir()
        for failure in ['signature', 'mismatch']:
            calls = []
            def command(*args):
                calls.append(args)
                if args[0] == 'hdiutil' and args[1] == 'attach':
                    (Path(args[-1]) / 'NoteGen.app').mkdir()
                if (failure == 'signature' and args[0] == 'codesign') or (failure == 'mismatch' and args[0] == 'diff'):
                    raise p.PipelineError(failure)
            with patch.object(p, 'run', side_effect=command):
                with self.assertRaisesRegex(p.PipelineError, failure):
                    p.verify_macos_dmg(app, self.root / 'test.dmg')
            if failure == 'mismatch':
                self.assertEqual(calls[-1][:2], ('hdiutil', 'detach'))
            else:
                self.assertEqual(len(calls), 1)

    def test_release_secrets_are_only_used_after_all_builds_and_approval(self):
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/custom-dev-build.yml').read_text()
        before, signing = workflow.split('  sign-packages:', 1)
        signing, after = signing.split('  republish-server:', 1)
        after = after.split('  report:', 1)[1]
        self.assertNotIn('secrets.', before)
        self.assertNotIn('secrets.', after)
        self.assertIn('environment: custom-release', signing)
        self.assertIn('needs: [prepare, desktop, android]', signing)
        self.assertNotIn('ref: ${{ needs.prepare.outputs.candidate_sha }}', signing)
        self.assertNotIn('custom-build-setup', signing)
        self.assertIn("github.ref == 'refs/heads/codex/html-embed'", before)

    def test_release_environment_fails_closed_on_missing_or_weakened_rules(self):
        environment = {'can_admins_bypass': False, 'protection_rules': [
            {'type': 'required_reviewers', 'prevent_self_review': False, 'reviewers': [{'reviewer': {'login': 'TheFBplus'}}]}],
            'deployment_branch_policy': {'protected_branches': False, 'custom_branch_policies': True}}
        branches = {'branch_policies': [{'name': 'codex/html-embed', 'type': 'branch'}]}
        with patch.object(p, 'api', side_effect=[environment, branches]):
            p.check_release_environment(self.args())
        for weakened in [None, {}, dict(environment, can_admins_bypass=True), dict(environment, protection_rules=[])]:
            with patch.object(p, 'api', return_value=weakened):
                with self.assertRaises(p.PipelineError): p.check_release_environment(self.args())
        for policies in [[], [{'name': '*', 'type': 'branch'}], [{'name': 'codex/html-embed', 'type': 'tag'}]]:
            with patch.object(p, 'api', side_effect=[environment, {'branch_policies': policies}]):
                with self.assertRaises(p.PipelineError): p.check_release_environment(self.args())

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.env = patch.dict(os.environ, {
            'GH_TOKEN': 'dummy-test-token', 'GITHUB_REPOSITORY': 'Example/fork',
            'GITHUB_RUN_NUMBER': '42', 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1',
            'GITHUB_OUTPUT': str(self.root / 'output'), 'RUNNER_TEMP': str(self.root),
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temporary.cleanup()

    def args(self, **values):
        return argparse.Namespace(root=str(self.root / 'source'), metadata=str(self.root / 'metadata.json'),
                                  branch='codex/html-embed', force=False, destination=str(self.root / 'packages'), **values)

    def commit(self, directory, name, content):
        file = directory / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
        p.run('git', 'add', name, cwd=directory)
        p.run('git', 'commit', '-m', name, cwd=directory)

    def repositories(self, conflict=False):
        upstream = self.root / 'upstream'
        upstream.mkdir()
        p.run('git', 'init', '-b', 'dev', cwd=upstream)
        for key, value in [('user.email', 'test@example.invalid'), ('user.name', 'Test')]:
            p.run('git', 'config', key, value, cwd=upstream)
        self.commit(upstream, 'src-tauri/tauri.conf.json', json.dumps({'version': '0.39.1'}))
        self.commit(upstream, 'shared.txt', 'base\n')
        source = self.root / 'source'
        p.run('git', 'clone', str(upstream), str(source))
        for key, value in [('user.email', 'test@example.invalid'), ('user.name', 'Test')]:
            p.run('git', 'config', key, value, cwd=source)
        p.run('git', 'checkout', '-b', 'codex/html-embed', cwd=source)
        self.commit(source, 'shared.txt' if conflict else 'extension.txt', 'custom\n')
        self.commit(upstream, 'shared.txt' if conflict else 'upstream.txt', 'upstream\n')
        remote = self.root / 'fork.git'
        p.run('git', 'init', '--bare', str(remote))
        p.run('git', 'config', f'url.{upstream.as_uri()}.insteadOf', 'https://github.com/codexu/note-gen.git', cwd=source)
        p.run('git', 'config', f'url.{remote.as_uri()}.insteadOf', 'https://github.com/Example/fork.git', cwd=source)
        return source, upstream, remote

    def test_clean_merge_keeps_both_sides_and_does_not_advance_custom_branch_remotely(self):
        source, upstream, remote = self.repositories()
        base = p.run('git', 'rev-parse', 'HEAD', cwd=source).stdout.strip()
        with patch.object(p, 'api', return_value=None):
            p.prepare(self.args())
        data = p.load(self.root / 'metadata.json')
        self.assertEqual(data['custom_sha'], base)
        self.assertEqual(data['upstream_sha'], p.run('git', 'rev-parse', 'HEAD', cwd=upstream).stdout.strip())
        self.assertEqual((source / 'extension.txt').read_text(), 'custom\n')
        self.assertEqual((source / 'upstream.txt').read_text(), 'upstream\n')
        refs = p.run('git', 'for-each-ref', '--format=%(refname)', cwd=remote).stdout.splitlines()
        self.assertEqual(refs, ['refs/heads/codex/ci-build-123-1'])
        self.assertIn('changed=true', (self.root / 'output').read_text())

    def test_conflict_reports_paths_aborts_merge_and_never_pushes(self):
        source, _, remote = self.repositories(conflict=True)
        before = p.run('git', 'rev-parse', 'HEAD', cwd=source).stdout
        with patch.object(p, 'api', return_value=None), self.assertRaises(p.PipelineError):
            p.prepare(self.args())
        self.assertEqual(p.load(self.root / 'metadata.json')['conflicts'], ['shared.txt'])
        self.assertEqual(p.run('git', 'rev-parse', 'HEAD', cwd=source).stdout, before)
        self.assertEqual(p.run('git', 'status', '--porcelain', cwd=source).stdout, '')
        self.assertEqual(p.run('git', 'for-each-ref', cwd=remote).stdout, '')

    def test_published_pair_skips_but_a_draft_does_not(self):
        source, _, _ = self.repositories()
        with patch.object(p, 'api', return_value={'draft': False}):
            p.prepare(self.args())
        self.assertNotIn('changed=true', (self.root / 'output').read_text())
        with patch.object(p, 'api', return_value={'draft': True}):
            p.prepare(self.args())
        self.assertTrue((source / 'upstream.txt').is_file())

    def test_configuration_is_an_overlay_bound_to_candidate_sha(self):
        source, _, _ = self.repositories()
        sha = p.run('git', 'rev-parse', 'HEAD', cwd=source).stdout.strip()
        original = (source / 'src-tauri/tauri.conf.json').read_bytes()
        metadata = {'candidate_sha': sha, 'version': '0.39.1-custom.42', 'android_version_code': 1000000042, 'run_number': 42}
        p.save(self.root / 'metadata.json', metadata)
        p.configure(self.args())
        overlay = p.load(source / 'src-tauri/tauri.custom-ci.json')
        self.assertFalse(overlay['bundle']['createUpdaterArtifacts'])
        self.assertEqual(overlay['bundle']['macOS']['signingIdentity'], '-')
        self.assertEqual(overlay['plugins']['updater']['endpoints'], ['https://files.cheapface.top/notegen-updates/latest.json', 'https://raw.githubusercontent.com/TheFBplus/note-gen/refs/heads/codex/custom-update-channel/latest.json'])
        self.assertEqual(overlay['plugins']['updater']['pubkey'], Path(p.__file__).with_name('updater-public-key.txt').read_text().strip())
        self.assertEqual(overlay['bundle']['android']['versionCode'], 1000000042)
        self.assertEqual((source / 'src-tauri/tauri.conf.json').read_bytes(), original)
        metadata['candidate_sha'] = 'wrong'
        p.save(self.root / 'metadata.json', metadata)
        with self.assertRaises(p.PipelineError):
            p.configure(self.args())

    def test_build_versions_and_android_bounds(self):
        self.assertEqual(p.build_numbers('0.40.0-beta.1', 42), ('0.40.0-custom.42', 1000000042))
        for number in [0, -1, 1000000001]:
            with self.assertRaises(p.PipelineError):
                p.build_numbers('0.39.1', number)

    def test_android_regeneration_restores_custom_files_and_adaptive_icon_colors(self):
        source, _, _ = self.repositories()
        self.commit(source, 'src-tauri/gen/android/app/build.gradle.kts', 'tracked custom Gradle')
        icons = self.root / 'icons'
        real_run = p.run
        def fake_tool(*args, **kwargs):
            if args[:3] == ('pnpm', 'tauri', 'android'):
                target = source / 'src-tauri/gen/android/app/build.gradle.kts'
                target.parent.mkdir(parents=True)
                target.write_text('generated Gradle')
                return None
            if args[:3] == ('pnpm', 'tauri', 'icon'):
                for name in ['values/ic_launcher_background.xml', 'mipmap-anydpi-v26/ic_launcher.xml']:
                    target = icons / 'android' / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text('icon resource')
                return None
            return real_run(*args, **kwargs)
        with patch.dict(os.environ, CI='true'), patch.object(p, 'run', side_effect=fake_tool):
            p.prepare_android(self.args(icons=str(icons)))
        self.assertEqual((source / 'src-tauri/gen/android/app/build.gradle.kts').read_text(), 'tracked custom Gradle')
        self.assertTrue((source / 'src-tauri/gen/android/app/src/main/res/values/ic_launcher_background.xml').is_file())

    def test_windows_requires_x64_binary(self):
        binary = self.root / 'note-gen.exe'
        header = bytearray(128)
        header[:2] = b'MZ'
        struct.pack_into('<I', header, 0x3c, 80)
        header[80:84] = b'PE\x00\x00'
        struct.pack_into('<H', header, 84, 0x8664)
        binary.write_bytes(header)
        p.check_windows(binary)
        struct.pack_into('<H', header, 84, 0x014c)
        binary.write_bytes(header)
        with self.assertRaises(p.PipelineError):
            p.check_windows(binary)

    def packages(self):
        directory = self.root / 'packages'
        directory.mkdir()
        for suffix in ['windows-x64-setup.exe', 'macos-arm64.dmg', 'android-arm64.apk', 'windows-x64-setup.exe.sig', 'macos-arm64.app.tar.gz', 'macos-arm64.app.tar.gz.sig']:
            (directory / ('NoteGen_0.39.1-custom.42_' + suffix)).write_bytes(b'test-package')
        metadata = {'version': '0.39.1-custom.42', 'candidate_sha': 'a' * 40, 'custom_sha': 'b' * 40,
                    'upstream_sha': 'c' * 40, 'tag': 'custom-dev-utest-stest', 'run_url': 'https://example.invalid/run'}
        p.save(self.root / 'metadata.json', metadata)
        return directory

    def test_partial_or_unsigned_packages_cannot_be_published(self):
        directory = self.packages()
        p.release_files(directory)
        next(directory.glob('*.apk')).rename(directory / 'android-arm64-unsigned.apk')
        with self.assertRaises(p.PipelineError):
            p.release_files(directory)

    def test_android_v4_sidecar_cannot_contaminate_assembled_release(self):
        directory = self.packages()
        desktop, signatures, android = [self.root / name for name in ['desktop', 'signatures', 'android-signed']]
        for path in [desktop, signatures, android]: path.mkdir()
        for file in list(directory.iterdir()):
            target = android if file.name.endswith('.apk') else signatures if file.name.endswith('.sig') else desktop
            file.rename(target / file.name)
        apk = next(android.glob('*.apk'))
        sidecar = Path(str(apk) + '.idsig')
        sidecar.write_bytes(b'Android v4 incremental-install signature')
        # 原方案复用 APK 签名目录后，会把 .idsig 留进严格的发布集合，复现云端错误。
        old_publish = self.root / 'old-publish'
        old_publish.mkdir()
        for source_dir in [desktop, signatures, android]:
            for source in source_dir.iterdir():
                (old_publish / source.name).write_bytes(source.read_bytes())
        with self.assertRaisesRegex(p.PipelineError, r'found 7 files:.*\.idsig'):
            p.release_files(old_publish)
        args = self.args()
        args.desktop, args.signatures, args.android = str(desktop), str(signatures), str(android)
        p.assemble(args)
        self.assertEqual(len(p.release_files(directory)), 6)
        self.assertEqual(sidecar.read_bytes(), b'Android v4 incremental-install signature')
        self.assertFalse(any(file.name.endswith('.idsig') for file in directory.iterdir()))
        for file in directory.iterdir():
            source = next(path / file.name for path in [desktop, signatures, android] if (path / file.name).exists())
            self.assertEqual(file.read_bytes(), source.read_bytes())
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/custom-dev-build.yml').read_text()
        self.assertIn('--destination android-signed', workflow)
        self.assertIn('pipeline.py assemble --metadata', workflow)
        self.assertNotIn('cp desktop-packages/* signing/*.sig packages/', workflow)

    def test_assembly_refuses_missing_signature_and_nonempty_destination(self):
        directory = self.packages()
        args = self.args()
        args.desktop = args.signatures = args.android = str(directory)
        with self.assertRaisesRegex(p.PipelineError, 'must be empty'):
            p.assemble(args)
        signature = next(directory.glob('*.sig'))
        signature.unlink()
        with self.assertRaisesRegex(p.PipelineError, 'Missing or invalid release input'):
            p.assemble(args)

    def publish_simulation(self, incomplete=False, published=False, draft=False, dangling=False):
        directory = self.packages()
        uploads, events = [], []

        def fake_api(method, endpoint, data=None):
            events.append((method, endpoint, data))
            if method == 'GET' and '/releases/tags/' in endpoint:
                return {'id': 7, 'draft': draft} if published or draft else None
            if method == 'GET' and '/git/ref/tags/' in endpoint:
                return {'ref': 'test-tag'} if draft or dangling else None
            if method == 'POST':
                self.assertTrue(data['draft'])
                return {'id': 8, 'upload_url': 'https://uploads.github.com/assets{?name}', 'html_url': 'https://example.invalid/release'}
            if endpoint.endswith('/assets'):
                names = uploads[:-1] if incomplete else uploads
                return [{'name': name, 'size': (directory / name).stat().st_size} for name in names]
            return None

        def upload(request, timeout):
            self.assertFalse(any(method == 'PATCH' for method, _, _ in events))
            uploads.append(p.urllib.parse.parse_qs(p.urllib.parse.urlparse(request.full_url).query)['name'][0])
            return io.BytesIO(b'{}')

        with patch.object(p, 'api', side_effect=fake_api), patch.object(p.urllib.request, 'urlopen', side_effect=upload):
            if incomplete or published or dangling:
                with self.assertRaises(p.PipelineError):
                    p.publish(self.args())
                self.assertFalse(any(method == 'PATCH' for method, _, _ in events))
            else:
                p.publish(self.args())
                self.assertEqual(len(uploads), 8)
                self.assertEqual(events[-1][2]['draft'], False)
                self.assertEqual(events[-1][2]['make_latest'], 'false')
                if draft:
                    self.assertEqual([endpoint for method, endpoint, _ in events if method == 'DELETE'],
                                     ['repos/Example/fork/releases/7', 'repos/Example/fork/git/refs/tags/custom-dev-utest-stest'])

    def test_release_publishes_only_after_all_assets_are_uploaded(self):
        self.publish_simulation()

    def test_incomplete_upload_leaves_release_unpublished(self):
        self.publish_simulation(incomplete=True)

    def test_published_release_is_never_overwritten(self):
        self.publish_simulation(published=True)

    def test_incomplete_draft_and_its_tag_can_be_recovered(self):
        self.publish_simulation(draft=True)

    def test_existing_tag_without_draft_is_not_overwritten(self):
        self.publish_simulation(dangling=True)

    def test_signing_failure_removes_private_key(self):
        os.environ['ANDROID_KEYSTORE_BASE64'] = base64.b64encode(b'fake-private-key').decode()
        p.save(self.root / 'metadata.json', {})
        with patch.object(p, 'verify_apk', return_value=self.root), patch.object(p, 'run', side_effect=p.PipelineError('sign failed')):
            with self.assertRaises(p.PipelineError):
                p.sign_android(self.args(apk='unsigned.apk'))
        self.assertFalse((self.root / 'custom-release.keystore').exists())
        del os.environ['ANDROID_KEYSTORE_BASE64']

    def test_signing_aligns_to_16k_before_signing_and_never_passes_password_arguments(self):
        p.save(self.root / 'metadata.json', {'version': '0.39.1-custom.42'})
        environment = {'ANDROID_KEYSTORE_BASE64': base64.b64encode(b'test-key').decode(),
                       'ANDROID_KEYSTORE_PASSWORD': 'secret-store-password', 'ANDROID_KEY_PASSWORD': 'secret-key-password'}
        with patch.dict(os.environ, environment), patch.object(p, 'verify_apk', return_value=self.root), patch.object(p, 'run') as run:
            p.sign_android(self.args(apk='unsigned.apk'))
        calls = [call.args for call in run.call_args_list]
        self.assertEqual(calls[0][1:6], ('-P', '16', '-f', '4', 'unsigned.apk'))
        self.assertEqual(calls[1][1], 'sign')
        self.assertEqual(calls[-1][1:5], ('-c', '-P', '16', '4'))
        self.assertIn('env:ANDROID_KEYSTORE_PASSWORD', calls[1])
        self.assertNotIn('secret-store-password', str(calls))
        self.assertFalse((self.root / 'custom-release.keystore').exists())

    def notification_server(self):
        issues, comments, writes = [], {}, []
        def api(method, endpoint, data=None):
            if method == 'GET':
                if '/comments?' in endpoint:
                    number = int(endpoint.split('/issues/')[1].split('/')[0])
                    return comments.get(number, [])
                if '/issues?' in endpoint:
                    return issues
                raise AssertionError(endpoint)
            writes.append((method, endpoint, data))
            if method == 'POST' and endpoint.endswith('/comments'):
                number = int(endpoint.split('/issues/')[1].split('/')[0])
                comments.setdefault(number, []).append(dict(data, user={'login': 'github-actions[bot]'}))
            elif method == 'POST':
                issues.append(dict(data, number=len(issues) + 1, state='open'))
            elif method == 'PATCH':
                number = int(endpoint.rsplit('/', 1)[1])
                next(i for i in issues if i['number'] == number).update(data)
            return None
        return api, issues, comments, writes

    def test_failure_updates_one_issue_and_success_closes_it(self):
        api, issues, comments, writes = self.notification_server()
        p.save(self.root / 'metadata.json', {'version': '0.39.2-custom.5', 'tag': 'custom-tag'})
        with patch.object(p, 'api', side_effect=api):
            p.notify(self.args(success=False))
            self.assertIn('@Example', issues[0]['body'])
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '124'}):
                p.notify(self.args(success=False))
            self.assertEqual(len(issues), 1)
            self.assertIn('@Example', comments[1][0]['body'])
            p.notify(self.args(success=True))
        self.assertEqual(issues[0]['state'], 'closed')
        self.assertEqual(issues[1]['title'], '[Custom dev builds] Successful releases')
        self.assertIn('@Example', issues[1]['body'])
        self.assertIn('/releases/tag/custom-tag', issues[1]['body'])

    def test_retried_build_result_does_not_repeat_mentions(self):
        api, issues, comments, writes = self.notification_server()
        with patch.object(p, 'api', side_effect=api):
            p.notify(self.args(success=False))
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '124'}):
                p.notify(self.args(success=False))
                p.notify(self.args(success=False))
            p.notify(self.args(success=False))
        self.assertEqual(len(issues), 1)
        self.assertEqual(len(comments[1]), 1)
        self.assertEqual(comments[1][0]['body'].count('@Example'), 1)

    def test_success_results_reuse_one_issue_including_closed_issue(self):
        api, issues, comments, writes = self.notification_server()
        p.save(self.root / 'metadata.json', {'version': '0.39.2-custom.5', 'tag': 'custom-tag'})
        with patch.object(p, 'api', side_effect=api):
            p.notify(self.args(success=True))
            issues[0]['state'] = 'closed'
            p.notify(self.args(success=True))
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '124'}):
                p.notify(self.args(success=True))
                p.notify(self.args(success=True))
        self.assertEqual(len(issues), 1)
        self.assertEqual(len(comments[1]), 1)
        self.assertIn('custom.5', comments[1][0]['body'])

    def test_notification_comment_failure_can_be_retried(self):
        api, issues, comments, writes = self.notification_server()
        with patch.object(p, 'api', side_effect=api):
            p.notify(self.args(success=False))
        def failing(method, endpoint, data=None):
            if method == 'POST' and endpoint.endswith('/comments'):
                raise p.PipelineError('network error')
            return api(method, endpoint, data)
        with patch.dict(os.environ, {'GITHUB_RUN_ID': '124'}):
            with patch.object(p, 'api', side_effect=failing), self.assertRaises(p.PipelineError):
                p.notify(self.args(success=False))
            with patch.object(p, 'api', side_effect=api):
                p.notify(self.args(success=False))
        self.assertEqual(len(comments[1]), 1)

    def test_notification_user_must_be_a_single_valid_username(self):
        with patch.dict(os.environ, {'CUSTOM_NOTIFICATION_USER': 'TheFBplus'}):
            self.assertEqual(p.notification_mention('Example/fork'), '@TheFBplus')
        with patch.dict(os.environ, {'CUSTOM_NOTIFICATION_USER': 'user @another'}), self.assertRaises(p.PipelineError):
            p.notification_mention('Example/fork')

    def test_artifact_cleanup_requires_a_published_release_and_keeps_metadata(self):
        p.save(self.root / 'metadata.json', {'tag': 'custom-test'})
        with patch.object(p, 'api', return_value={'draft': True}), self.assertRaises(p.PipelineError):
            p.cleanup_artifacts(self.args())
        def response(method, endpoint, data=None):
            if '/releases/tags/' in endpoint:
                return {'draft': False}
            if method == 'GET':
                return {'artifacts': [{'id': 1, 'name': 'custom-package-macos-arm64'},
                                      {'id': 2, 'name': 'custom-build-metadata'}, {'id': 3, 'name': 'unrelated'}]}
        with patch.object(p, 'api', side_effect=response) as api:
            p.cleanup_artifacts(self.args())
            deletes = [call.args[1] for call in api.call_args_list if call.args[0] == 'DELETE']
            self.assertEqual(deletes, ['repos/Example/fork/actions/artifacts/1'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
