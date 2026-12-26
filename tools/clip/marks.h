#pragma once
// Put in front of a module's editor/ code when tools/record_clip.py records a demo without a script: "Look for" and what comes after it
// (the event list, the code) are text about the demo, so the clip ends where they start.
#include "mealkit/editor/ModuleDemo.h"
inline float g_clipEnd = 0.0f;
inline void markClipEnd() { g_clipEnd = ImGui::GetCursorScreenPos().y; }
#define lookFor(...) restarted(), markClipEnd()
