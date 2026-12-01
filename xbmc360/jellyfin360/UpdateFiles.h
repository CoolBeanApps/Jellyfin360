// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "UpdateCore.h"
#include <cstdio>
#include "mbedtls/sha256.h"
namespace JF360 { namespace Update {
class Hash {
  mbedtls_sha256_context context;
  Hash(const Hash&); Hash& operator=(const Hash&);
public:
  Hash(); ~Hash();
  void Add(const void* bytes,size_t size);
  std::string Finish();
};
struct Progress {
  virtual ~Progress(){}
  virtual bool Report(const std::string& status,unsigned done,unsigned total)=0;
};
class Store {
  std::string root;
  Store(const Store&);Store& operator=(const Store&);
public:
  explicit Store(const std::string& base):root(base){}
  virtual ~Store(){}
  virtual void Event(const char*,const std::string&) {}
  std::string Full(const std::string& relative) const;
  bool Exists(const std::string& path) const;
  unsigned Size(const std::string& path) const;
  virtual unsigned long long FreeSpace() const;
  void Parents(const std::string& path);
  void Remove(const std::string& path);
  void Rename(const std::string& from,const std::string& to);
  void Copy(const std::string& from,const std::string& to,unsigned limit=MAX_PACKAGE);
  std::string Read(const std::string& path,unsigned limit=MAX_MANIFEST) const;
  void Write(const std::string& path,const std::string& data);
  void Atomic(const std::string& path,const std::string& data);
  std::string Checksum(const std::string& path,Progress* progress=NULL,const std::string& status="Checking",unsigned base=0,unsigned total=0) const;
  bool Matches(const std::string& path,const File& file,Progress* progress=NULL,const std::string& status="Checking",unsigned base=0,unsigned total=0) const;
};
struct NoProgress: Progress {bool Report(const std::string&,unsigned,unsigned){return true;}};
Settings LoadSettings(Store& store);
void SaveSettings(Store& store,const Settings& settings);
} }
