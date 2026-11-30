#include "jellyfin360/UpdateHttp.h"
#include "jellyfin360/UpdateEngine.h"
#include <iostream>
#include <cstdlib>
using namespace JF360;using namespace JF360::Update;
struct P:Progress {unsigned calls;P():calls(0){}bool Report(const std::string&,unsigned,unsigned){++calls;const char* n=std::getenv("JF360_CANCEL_AT");return !n||calls!=(unsigned)std::atoi(n);}};
std::string Input(){std::string r,s;while(std::getline(std::cin,s))r+=s+'\n';return r;}
int main(int argc,char** argv){try{if(argc<2)return 2;std::string mode=argv[1];if(mode=="url"){std::cout<<(AllowedRedirect(argv[2])?"yes":"no")<<"\n";return 0;}Store s(argc>2?argv[2]:".");P p;Http http(s,p);if(mode=="catalog")std::cout<<http.Catalog(1);else if(mode=="pipeline"){Release r=SelectRelease(http.Catalog(1),Developer);if(!r.valid)throw std::runtime_error("No fixture release.");std::string text=http.Metadata(r.manifest);Manifest m=Manifest::Parse(text,&r);http.Download(r.package);StagePackage(s,m,p);MakeReady(s,m,text,std::string(64,'b'));InstallReady(s,p);FinalizeHelper(s);std::cout<<m.version;}else {Json j=Json::Parse(Input());Asset a;a.name=j["name"].Text();a.url=j["url"].Text();a.sha256=j["sha256"].Text();a.size=(unsigned)j["size"].Numeric();if(mode=="metadata")std::cout<<http.Metadata(a);else if(mode=="download")http.Download(a);else return 2;}return 0;}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
