// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <cctype>
#include <cstdlib>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace JF360 {
// Numbers retain their decimal spelling: Jellyfin tick counts exceed 32 bits.
class Json {
public:
  enum Kind { Null, String, Number, Boolean, Object, Array } kind;
  std::string value;
  std::map<std::string, Json> object;
  std::vector<Json> array;
  Json() : kind(Null) {}
  explicit Json(Kind k) : kind(k) {}
  explicit Json(const std::string &s) : kind(String), value(s) {}
  explicit Json(const char *s) : kind(String), value(s) {}
  static Json Num(const std::string &s) {
    Json j(Number);
    j.value = s;
    return j;
  }
  static Json Bool(bool b) {
    Json j(Boolean);
    j.value = b ? "true" : "false";
    return j;
  }
  const Json &operator[](const std::string &key) const {
    std::map<std::string, Json>::const_iterator i = object.find(key);
    if (i == object.end() && !key.empty()) {
      std::string camel = key;
      camel[0] = (char)std::tolower((unsigned char)camel[0]);
      i = object.find(camel);
    }
    if (i != object.end())
      return i->second;
    static const Json missing;
    return missing;
  }
  Json &operator[](const std::string &key) {
    kind = Object;
    std::map<std::string, Json>::iterator i = object.find(key);
    if (i == object.end() && !key.empty()) {
      std::string camel = key;
      camel[0] = (char)std::tolower((unsigned char)camel[0]);
      i = object.find(camel);
    }
    return i == object.end() ? object[key] : i->second;
  }
  std::string Text(const std::string &fallback = "") const {
    return kind == String || kind == Number || kind == Boolean ? value : fallback;
  }
  double Numeric(double fallback = 0) const {
    return kind == Number ? std::strtod(value.c_str(), NULL) : fallback;
  }
  bool True() const { return kind == Boolean && value == "true"; }
  static std::string Quote(const std::string &s) {
    const char *hex = "0123456789abcdef";
    std::string out = "\"";
    for (size_t i = 0; i < s.size(); ++i) {
      unsigned char c = (unsigned char)s[i];
      if (c == '\"' || c == '\\') {
        out += '\\';
        out += (char)c;
      } else if (c < 32) {
        out += "\\u00";
        out += hex[c >> 4];
        out += hex[c & 15];
      } else
        out += (char)c;
    }
    return out + '\"';
  }
  std::string Dump() const {
    if (kind == Null)
      return "null";
    if (kind == String)
      return Quote(value);
    if (kind == Number || kind == Boolean)
      return value;
    std::string out = kind == Object ? "{" : "[";
    bool first = true;
    if (kind == Object) {
      for (std::map<std::string, Json>::const_iterator i = object.begin(); i != object.end(); ++i) {
        if (!first)
          out += ',';
        first = false;
        out += Quote(i->first) + ":" + i->second.Dump();
      }
    } else
      for (size_t i = 0; i < array.size(); ++i) {
        if (i)
          out += ',';
        out += array[i].Dump();
      }
    return out + (kind == Object ? "}" : "]");
  }
  static Json Parse(const std::string &s);
};

