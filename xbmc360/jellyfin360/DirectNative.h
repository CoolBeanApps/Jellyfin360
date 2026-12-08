// Copyright 2026 Cool Bean Apps. GPL-2.0-or-later.
#pragma once
#include "DirectClient.h"
namespace JF360 {
bool DirectFetch(const DirectConfig &config, const std::string &route, std::string &response,
                 std::string &error, long &status, long timeout, volatile long *cancel = NULL);
bool DirectLogin(const std::string &server, const std::string &user, const std::string &password,
                 const std::string &device, DirectConfig &result, std::string &error);
std::string MediaAuthorization(const std::string &url);
void DiscardNextPreparation(const DirectConfig &config,const std::string &session);
} // namespace JF360
