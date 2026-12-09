"""Run the production curl download adapter against controlled HTTP responses."""
import hashlib,http.server,json,os,pathlib,subprocess,tempfile,threading,unittest
R=pathlib.Path(__file__).resolve().parents[1];S=pathlib.Path(os.environ.get('JF360_SOURCE_ROOT',R/'work/native')).resolve()
class Server(http.server.BaseHTTPRequestHandler):
 body=b'checked update bytes';mode='ok';seen=[];payloads={};catalog=b'[]'
 def log_message(self,*args):pass
 def do_GET(self):
  type(self).seen.append(dict(self.headers));mode=type(self).mode
  if self.path.startswith('/repos/'):
   if mode=='rate':self.send_response(429);self.end_headers();return
   body=type(self).catalog;self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
  if '/releases/download/' in self.path:
   self.send_response(302);self.send_header('Location','https://evil.invalid/update.zip' if mode=='evil' else 'https://release-assets.githubusercontent.com/github-production-release-asset/123/'+self.path.rsplit('/',1)[-1]);self.end_headers();
   if mode=='redirect-body':self.wfile.write(b'not part of the package')
   return
  body=type(self).payloads.get(self.path.rsplit('/',1)[-1],type(self).body)
  if mode=='oversize':body+=b'excess'
  if mode=='short':body=body[:-2]
  if mode=='corrupt':body=bytes([body[0]^128])+body[1:]
  self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
class UpdateHttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  out=R/'work/update-http-tests';out.mkdir(parents=True,exist_ok=True);cls.exe=out/'probe';inc='-I'+str(S/'libraries/libcurl/mbedTLS/include');flags=['-O1','-g','-fsanitize=address,undefined']
  for n in ['sha256','platform_util']:subprocess.run(['gcc','-std=c99']+flags+[inc,'-c',str(S/'libraries/libcurl/mbedTLS/library'/(n+'.c')),'-o',str(out/(n+'.o'))],check=True,capture_output=True)
  subprocess.run(['g++','-std=c++03','-DJF360_UPDATE_TEST_HTTP']+flags+[inc,'-I'+str(S/'xbmc360'),str(R/'tests/update_http_probe.cpp')]+[str(S/'xbmc360/jellyfin360'/('Update'+n+'.cpp')) for n in ['Core','Files','Package','Engine','Http']]+[str(out/'sha256.o'),str(out/'platform_util.o'),'-lcurl','-lz','-o',str(cls.exe)],check=True,capture_output=True)
  cls.server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Server);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.endpoint='http://127.0.0.1:'+str(cls.server.server_port)
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close()
 def setUp(self):Server.mode='ok';Server.seen=[];Server.payloads={};Server.catalog=b'[]'
 def run_probe(self,mode,root=None,code=0,env=None):
  asset=dict(name='test.zip',url='https://github.com/CoolBeanApps/Jellyfin360/releases/download/v1.0.0/test.zip',size=len(Server.body),sha256=hashlib.sha256(Server.body).hexdigest());e=os.environ.copy();e.update(ASAN_OPTIONS='detect_leaks=0',JF360_TEST_ENDPOINT=self.endpoint);e.update(env or {})
  r=subprocess.run([str(self.exe),mode]+([str(root)] if root else []),input=json.dumps(asset),text=True,capture_output=True,env=e);self.assertEqual(r.returncode,code,r.stdout+r.stderr);self.assertNotIn('runtime error:',r.stderr);return r
 def test_catalog_and_no_jellyfin_authorization(self):
  self.assertEqual(json.loads(self.run_probe('catalog').stdout),[]);self.assertTrue(Server.seen)
  for headers in Server.seen:self.assertNotIn('Authorization',headers);self.assertNotIn('Cookie',headers);self.assertIn('Unofficial-JFin-360/',headers.get('User-Agent',''))
 def test_manifest_download_redirect_and_digest(self):
  self.assertEqual(self.run_probe('metadata').stdout.encode(),Server.body)
  self.assertEqual(len(Server.seen),2)
 def test_package_is_streamed_and_verified(self):
  with tempfile.TemporaryDirectory() as root:self.run_probe('download',root);self.assertEqual(pathlib.Path(root,'jf360-update/package.zip').read_bytes(),Server.body);self.assertFalse(pathlib.Path(root,'jf360-update/package.part').exists())
 def test_redirect_bodies_are_excluded_from_the_streaming_checksum(self):
  Server.mode='redirect-body'
  with tempfile.TemporaryDirectory() as root:self.run_probe('download',root);self.assertEqual(pathlib.Path(root,'jf360-update/package.zip').read_bytes(),Server.body)
 def test_same_size_corrupted_download_is_rejected_and_removed(self):
  Server.mode='corrupt'
  with tempfile.TemporaryDirectory() as root:
   result=self.run_probe('download',root,code=1);self.assertIn('checksum',result.stderr);self.assertFalse(pathlib.Path(root,'jf360-update/package.zip').exists());self.assertFalse(pathlib.Path(root,'jf360-update/package.part').exists())
 def test_unexpected_redirect_is_rejected(self):
  Server.mode='evil'
  with tempfile.TemporaryDirectory() as root:self.run_probe('download',root,code=1);self.assertFalse(pathlib.Path(root,'jf360-update/package.zip').exists())
 def test_oversized_and_short_downloads_leave_no_package(self):
  for mode in ['oversize','short']:
   Server.mode=mode
   with self.subTest(mode=mode),tempfile.TemporaryDirectory() as root:self.run_probe('download',root,code=1);self.assertFalse(pathlib.Path(root,'jf360-update/package.zip').exists());self.assertFalse(pathlib.Path(root,'jf360-update/package.part').exists())
 def test_cancelled_download_leaves_no_package(self):
  with tempfile.TemporaryDirectory() as root:self.run_probe('download',root,code=1,env={'JF360_CANCEL_AT':'1'});self.assertFalse(pathlib.Path(root,'jf360-update/package.zip').exists())
 def test_rate_limit_is_reported(self):
  Server.mode='rate';self.assertIn('limited',self.run_probe('catalog',code=1).stderr)
 def test_redirect_allowlist_excludes_credentials_and_other_hosts(self):
  for url in ['http://release-assets.githubusercontent.com/github-production-release-asset/file','https://api.github.com.evil.invalid/file','https://user@release-assets.githubusercontent.com/github-production-release-asset/file','https://release-assets.githubusercontent.com.evil.invalid/file','https://127.0.0.1/file']:
   r=subprocess.run([str(self.exe),'url',url],capture_output=True,text=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'));self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(r.stdout.strip(),'no')

 def test_end_to_end_release_download_and_install(self):
  import test_updates as core
  with tempfile.TemporaryDirectory() as d:
   root,files,old,keep,m=core.fixture(d);text=json.dumps(m).encode();package=(root/'jf360-update/package.zip').read_bytes();r=core.release(core.VERSION,True)
   r['assets'][0]=core.asset(core.VERSION,'Jellyfin360-Direct-Update.json',len(text),core.sha(text));r['assets'][1]=core.asset(core.VERSION,core.PACKAGE,len(package),core.sha(package))
   Server.catalog=json.dumps([r]).encode();Server.payloads={'Jellyfin360-Direct-Update.json':text,core.PACKAGE:package}
   self.run_probe('pipeline',d)
   for name,data in files.items():self.assertEqual((root/name).read_bytes(),data)
   for name,data in keep.items():self.assertEqual((root/name).read_bytes(),data)
   self.assertEqual(len(Server.seen),5)
   for headers in Server.seen:self.assertNotIn('Authorization',headers)