class JsonReader {
  const std::string &s;
  size_t p, nodes;
  void Fail() { throw std::runtime_error("Jellyfin returned invalid or oversized JSON."); }
  void Space() {
    while (p < s.size() && (s[p] == ' ' || s[p] == '\t' || s[p] == '\r' || s[p] == '\n'))
      ++p;
  }
  unsigned Hex4() {
    unsigned v = 0;
    for (int i = 0; i < 4; ++i) {
      if (p >= s.size())
        Fail();
      unsigned char c = s[p++];
      v *= 16;
      if (c >= '0' && c <= '9')
        v += c - '0';
      else if (c >= 'a' && c <= 'f')
        v += c - 'a' + 10;
      else if (c >= 'A' && c <= 'F')
        v += c - 'A' + 10;
      else
        Fail();
    }
    return v;
  }
  static void Utf8(std::string &o, unsigned v) {
    if (v < 128)
      o += (char)v;
    else if (v < 2048) {
      o += (char)(192 | (v >> 6));
      o += (char)(128 | (v & 63));
    } else if (v < 65536) {
      o += (char)(224 | (v >> 12));
      o += (char)(128 | ((v >> 6) & 63));
      o += (char)(128 | (v & 63));
    } else {
      o += (char)(240 | (v >> 18));
      o += (char)(128 | ((v >> 12) & 63));
      o += (char)(128 | ((v >> 6) & 63));
      o += (char)(128 | (v & 63));
    }
  }
  std::string Str() {
    if (p >= s.size() || s[p++] != '\"')
      Fail();
    std::string out;
    while (p < s.size()) {
      unsigned char c = s[p++];
      if (c == '\"')
        return out;
      if (c < 32)
        Fail();
      if (c != '\\') {
        out += (char)c;
        continue;
      }
      if (p >= s.size())
        Fail();
      c = s[p++];
      switch (c) {
      case '\"':
      case '\\':
      case '/':
        out += (char)c;
        break;
      case 'b':
        out += '\b';
        break;
      case 'f':
        out += '\f';
        break;
      case 'n':
        out += '\n';
        break;
      case 'r':
        out += '\r';
        break;
      case 't':
        out += '\t';
        break;
      case 'u': {
        unsigned v = Hex4();
        if (v >= 0xd800 && v <= 0xdbff) {
          if (p + 2 > s.size() || s[p++] != '\\' || s[p++] != 'u')
            Fail();
          unsigned low = Hex4();
          if (low < 0xdc00 || low > 0xdfff)
            Fail();
          v = 0x10000 + ((v - 0xd800) << 10) + (low - 0xdc00);
        } else if (v >= 0xdc00 && v <= 0xdfff)
          Fail();
        if (!v)
          Fail();
        Utf8(out, v);
        break;
      }
      default:
        Fail();
      }
    }
    Fail();
    return out;
  }
  Json Read(unsigned depth) {
    if (depth > 48 || ++nodes > 60000)
      Fail();
    Space();
    if (p >= s.size())
      Fail();
    char c = s[p];
    if (c == '\"')
      return Json(Str());
    if (c == '{' || c == '[') {
      ++p;
      Json out(c == '{' ? Json::Object : Json::Array);
      Space();
      char end = c == '{' ? '}' : ']';
      if (p < s.size() && s[p] == end) {
        ++p;
        return out;
      }
      for (;;) {
        Space();
        std::string key;
        if (c == '{') {
          key = Str();
          Space();
          if (p >= s.size() || s[p++] != ':')
            Fail();
          if (out.object.count(key))
            Fail();
        }
        Json v = Read(depth + 1);
        if (c == '{')
          out.object[key] = v;
        else
          out.array.push_back(v);
        Space();
        if (p >= s.size())
          Fail();
        char sep = s[p++];
        if (sep == end)
          return out;
        if (sep != ',')
          Fail();
      }
    }
    if (s.compare(p, 4, "true") == 0) {
      p += 4;
      return Json::Bool(true);
    }
    if (s.compare(p, 5, "false") == 0) {
      p += 5;
      return Json::Bool(false);
    }
    if (s.compare(p, 4, "null") == 0) {
      p += 4;
      return Json();
    }
    size_t begin = p;
    if (c == '-')
      ++p;
    if (p >= s.size())
      Fail();
    if (s[p] == '0')
      ++p;
    else {
      if (s[p] < '1' || s[p] > '9')
        Fail();
      while (p < s.size() && s[p] >= '0' && s[p] <= '9')
        ++p;
    }
    if (p < s.size() && s[p] == '.') {
      ++p;
      size_t digits = p;
      while (p < s.size() && s[p] >= '0' && s[p] <= '9')
        ++p;
      if (digits == p)
        Fail();
    }
    if (p < s.size() && (s[p] == 'e' || s[p] == 'E')) {
      ++p;
      if (p < s.size() && (s[p] == '+' || s[p] == '-'))
        ++p;
      size_t digits = p;
      while (p < s.size() && s[p] >= '0' && s[p] <= '9')
        ++p;
      if (digits == p)
        Fail();
    }
    return Json::Num(s.substr(begin, p - begin));
  }

public:
  explicit JsonReader(const std::string &text) : s(text), p(0), nodes(0) {}
  Json Parse() {
    if (s.size() > 2 * 1024 * 1024)
      Fail();
    Json j = Read(0);
    Space();
    if (p != s.size())
      Fail();
    return j;
  }
};
inline Json Json::Parse(const std::string &s) { return JsonReader(s).Parse(); }
} // namespace JF360
