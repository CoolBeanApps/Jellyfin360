"""Handshake with the console's real TLS config, including CA-file and date validation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import os
import ssl
import subprocess
import tempfile
import threading
import unittest

R=Path(__file__).resolve().parents[1]
S=Path(os.environ.get('JF360_SOURCE_ROOT',R/'work/native'))


class XboxTLSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jf360-xbox-tls-')
        cls.out=Path(cls.temp.name)
        include=S/'libraries/libcurl/mbedTLS/include'
        # Use the checked-in Xbox config, not the host distro's TLS implementation.
        flags=['-std=c99','-O1','-D_POSIX_C_SOURCE=200809L',
               '-DMBEDTLS_CONFIG_FILE="mbedtls/config-xbox360.h"','-I'+str(include)]
        files=[p for p in (S/'libraries/libcurl/mbedTLS/library').glob('*.c') if p.name!='entropy_poll_xbox360.c']
        def compile_one(p):
            obj=cls.out/(p.stem+'.o')
            result=subprocess.run(['gcc',*flags,'-c',str(p),'-o',str(obj)],capture_output=True,text=True)
            if result.returncode:raise RuntimeError(result.stderr)
            return str(obj)
        with ThreadPoolExecutor(max_workers=4) as pool:objects=list(pool.map(compile_one,files))
        cls.exe=cls.out/'probe'
        result=subprocess.run(['gcc',*flags,str(R/'tests/xbox_tls_probe.c'),*objects,'-o',str(cls.exe)],capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stderr)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def certificate(self,expired=False):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes,serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')])
        now=datetime.now(timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=10))
              .not_valid_after(now+timedelta(days=-1 if expired else 1))
              .add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True)
              .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),critical=False)
              .sign(key,hashes.SHA256()))
        pem=cert.public_bytes(serialization.Encoding.PEM)
        crt=self.out/'server.pem';crt.write_bytes(pem)
        private=self.out/'server.key';private.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        return crt,private

    def check_tls(self,hostname='localhost',expired=False,wrong_ca=False,missing_ca=False):
        cert,key=self.certificate(expired)
        roots=self.out/'roots.pem'
        roots.write_bytes((R/'cacert.pem').read_bytes() if wrong_ca else cert.read_bytes())
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
        server=HTTPServer(('127.0.0.1',0),Handler)
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=context.maximum_version=ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert,key)
        server.socket=context.wrap_socket(server.socket,server_side=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            return subprocess.run([str(self.exe),str(self.out/'missing.pem' if missing_ca else roots),str(server.server_port),hostname],capture_output=True,text=True,timeout=15)
        finally:server.shutdown();server.server_close();thread.join()

    def test_tls12_loads_ca_bundle_and_verifies_hostname(self):
        result=self.check_tls();self.assertEqual(result.returncode,0,result.stderr);self.assertIn('TLSv1.2',result.stdout)
    def test_untrusted_server_is_rejected(self):self.assertNotEqual(self.check_tls(wrong_ca=True).returncode,0)
    def test_wrong_hostname_is_rejected(self):self.assertNotEqual(self.check_tls(hostname='wrong.example').returncode,0)
    def test_expired_certificate_is_rejected(self):self.assertNotEqual(self.check_tls(expired=True).returncode,0)
    def test_missing_ca_file_fails_without_disabling_verification(self):self.assertNotEqual(self.check_tls(missing_ca=True).returncode,0)
