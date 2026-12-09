"""Exercise production update policy, archive validation and durable file swaps."""
import hashlib,json,os,pathlib,shutil,struct,subprocess,tempfile,unittest,zipfile
R=pathlib.Path(__file__).resolve().parents[1]
S=pathlib.Path(os.environ.get('JF360_SOURCE_ROOT',R/'work/native')).resolve()
PRODUCT='jellyfin360-direct-xbox360'
VERSION='0.15.0-dev.1'
PACKAGE='Jellyfin360-Direct-'+VERSION+'-Xbox360.zip'
def sha(data):return hashlib.sha256(data).hexdigest()
def settings(channel='official',auto=False):return dict(format=1,channel=channel,auto_check=True,auto_install=auto)
def asset(version,name,size=100,digest=None):
 return dict(name=name,size=size,state='uploaded',digest='sha256:'+(digest or '1'*64),browser_download_url='https://github.com/CoolBeanApps/Jellyfin360/releases/download/v'+version+'/'+name)
def release(version,dev=False,draft=False):
 return dict(id=100,tag_name='v'+version,prerelease=dev,draft=draft,body='Test release',assets=[asset(version,'Jellyfin360-Direct-Update.json'),asset(version,'Jellyfin360-Direct-'+version+'-Xbox360.zip')])
def xex(label):
 b=bytearray(6144);b[:4]=b'XEX2';struct.pack_into('>III',b,8,4096,0,0x180);struct.pack_into('>I',b,20,3)
 for n,(k,v) in enumerate([(0x3ff,0x100),(0x30000,0x41),(0x40006,0x140)]):struct.pack_into('>II',b,24+n*8,k,v)
 struct.pack_into('>IHH',b,0x100,8,0,1);struct.pack_into('>I',b,0x140+12,0x4a463336);b[4096:4098]=b'MZ';struct.pack_into('<I',b,4096+60,0x80);b[4096+0x80:4096+0x84]=b'PE\0\0';struct.pack_into('<H',b,4096+0x84,0x1f2);b[5200:5200+len(label)]=label.encode();return bytes(b)
def fixture(base):
 root=pathlib.Path(base);(root/'jf360-update').mkdir(parents=True,exist_ok=True)
 files={'default.xex':xex('new main'),'Jellyfin360-Updater.xex':xex('new helper'),'release-info.json':json.dumps(dict(product=PRODUCT,version=VERSION,channel=('developer' if '-' in VERSION else 'official'),updater_format=1)).encode(),'cacert.pem':b'new root certificate','skins/PM3.HD/Home.xml':b'<window>new UI</window>','media/new-file.png':b'new image'}
 old={'default.xex':xex('old main'),'Jellyfin360-Updater.xex':xex('old helper'),'release-info.json':b'{"version":"0.14.0"}','cacert.pem':b'old certificate','skins/PM3.HD/Home.xml':b'<window>old UI</window>'}
 preserved={'jellyfin360-direct.xml':b'private login token','jellyfin360-settings.xml':b'private settings','jellyfin360-updates.json':json.dumps(settings()).encode(),'theme/background.png':b'my custom background','cache/custom.dat':b'cache data'}
 for name,data in dict(old,**preserved).items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 package=root/'jf360-update/package.zip'
 with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED) as z:
  for name,data in files.items():z.writestr('Jellyfin360-Direct/'+name,data)
 m=dict(format=1,product=PRODUCT,version=VERSION,channel=('developer' if '-' in VERSION else 'official'),updater_format=1,package_name=PACKAGE,package_sha256=sha(package.read_bytes()),package_size=package.stat().st_size,unpacked_size=sum(map(len,files.values())),files=[dict(path=p,size=len(b),sha256=sha(b)) for p,b in files.items()])
 (root/'jf360-update/manifest.json').write_text(json.dumps(m));return root,files,old,preserved,m
class UpdateTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.out=R/'work/update-tests';cls.out.mkdir(parents=True,exist_ok=True);cls.exe=cls.out/'update_probe'
  inc='-I'+str(S/'libraries/libcurl/mbedTLS/include');flags=['-O1','-g','-fsanitize=address,undefined']
  for name in ['sha256','platform_util']:
   subprocess.run(['gcc','-std=c99']+flags+[inc,'-c',str(S/'libraries/libcurl/mbedTLS/library'/(name+'.c')),'-o',str(cls.out/(name+'.o'))],check=True,capture_output=True)
  subprocess.run(['g++','-std=c++03']+flags+[inc,'-I'+str(S/'xbmc360'),str(R/'tests/update_probe.cpp')]+[str(S/'xbmc360/jellyfin360'/('Update'+n+'.cpp')) for n in ['Core','Files','Package','Engine']]+[str(cls.out/'sha256.o'),str(cls.out/'platform_util.o'),'-lz','-o',str(cls.exe)],check=True,capture_output=True)
 def probe(self,command,*args,data=None,env=None,code=0):
  e=os.environ.copy();e['ASAN_OPTIONS']='detect_leaks=0';e.update(env or {})
  r=subprocess.run([str(self.exe),command]+list(map(str,args)),input=json.dumps(data) if data is not None else '',text=True,capture_output=True,env=e)
  self.assertEqual(r.returncode,code,r.stdout+r.stderr);self.assertNotIn('runtime error:',r.stderr);return r
 def payload_fixture(self,d):
  root,files,old,keep,m=fixture(d)
  payload=files.pop('Jellyfin360-Updater.xex');files['system/jf360-installer.bin']=payload
  files['build.json']=json.dumps(dict(helper_sha256=sha(payload))).encode()
  previous=old.pop('Jellyfin360-Updater.xex');(root/'Jellyfin360-Updater.xex').unlink()
  old['system/jf360-installer.bin']=previous;old['build.json']=json.dumps(dict(helper_sha256=sha(previous))).encode()
  for name,data in old.items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  def rebuild():
   with zipfile.ZipFile(root/'jf360-update/package.zip','w',zipfile.ZIP_DEFLATED) as z:
    for name,data in files.items():z.writestr('Jellyfin360-Direct/'+name,data)
   m.update(package_sha256=sha((root/'jf360-update/package.zip').read_bytes()),package_size=(root/'jf360-update/package.zip').stat().st_size,unpacked_size=sum(map(len,files.values())),files=[dict(path=p,size=len(b),sha256=sha(b)) for p,b in files.items()])
   (root/'jf360-update/manifest.json').write_text(json.dumps(m))
  rebuild();return root,files,old,keep,rebuild
 def test_single_launcher_payload_installs_and_temporary_helper_is_removed(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,_=self.payload_fixture(d)
   self.probe('prepare-installer',d);self.assertEqual((root/'Jellyfin360-Updater.xex').read_bytes(),old['system/jf360-installer.bin'])
   for command in ['stage','ready','install','finalize']:self.probe(command,d)
   for name,data in files.items():self.assertEqual((root/name).read_bytes(),data)
   for name,data in keep.items():self.assertEqual((root/name).read_bytes(),data)
   self.assertEqual([p.name for p in root.glob('*.xex')],['default.xex'])
 def test_single_launcher_recovery_preserves_previous_payload(self):
  for cut in range(1,40):
   with tempfile.TemporaryDirectory() as d:
    root,files,old,keep,_=self.payload_fixture(d)
    for command in ['prepare-installer','stage','ready']:self.probe(command,d)
    result=subprocess.run([str(self.exe),'install',d],env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',JF360_CUT_AT=str(cut)),capture_output=True,text=True)
    self.assertIn(result.returncode,[0,99],result.stderr);self.probe('recover',d)
    if (root/'default.xex').read_bytes()==files['default.xex']:self.probe('finalize',d)
    else:
     for name,data in old.items():self.assertEqual((root/name).read_bytes(),data)
    for name,data in keep.items():self.assertEqual((root/name).read_bytes(),data)
 def test_single_launcher_payload_tampering_and_invalid_image_are_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,rebuild=self.payload_fixture(d)
   (root/'system/jf360-installer.bin').write_bytes(b'damaged')
   self.probe('prepare-installer',d,code=1);self.assertFalse((root/'Jellyfin360-Updater.xex').exists())
   files['system/jf360-installer.bin']=b'non executable payload';rebuild()
   self.probe('stage',d,code=1)

 def test_queued_archive_is_unpacked_only_by_installer_and_preserves_private_files(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,_=self.payload_fixture(d)
   self.probe('queue',d);self.assertFalse((root/'jf360-update/stage').exists());self.assertEqual(json.loads((root/'jf360-update/ready.json').read_text())['format'],2)
   self.probe('prepare-installer',d);self.probe('install',d);self.probe('finalize',d)
   for name,data in dict(files,**keep).items():self.assertEqual((root/name).read_bytes(),data)
   self.assertFalse((root/'Jellyfin360-Updater.xex').exists())
   self.assertIn('events=0',self.probe('finalize',d).stderr) # healthy second boot skips complete-file rescanning
 def test_queued_tampered_archive_fails_before_modifying_live_files(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=fixture(d);self.probe('queue',d)
   archive=root/'jf360-update/package.zip';data=bytearray(archive.read_bytes());data[40]^=0x80;archive.write_bytes(data)
   self.probe('install',d,code=1);self.assert_old(root,old,keep);self.assertFalse((root/'jf360-update/transaction.json').exists())
 def test_queued_install_interruption_recovers_or_retries_without_losing_user_files(self):
  for cut in range(1,50):
   with tempfile.TemporaryDirectory() as d:
    root,files,old,keep,m=fixture(d);self.probe('queue',d)
    result=subprocess.run([str(self.exe),'install',d],capture_output=True,text=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',JF360_CUT_AT=str(cut)))
    self.assertIn(result.returncode,[0,99],result.stderr);self.probe('recover',d)
    if not (root/'jf360-update/transaction.json').exists():
     self.assert_old(root,old,keep);self.probe('queue',d);self.probe('install',d)
    if (root/'default.xex').read_bytes()==files['default.xex']:self.probe('finalize',d)
    else:self.assert_old(root,old,keep)
    for name,data in keep.items():self.assertEqual((root/name).read_bytes(),data)
 def test_large_file_checksum_reports_inside_file_and_cancels_promptly(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);(root/'jf360-update').mkdir();data=os.urandom(2*1024*1024);(root/'jf360-update/hash-test.bin').write_bytes(data)
   checked=self.probe('checksum',d,env={'JF360_TRACE_PROGRESS':'1'});self.assertEqual(checked.stdout.strip(),sha(data));self.assertIn('Checking Textures.xpr  64 / 2048 KB',checked.stderr);self.assertIn('2097152 / 2097152',checked.stderr)
   stopped=self.probe('checksum',d,env={'JF360_TRACE_PROGRESS':'1','JF360_CANCEL_AT':'3'},code=1);self.assertIn('Update cancelled.',stopped.stderr);self.assertNotIn('2048 / 2048 KB',stopped.stderr)

 def test_versions_compare_semantically(self):
  for a,b,want in [('0.9.0','0.10.0',-1),('1.0.0-dev.2','1.0.0-dev.10',-1),('1.0.0-rc.1','1.0.0',-1),('v1.0.0+abc','1.0.0+xyz',0),('1.1.0','1.0.9',1),('1.0.0-alpha','1.0.0-1',1)]:self.assertEqual(int(self.probe('compare',a,b).stdout),want)
 def test_invalid_versions_fail(self):
  for s in ['','1.0','1..0','01.0.0','1.0.0-01','1.0.0-','1.0.0+','1000000.0.0','1.0.0/evil']:
   with self.subTest(s=s):self.probe('compare',s,'1.0.0',code=1)
 def test_official_and_developer_are_separate(self):
  rows=[release('9.0.0-dev.1',True),release('1.0.0'),release('8.0.0',False,True),release('0.99.0')]
  self.assertEqual(json.loads(self.probe('select','official',data=rows).stdout)['version'],'1.0.0')
  self.assertEqual(json.loads(self.probe('select','developer',data=rows).stdout)['version'],'9.0.0-dev.1')
 def test_rebranded_release_assets_are_selected_as_a_pair(self):
  new=release('9.0.0')
  new['assets']=[asset('9.0.0','Unofficial-JFin-360-Update.json'),asset('9.0.0','Unofficial-JFin-360-9.0.0-Xbox360.zip')]
  legacy=release('1.0.0')
  self.assertEqual(json.loads(self.probe('select','official',data=[new,legacy]).stdout)['version'],'9.0.0')
  new['assets'][0]=release('9.0.0')['assets'][0]
  self.assertEqual(json.loads(self.probe('select','official',data=[new,legacy]).stdout)['version'],'1.0.0')
 def test_catalog_collects_older_compatible_releases_across_pages(self):
  current=release('0.23.0-dev.10',True)
  current['assets'] += [asset('0.23.0-dev.10','Unofficial-JFin-360-Update.json'),
                        asset('0.23.0-dev.10','Unofficial-JFin-360-0.23.0-dev.10-Xbox360.zip')]
  older=release('0.22.0-dev.2',True)
  incomplete=release('0.22.0-dev.1',True)
  incomplete['assets'][1]['name']='Jellyfin360-Bridge.zip'
  bad_digest=release('0.21.0-dev.2',True)
  bad_digest['assets'][0]['digest']=None
  pages=[[older,current,release('1.0.0'),incomplete],
         [release('0.23.0-dev.2',True),older,release('0.21.0-dev.4',True,True),bad_digest]]
  rows=json.loads(self.probe('catalog','developer',data=pages).stdout)
  self.assertEqual(rows,[
    dict(version='0.23.0-dev.10',package='Unofficial-JFin-360-0.23.0-dev.10-Xbox360.zip'),
    dict(version='0.23.0-dev.2',package='Jellyfin360-Direct-0.23.0-dev.2-Xbox360.zip'),
    dict(version='0.22.0-dev.2',package='Jellyfin360-Direct-0.22.0-dev.2-Xbox360.zip'),
  ])
 def test_bad_or_incomplete_assets_never_selected(self):
  for change in ['bridge','missing','digest','url','prerelease','state','duplicate']:
   bad=release('9.0.0')
   if change=='bridge':bad['assets'][1]['name']='Jellyfin360-Bridge.zip'
   elif change=='missing':bad['assets'].pop()
   elif change=='digest':bad['assets'][0]['digest']=None
   elif change=='url':bad['assets'][1]['browser_download_url']='https://evil.invalid/file.zip'
   elif change=='prerelease':bad['prerelease']=True
   elif change=='state':bad['assets'][1]['state']='starter'
   else:bad['assets'].append(bad['assets'][0])
   with self.subTest(change=change):self.assertEqual(json.loads(self.probe('select','official',data=[bad,release('1.0.0')]).stdout)['version'],'1.0.0')
 def test_no_release_is_normal(self):self.assertFalse(json.loads(self.probe('select','official',data=[]).stdout)['valid'])
 def test_channel_downgrade_needs_manual_action(self):
  p=dict(releases=[release('0.14.0')],settings=settings('official',True),installed='0.15.0-dev.1',installed_channel='developer',manual=False)
  self.assertEqual(json.loads(self.probe('policy',data=p).stdout),dict(available=False,automatic=False))
  p['manual']=True;self.assertEqual(json.loads(self.probe('policy',data=p).stdout),dict(available=True,automatic=False))
 def test_even_newer_same_channel_releases_require_download_confirmation(self):
  p=dict(releases=[release('0.15.0-dev.2',True)],settings=settings('developer',True),installed=VERSION,installed_channel='developer',manual=False)
  self.assertFalse(json.loads(self.probe('policy',data=p).stdout)['automatic']);p['installed']='0.15.0-dev.3';self.assertFalse(json.loads(self.probe('policy',data=p).stdout)['automatic'])
 def test_paths_preserve_user_data(self):
  for name in ['../default.xex','skins/../file','skins/a/../../default.xex','skins/a\\file','theme/background.png','jellyfin360-direct.xml','jellyfin360-settings.xml','jellyfin360-updates.json','cache/a','media/CON:bad','/default.xex','skins/a%2fb','media/'+('x'*43),'media/file.','media//file']:
   with self.subTest(name=name):self.assertEqual(self.probe('path',name).stdout.strip(),'no')
  for name in ['default.xex','media/file.png','skins/PM3.HD/Home.xml','language/English/strings.po']:self.assertEqual(self.probe('path',name).stdout.strip(),'yes')
 def test_settings_backup_and_failed_save(self):
  with tempfile.TemporaryDirectory() as d:
   p=settings('developer');self.probe('save-settings',d,data=p);p['auto_install']=True;self.probe('save-settings',d,data=p);pathlib.Path(d,'jellyfin360-updates.json').write_text('{bad')
   self.assertFalse(json.loads(self.probe('load-settings',d).stdout)['auto_install'])
   self.probe('save-settings',d,data=settings(),env={'JF360_FAIL_AT':'2'},code=1)
   self.assertEqual(json.loads(self.probe('load-settings',d).stdout)['channel'],'developer')
 def prepared(self,root):
  result=fixture(root);self.probe('stage',root);self.probe('ready',root);return result
 def assert_old(self,root,old,preserved):
  for name,data in dict(old,**preserved).items():self.assertEqual((root/name).read_bytes(),data,name)
  self.assertFalse((root/'media/new-file.png').exists())
 def test_full_install_defers_running_helper_and_preserves_settings(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=self.prepared(d);self.probe('install',d)
   self.assertEqual((root/'Jellyfin360-Updater.xex').read_bytes(),old['Jellyfin360-Updater.xex'])
   for name,b in files.items():
    if name!='Jellyfin360-Updater.xex':self.assertEqual((root/name).read_bytes(),b)
   self.probe('finalize',d);self.probe('finalize',d);self.assertEqual((root/'Jellyfin360-Updater.xex').read_bytes(),files['Jellyfin360-Updater.xex'])
   for name,b in keep.items():self.assertEqual((root/name).read_bytes(),b)
   self.assertEqual(self.probe('pending',d).stdout.strip(),'no')
   self.probe('begin',d);self.assertFalse((root/'jf360-update/transaction.json').exists())
 def test_every_install_power_interruption_recovers(self):
  outcomes=set()
  for cut in range(1,45):
   with tempfile.TemporaryDirectory() as d:
    root,files,old,keep,m=self.prepared(d)
    env=os.environ.copy();env.update(ASAN_OPTIONS='detect_leaks=0',JF360_CUT_AT=str(cut));r=subprocess.run([str(self.exe),'install',d],env=env,capture_output=True,text=True);self.assertIn(r.returncode,[0,99],r.stderr)
    self.probe('recover',d)
    if (root/'default.xex').read_bytes()==files['default.xex']:
     outcomes.add('new');self.probe('finalize',d)
     for name,b in files.items():self.assertEqual((root/name).read_bytes(),b,(cut,name))
    else:outcomes.add('old');self.assert_old(root,old,keep)
    for name,b in keep.items():self.assertEqual((root/name).read_bytes(),b)
  self.assertEqual(outcomes,{'new','old'})
 def test_io_failure_rolls_back(self):
  for fail in [6,8,10,12,14,16]:
   with tempfile.TemporaryDirectory() as d:
    root,files,old,keep,m=self.prepared(d);env=os.environ.copy();env.update(ASAN_OPTIONS='detect_leaks=0',JF360_FAIL_AT=str(fail));r=subprocess.run([str(self.exe),'install',d],env=env,capture_output=True,text=True);self.assertIn(r.returncode,[0,1],r.stderr);self.probe('recover',d)
    if (root/'default.xex').read_bytes()!=files['default.xex']:self.assert_old(root,old,keep)
 def test_corrupt_download_changes_no_live_files(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=fixture(d);(root/'jf360-update/package.zip').write_bytes(b'broken');self.probe('stage',d,code=1);self.assert_old(root,old,keep)
 def test_missing_disk_space_changes_no_live_files(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=fixture(d);self.probe('stage',d,env={'JF360_NO_SPACE':'1'},code=1);self.assert_old(root,old,keep)
 def test_cancellation_during_staging_changes_no_live_files(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=fixture(d);self.probe('stage',d,env={'JF360_CANCEL_AT':'2'},code=1);self.assert_old(root,old,keep)
 def test_archive_extra_path_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=fixture(d);p=root/'jf360-update/package.zip'
   with zipfile.ZipFile(p,'a') as z:z.writestr('Jellyfin360-Direct/../escaped.txt',b'bad')
   m.update(package_size=p.stat().st_size,package_sha256=sha(p.read_bytes()));(root/'jf360-update/manifest.json').write_text(json.dumps(m));self.probe('stage',d,code=1);self.assert_old(root,old,keep)
 def test_staged_tampering_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=self.prepared(d);(root/'jf360-update/stage/default.xex').write_bytes(b'tampered');self.probe('install',d,code=1);self.assert_old(root,old,keep)
 def test_changed_user_file_is_not_deleted_by_recovery(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=self.prepared(d);self.probe('install',d,env={'JF360_CUT_AT':'8'},code=99);(root/'default.xex').write_bytes(b'locally changed');self.probe('recover',d,code=1);self.assertEqual((root/'default.xex').read_bytes(),b'locally changed')
 def test_bad_manifest_paths_channels_and_sizes(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=fixture(d)
   for bad in ['product','channel','size','path','case','format']:
    broken=json.loads(json.dumps(m))
    if bad=='product':broken['product']='bridge-client'
    elif bad=='channel':broken['channel']='official'
    elif bad=='size':broken['unpacked_size']+=1
    elif bad=='path':broken['files'][0]['path']='../default.xex'
    elif bad=='case':broken['files'][1]['path']='DEFAULT.XEX'
    else:broken['updater_format']=2
    with self.subTest(bad=bad):self.probe('manifest',data=broken,code=1)
 def test_corrupt_primary_journal_uses_backup(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=self.prepared(d);self.probe('install',d,env={'JF360_CUT_AT':'8'},code=99);(root/'jf360-update/transaction.json').write_text('{corrupt');self.probe('recover',d);self.assert_old(root,old,keep)

 def test_deferred_helper_interruption_can_be_finalized_again(self):
  for cut in range(1,9):
   with tempfile.TemporaryDirectory() as d:
    root,files,old,keep,m=self.prepared(d);self.probe('install',d)
    env=os.environ.copy();env.update(ASAN_OPTIONS='detect_leaks=0',JF360_CUT_AT=str(cut));r=subprocess.run([str(self.exe),'finalize',d],env=env,capture_output=True,text=True);self.assertIn(r.returncode,[0,99],r.stderr)
    self.probe('finalize',d)
    for name,data in files.items():self.assertEqual((root/name).read_bytes(),data,(cut,name))
 def test_recovery_itself_can_be_interrupted(self):
  for cut in range(1,12):
   with tempfile.TemporaryDirectory() as d:
    root,files,old,keep,m=self.prepared(d);self.probe('install',d,env={'JF360_CUT_AT':'8'},code=99)
    env=os.environ.copy();env.update(ASAN_OPTIONS='detect_leaks=0',JF360_CUT_AT=str(cut));r=subprocess.run([str(self.exe),'recover',d],env=env,capture_output=True,text=True);self.assertIn(r.returncode,[0,99],r.stderr)
    self.probe('recover',d);self.assert_old(root,old,keep)

 def test_storage_paths_also_enforce_fatx_component_limit(self):
  self.probe('storage-path','media/'+'a'*42)
  too_long=self.probe('storage-path','media/'+'a'*43,code=1)
  self.assertIn('Xbox storage limit',too_long.stderr)
  self.probe('storage-path','skins/PM3.HD/script-Apple_Movie_Trailers-chooser.xml.part',code=1)

 def long_name_fixture(self,d):
  root,files,old,keep,m=fixture(d)
  for name in ['script-Apple_Movie_Trailers-chooser.xml','a'*38+'.png','b'*37+'.png']:
   files['skins/PM3.HD/'+name]=('complete '+name).encode()
  with zipfile.ZipFile(root/'jf360-update/package.zip','w',zipfile.ZIP_DEFLATED) as z:
   for name,data in files.items():z.writestr('Jellyfin360-Direct/'+name,data)
  m.update(package_size=(root/'jf360-update/package.zip').stat().st_size,package_sha256=sha((root/'jf360-update/package.zip').read_bytes()),unpacked_size=sum(map(len,files.values())),files=[dict(path=p,size=len(b),sha256=sha(b)) for p,b in files.items()])
  (root/'jf360-update/manifest.json').write_text(json.dumps(m));return root,files,old,keep,m

 def test_long_final_names_use_short_temp_paths_and_install(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=self.long_name_fixture(d)
   result=self.probe('stage',d,env={'JF360_TRACE_EVENTS':'1'})
   partials=[line.split('stage ',1)[1] for line in result.stderr.splitlines() if line.startswith('stage jf360-update/partial/')]
   self.assertEqual(len(partials),3)
   self.assertTrue(all(len(path.rsplit('/',1)[-1])==37 for path in partials))
   self.probe('ready',d);self.probe('install',d);self.probe('finalize',d)
   for path,data in dict(files,**keep).items():self.assertEqual((root/path).read_bytes(),data,path)
   self.probe('begin',d)

 def test_long_temp_cleanup_and_interrupted_staging_retry(self):
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=self.long_name_fixture(d)
   self.probe('stage',d,env={'JF360_CUT_AT':'1'},code=99);self.probe('stage',d)
   row=next(f for f in m['files'] if 'chooser.xml' in f['path'])
   leftover=root/'jf360-update/partial'/(row['sha256'][:32]+'.part');leftover.write_bytes(b'partial')
   self.probe('clear-staged',d);self.assertFalse(leftover.exists())
   self.assertFalse((root/'jf360-update/stage'/row['path']).exists());self.assert_old(root,old,keep)
