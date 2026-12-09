// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "DirectJson.h"
#include "Version.h"
#include <map>
#include <string>
#include <vector>

namespace JF360 { namespace Update {
const char PRODUCT[] = "jfin360-xbox360";
const char REPOSITORY[] = "CoolBeanApps/Jellyfin360";
const char MANIFEST_ASSET[] = "Unofficial-JFin-360-Update.json";
const unsigned MAX_PACKAGE = 256U * 1024 * 1024;
const unsigned MAX_UNPACKED = 512U * 1024 * 1024;
const unsigned MAX_MANIFEST = 2U * 1024 * 1024;
const unsigned MAX_FILES = 4096;

enum Channel { Official, Developer };
const char* ChannelId(Channel c);
const char* ChannelLabel(Channel c);
Channel ParseChannel(const std::string& s);
struct Version {
  unsigned major, minor, patch;
  std::vector<std::string> pre;
  std::string text;
  Version():major(0),minor(0),patch(0){}
  static Version Parse(const std::string& text);
  int Compare(const Version& other) const;
};
struct Asset {
  std::string name, url, sha256;
  unsigned size;
  Asset():size(0){}
};
struct Release {
  std::string id, version, notes;
  Channel channel;
  Asset manifest, package;
  bool valid;
  Release():channel(Official),valid(false){}
};
struct File {
  std::string path, sha256;
  unsigned size;
  File():size(0){}
};
struct Manifest {
  std::string version, packageSha256, archiveRoot, product;
  Channel channel;
  unsigned packageSize, unpackedSize;
  std::vector<File> files;
  Manifest():channel(Official),packageSize(0),unpackedSize(0){}
  static Manifest Parse(const std::string& text, const Release* expected = NULL);
};
struct Settings {
  Channel channel;
  bool autoCheck, autoInstall;
  std::string installedVersion,notifiedRelease;
  Settings():channel(ParseChannel(JF360_BUILD_CHANNEL)),autoCheck(true),autoInstall(false){}
  static Settings Parse(const std::string& text);
  std::string Dump() const;
};
std::string Lower(const std::string& s);
bool ValidHash(const std::string& s);
bool SafeManagedPath(const std::string& s);
bool DeferredHelper(const std::string& s);
std::string PackageName(const std::string& version);
bool AllowedDownload(const std::string& url);
bool AllowedApi(const std::string& url);
void CollectReleases(const std::string& json, Channel channel, std::vector<Release>& releases);
Release SelectRelease(const std::string& json, Channel channel, const Release& previous = Release());
bool Available(const Release& release, const std::string& installedVersion, Channel installedChannel, bool manualSwitch);
bool MayAutoInstall(const Release& release, const std::string& installedVersion, Channel installedChannel, const Settings& settings);
unsigned RequiredSpace(const Manifest& manifest);
} }
