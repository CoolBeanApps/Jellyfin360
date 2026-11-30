// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include <string>
#include <vector>
namespace JF360 {
inline int AdjacentLiveChannel(const std::vector<std::string>& channels, const std::string& current, int direction) {
  if (channels.size() < 2 || !direction) return -1;
  for (size_t n = 0; n < channels.size(); ++n) if (channels[n] == current)
    return direction < 0 ? (n ? (int)n - 1 : (int)channels.size() - 1)
                         : ((n + 1) % channels.size());
  return -1;
}
}
