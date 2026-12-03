// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#include "UpdateEngine.h"
#include <stdexcept>
namespace JF360 { namespace Update {
namespace {
const char JOURNAL[]="jf360-update/transaction.json";
const char COMMIT[]="jf360-update/commit.json";
const char FINALIZED[]="jf360-update/finalized.json";
const char READY[]="jf360-update/ready.json";
const char HELPER[]="Jellyfin360-Updater.xex";
void Need(bool b,const char* text){if(!b)throw std::runtime_error(text);}
std::string HashText(const std::string& t){Hash h;h.Add(t.data(),t.size());return h.Finish();}
std::string Num(unsigned n){std::ostringstream s;s<<n;return s.str();}
struct Original {bool existed;File file;Original():existed(false){}};
struct Plan {Manifest manifest;std::string text,nonce;std::vector<Original> originals;};
Plan ParsePlan(const std::string& text){Json j=Json::Parse(text);Need(j["format"].Text()=="1","Unsupported installer recovery data.");Plan p;p.nonce=j["nonce"].Text();Need(ValidHash(p.nonce),"Invalid installer transaction identity.");p.text=j["manifest"].Text();Need(HashText(p.text)==j["manifest_sha256"].Text(),"Installer recovery manifest is damaged.");p.manifest=Manifest::Parse(p.text);const Json& rows=j["originals"];Need(rows.kind==Json::Array&&rows.array.size()==p.manifest.files.size(),"Installer recovery file list is damaged.");for(size_t n=0;n<rows.array.size();++n){Original o;const Json& r=rows.array[n];Need(r["existed"].kind==Json::Boolean&&r["path"].Text()==p.manifest.files[n].path,"Installer recovery path is damaged.");o.existed=r["existed"].True();o.file.path=p.manifest.files[n].path;o.file.sha256=r["sha256"].Text();double size=r["size"].Numeric(-1);Need(size>=0&&size<=MAX_UNPACKED&&size==(unsigned)size,"Invalid recovery file size.");o.file.size=(unsigned)size;Need(o.existed?ValidHash(o.file.sha256):o.file.sha256.empty()&&o.file.size==0,"Invalid recovery checksum.");p.originals.push_back(o);}return p;}
Plan LoadPlan(Store& s){try{if(s.Exists(JOURNAL))return ParsePlan(s.Read(JOURNAL));}catch(const std::exception&){}if(s.Exists(std::string(JOURNAL)+".bak"))return ParsePlan(s.Read(std::string(JOURNAL)+".bak"));throw std::runtime_error("Installer recovery data is missing or damaged. Keep jf360-update for diagnosis.");}
bool Committed(Store& s,const Plan& p){try{if(!s.Exists(COMMIT))return false;Json j=Json::Parse(s.Read(COMMIT,4096));return j["format"].Text()=="1"&&j["nonce"].Text()==p.nonce&&j["manifest_sha256"].Text()==HashText(p.text);}catch(const std::exception&){return false;}}
std::string Backup(const File& f){return "jf360-update/backup/"+f.path;}
std::string Staged(const File& f){return "jf360-update/stage/"+f.path;}
void VerifyInstalled(Store& s,const Plan& p,bool allowDeferred,Progress* progress=NULL){unsigned done=0;for(size_t n=0;n<p.manifest.files.size();++n){const File& f=p.manifest.files[n];if(allowDeferred&&DeferredHelper(f.path)&&s.Matches(Staged(f),f))continue;Need(s.Matches(f.path,f,progress,"Checking installed "+f.path,done,p.manifest.unpackedSize),"Installed update files failed verification.");done+=f.size;}}
void DeleteJournal(Store& s){s.Remove(std::string(JOURNAL)+".bak");s.Remove(JOURNAL);s.Remove(std::string(JOURNAL)+".tmp");s.Remove(COMMIT);s.Remove(std::string(COMMIT)+".bak");s.Remove(std::string(COMMIT)+".tmp");s.Remove(FINALIZED);s.Remove(std::string(FINALIZED)+".bak");s.Remove(std::string(FINALIZED)+".tmp");}
void Rollback(Store& s,const Plan& p,Progress& progress){
 for(size_t n=p.manifest.files.size();n>0;--n){const File& f=p.manifest.files[n-1];const Original& o=p.originals[n-1];if(DeferredHelper(f.path))continue;
  // Recovery is never cancelled midway through restoring the previous app.
  progress.Report("Restoring "+f.path,(unsigned)(p.manifest.files.size()-n),(unsigned)p.manifest.files.size());
  if(o.existed){if(s.Exists(Backup(f))){Need(s.Matches(Backup(f),o.file),"A backup is damaged. Keep jf360-update for manual recovery.");if(s.Exists(f.path)){Need(s.Matches(f.path,f)||s.Matches(f.path,o.file),"An application file changed during recovery; it was left untouched.");s.Remove(f.path);}s.Rename(Backup(f),f.path);}else Need(s.Matches(f.path,o.file),"A previous file cannot be recovered automatically. Keep jf360-update.");}
  else if(s.Exists(f.path)){Need(s.Matches(f.path,f),"An application file changed during recovery; it was left untouched.");s.Remove(f.path);}
 }
 s.Remove(READY);s.Remove(std::string(READY)+".bak");s.Remove(std::string(READY)+".tmp");DeleteJournal(s);
}
}
// The payload is verified against the build report before creating a temporary launcher.
void PrepareInstaller(Store& storage){
 if(!storage.Exists("system/jf360-installer.bin")){if(!storage.Exists("Jellyfin360-Updater.xex"))throw std::runtime_error("Recovery installer is missing.");return;}
 Json build=Json::Parse(storage.Read("build.json",65536));std::string hash=build["helper_sha256"].Text();
 if(!ValidHash(hash)||storage.Checksum("system/jf360-installer.bin")!=hash)throw std::runtime_error("Installer payload failed checksum verification.");
 ValidateExecutable(storage,"system/jf360-installer.bin");
 storage.Copy("system/jf360-installer.bin","Jellyfin360-Updater.xex.tmp",8*1024*1024);
 if(storage.Checksum("Jellyfin360-Updater.xex.tmp")!=hash)throw std::runtime_error("Could not save the temporary installer.");
 storage.Remove("Jellyfin360-Updater.xex");storage.Rename("Jellyfin360-Updater.xex.tmp","Jellyfin360-Updater.xex");
}
bool HasTransaction(Store& s){return s.Exists(JOURNAL)||s.Exists(std::string(JOURNAL)+".bak");}
bool NeedsRecovery(Store& s){if(!HasTransaction(s))return false;Plan p=LoadPlan(s);return !Committed(s,p);}
void Recover(Store& s,Progress& progress){if(!HasTransaction(s))return;Plan p=LoadPlan(s);if(Committed(s,p)){VerifyInstalled(s,p,true);return;}Rollback(s,p,progress);}
void FinalizeHelper(Store& s){if(!HasTransaction(s))return;Plan p=LoadPlan(s);Need(Committed(s,p),"An interrupted update must be recovered first.");
 // A completed transaction is checked once. Healthy later boots must not rehash every texture/font.
 try{if(s.Exists(FINALIZED)){Json done=Json::Parse(s.Read(FINALIZED,4096));if(done["nonce"].Text()==p.nonce&&done["manifest_sha256"].Text()==HashText(p.text))return;}}catch(const std::exception&){}
 const File* helper=NULL;const Original* old=NULL;for(size_t n=0;n<p.manifest.files.size();++n)if(DeferredHelper(p.manifest.files[n].path)){helper=&p.manifest.files[n];old=&p.originals[n];break;}if(!helper){VerifyInstalled(s,p,false);Json done(Json::Object);done["nonce"]=Json(p.nonce);done["manifest_sha256"]=Json(HashText(p.text));s.Atomic(FINALIZED,done.Dump());s.Remove(HELPER);return;}
 Need(old!=NULL,"Installer helper metadata is missing.");
 try{if(s.Exists(FINALIZED)){Json done=Json::Parse(s.Read(FINALIZED,4096));if(done["nonce"].Text()==p.nonce&&s.Matches(HELPER,*helper))return;}}catch(const std::exception&){}
 if(!s.Matches(HELPER,*helper)){
  Need(s.Matches(Staged(*helper),*helper),"The new installer helper is missing. Keep the update folder.");
  if(s.Exists(HELPER)){Need(!old->existed||s.Matches(HELPER,old->file),"The installer helper changed unexpectedly.");if(!s.Exists(Backup(*helper)))s.Rename(HELPER,Backup(*helper));else{s.Remove(HELPER);}}
  s.Rename(Staged(*helper),HELPER);
 }
 VerifyInstalled(s,p,false);Json done(Json::Object);done["nonce"]=Json(p.nonce);done["manifest_sha256"]=Json(HashText(p.text));s.Atomic(FINALIZED,done.Dump());
}
void BeginStaging(Store& s){if(HasTransaction(s)){Plan p=LoadPlan(s);Need(Committed(s,p),"Recover the interrupted update before downloading another.");FinalizeHelper(s);for(size_t n=0;n<p.manifest.files.size();++n){s.Remove(Backup(p.manifest.files[n]));s.Remove(Staged(p.manifest.files[n]));s.Remove(StagingTemporaryPath(p.manifest.files[n]));}DeleteJournal(s);}s.Remove(READY);s.Remove(std::string(READY)+".bak");s.Remove(std::string(READY)+".tmp");}
void MakeReady(Store& s,const Manifest& manifest,const std::string& text,const std::string& nonce){Need(!HasTransaction(s),"A previous update still needs recovery.");Need(ValidHash(nonce),"Invalid update transaction identity.");Manifest checked=Manifest::Parse(text);Need(checked.version==manifest.version&&checked.packageSha256==manifest.packageSha256,"Staged update metadata changed.");Json j(Json::Object);j["format"]=Json::Num("1");j["manifest_sha256"]=Json(HashText(text));j["nonce"]=Json(nonce);s.Atomic("jf360-update/manifest.json",text);s.Atomic(READY,j.Dump());}
bool HasReady(Store& s){return s.Exists(READY);}
void QueuePackage(Store& s,const Manifest& manifest,const std::string& text,const std::string& nonce){
 Need(!HasTransaction(s),"A previous update still needs recovery.");Need(ValidHash(nonce),"Invalid update transaction identity.");Manifest checked=Manifest::Parse(text);
 Need(checked.version==manifest.version&&checked.packageSha256==manifest.packageSha256&&s.Size("jf360-update/package.zip")==checked.packageSize,"Downloaded update metadata changed.");
 Json ready(Json::Object);ready["format"]=Json::Num("2");ready["manifest_sha256"]=Json(HashText(text));ready["nonce"]=Json(nonce);
 s.Atomic("jf360-update/manifest.json",text);s.Atomic(READY,ready.Dump());
}
void InstallReady(Store& s,Progress& progress){
 Need(!HasTransaction(s),"Recover the interrupted update before installing another.");Json ready=Json::Parse(s.Read(READY,4096));Need((ready["format"].Text()=="1"||ready["format"].Text()=="2")&&ValidHash(ready["nonce"].Text()),"Invalid staged update identity.");std::string text=s.Read("jf360-update/manifest.json");Need(HashText(text)==ready["manifest_sha256"].Text(),"Staged update manifest changed.");Manifest m=Manifest::Parse(text);if(ready["format"].Text()=="2")StagePackage(s,m,progress);else ValidateStaged(s,m,progress);Need(s.Exists(HELPER),"The Xbox update helper is missing.");
 Json j(Json::Object);j["format"]=Json::Num("1");j["manifest"]=Json(text);j["manifest_sha256"]=Json(HashText(text));j["nonce"]=ready["nonce"];j["originals"]=Json(Json::Array);
 unsigned saved=0;for(size_t n=0;n<m.files.size();++n){const File& f=m.files[n];Need(progress.Report("Preparing recovery copy for "+f.path,saved,m.unpackedSize),"Update cancelled.");Json row(Json::Object);bool exists=s.Exists(f.path);row["path"]=Json(f.path);row["existed"]=Json::Bool(exists);row["sha256"]=Json(exists?s.Checksum(f.path,&progress,"Checking previous "+f.path):"");row["size"]=Json::Num(exists?Num(s.Size(f.path)):"0");j["originals"].array.push_back(row);saved+=f.size;}
 // This complete write-ahead plan is durable before any live application rename.
 const std::string planText=j.Dump();Need(planText.size()<=MAX_MANIFEST,"Installer recovery plan is too large.");s.Atomic(JOURNAL,planText);s.Copy(JOURNAL,std::string(JOURNAL)+".bak",MAX_MANIFEST);Plan p=ParsePlan(j.Dump());
 try{
  for(size_t n=0;n<m.files.size();++n){const File& f=m.files[n];if(DeferredHelper(f.path))continue;Need(progress.Report("Installing "+f.path,(unsigned)n,(unsigned)m.files.size()),"Update cancelled.");const Original& old=p.originals[n];if(old.existed&&old.file.size==f.size&&old.file.sha256==f.sha256)continue;if(s.Exists(f.path))s.Rename(f.path,Backup(f));s.Rename(Staged(f),f.path);}
  VerifyInstalled(s,p,true,&progress);Json committed(Json::Object);committed["format"]=Json::Num("1");committed["nonce"]=Json(p.nonce);committed["manifest_sha256"]=Json(HashText(text));s.Atomic(COMMIT,committed.Dump());
 }catch(const std::exception&){Rollback(s,p,progress);throw;}
 // The running helper is replaced by the new main app on its next startup.
 s.Remove(READY);s.Remove(std::string(READY)+".bak");s.Remove(std::string(READY)+".tmp");
}
} }
