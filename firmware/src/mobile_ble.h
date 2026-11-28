#pragma once
#ifdef HEARVIS_BLE
#include "hud.h"
#include "protocol.h"
void mobileBegin(SoundGuardHUD& hud, HUDProtocolParser& parser);
void mobilePoll();
bool mobileOwnsDisplay();
#endif
