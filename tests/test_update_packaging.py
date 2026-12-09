"""Cross-check release packaging against the production console manifest parser."""
import hashlib,importlib.util,json,pathlib,subprocess,sys,tempfile,unittest,zipfile
import test_updates as core
R=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'scripts'))
from package_direct import package
from build_native import BUILD_VARIANT, CLIENT_XEX, source_fingerprint
from make_update_manifest import ARCHIVE_ROOT, PACKAGE_PREFIX, make
from generate_embedded_skin import generate, NAMES
class PackagingTests(unittest.TestCase):
 def setup_package(self,root):
  source=root/'source';build=root/'native';source.mkdir();build.mkdir();(source/'xbmc360').mkdir();(source/'xbmc360/marker.cpp').write_text('// source pin\n')
  app=core.xex('native app');helper=core.xex('installer');(build/CLIENT_XEX).write_bytes(app);(build/'Jellyfin360-Updater.xex').write_bytes(helper);(source/'cacert.pem').write_bytes(b'certificate');(source/'theme').mkdir();(source/'theme/private.png').write_bytes(b'my theme');(source/'system').mkdir();(source/'system/mediasources.xml').write_bytes(b'private network sources');(source/'jellyfin360-direct.xml').write_bytes(b'private token')
  skin=source/'skins/PM3.HD';skin.mkdir(parents=True)
  for name in NAMES:(skin/name).write_text('<window/>')
  embedded=source/'xbmc360/jellyfin360/EmbeddedSkin.h';embedded.parent.mkdir(parents=True);embedded.write_text(generate(source))
  report=dict(variant=BUILD_VARIANT,version=core.VERSION,channel='developer',updater_format=1,xex_sha256=core.sha(app),helper_sha256=core.sha(helper),source_sha256=source_fingerprint(source),console_tested=False);(build/'build.json').write_text(json.dumps(report));return source,build,root/(PACKAGE_PREFIX+core.VERSION+'-Xbox360.zip')
 def test_generated_package_has_updater_and_preserves_private_files(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);source,build,out=self.setup_package(root);package(source,build,out);manifest=make(out,root/'manifest.json')
   with zipfile.ZipFile(out) as z:
    names=z.namelist();self.assertIn(ARCHIVE_ROOT+'system/jf360-installer.bin',names);self.assertNotIn(ARCHIVE_ROOT+'theme/private.png',names);self.assertNotIn(ARCHIVE_ROOT+'system/mediasources.xml',names);self.assertFalse(any(n.endswith('jellyfin360-direct.xml') for n in names));self.assertEqual([n for n in names if n.lower().endswith('.xex')],[ARCHIVE_ROOT+'default.xex'])
   self.assertEqual(manifest['package_sha256'],core.sha(out.read_bytes()))
   self.assertEqual(manifest['unpacked_size'],sum(f['size'] for f in manifest['files']))
 def test_only_the_selected_pm3_skin_is_downloaded(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);source,build,out=self.setup_package(root)
   for name in ['PM3.HD','Confluence','Confluence Lite','Project Mayhem III']:
    p=source/'skins'/name/'media/Textures.xpr';p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'packed interface graphics')
   package(source,build,out)
   with zipfile.ZipFile(out) as z:
    textures=[n for n in z.namelist() if n.endswith('Textures.xpr')];self.assertEqual(textures,[ARCHIVE_ROOT+'skins/PM3.HD/media/Textures.xpr'])
 def test_modified_native_binary_cannot_be_packaged(self):
  with tempfile.TemporaryDirectory() as d:
   source,build,out=self.setup_package(pathlib.Path(d));(build/'Jellyfin360-Updater.xex').write_bytes(core.xex('different installer'))
   with self.assertRaises(ValueError):package(source,build,out)
 def test_wrong_channel_or_filename_cannot_be_published(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);source,build,out=self.setup_package(root);package(source,build,out)
   wrong=root/'wrong-name.zip';wrong.write_bytes(out.read_bytes())
   with self.assertRaises(ValueError):make(wrong,root/'manifest.json')
 def test_set_version_enforces_official_and_developer(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);(root/'xbmc360/jellyfin360').mkdir(parents=True)
   for version,channel,ok in [('1.2.3','official',True),('1.2.3-dev.2','developer',True),('1.2.3','developer',False),('1.2.3-dev.2','official',False),('1.2.3-dev.01','developer',False)]:
    r=subprocess.run([sys.executable,str(R/'scripts/set_version.py'),version,'--channel',channel,'--source',str(root)],capture_output=True,text=True);self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
 def test_unused_legacy_apple_panels_are_omitted_for_older_installers(self):
  with tempfile.TemporaryDirectory() as d:
   source,build,out=self.setup_package(pathlib.Path(d));skin=source/'skins/PM3.HD';skin.mkdir(parents=True,exist_ok=True)
   (skin/'script-Apple_Movie_Trailers-chooser.xml').write_text('<window/>');(skin/'Home.xml').write_text('<window/>')
   package(source,build,out)
   with zipfile.ZipFile(out) as z:
    self.assertIn(ARCHIVE_ROOT+'skins/PM3.HD/Home.xml',z.namelist());self.assertFalse(any('Apple_Movie_Trailers' in name for name in z.namelist()))
 def test_release_package_rejects_names_that_break_installed_helpers(self):
  with tempfile.TemporaryDirectory() as d:
   source,build,out=self.setup_package(pathlib.Path(d));media=source/'media';media.mkdir();(media/('a'*38+'.png')).write_bytes(b'image')
   with self.assertRaisesRegex(ValueError,'previous Xbox installers'):package(source,build,out)

 def test_player_skin_mismatch_is_rejected_before_packaging(self):
  with tempfile.TemporaryDirectory() as d:
   source,build,out=self.setup_package(pathlib.Path(d));(source/'skins/PM3.HD/JellyfinControls.xml').write_text('<window><changed/></window>')
   with self.assertRaisesRegex(ValueError,'Embedded player XML'):package(source,build,out)
