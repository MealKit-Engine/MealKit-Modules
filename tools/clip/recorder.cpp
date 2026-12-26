// Runs a module's editor demo off-screen with a scripted mouse and writes raw RGB frames to stdout.
//   recorder <module> <width> <height> <fps> <fluent icon ttf> <script file>
// Script, one step a line: wait s | move x y s | down | up | click | rclick | wheel n | record (frames before it are not
// written). tools/record_clip.py builds and runs it; "crop" lines are for that script and are skipped here
// A script of the one line "auto" finds the demo's controls and uses some of them; the rows worth keeping are printed as "crop top bottom".
#include "marks.h"
#include "mealkit/game/ModuleWindow.h"
#include "mealkit/editor/ImGuiLayer.h"
#include <imgui.h>
#include <imgui_internal.h>
#include <mkkit/Fonts.h>
#include <mkkit/Style.h>
#include <mkkit/Tokens.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <vector>

struct Item { ImVec2 min, max; };

// The controls under a grid of mouse positions, without the demo's own clock row at the top and what comes after its "Look for"
static std::vector<Item> findItems(const std::map<ImGuiID, Item>& found, float& top) {
    std::vector<Item> items;
    for (const auto& [id, i] : found) items.push_back(i);
    std::sort(items.begin(), items.end(), [](const Item& a, const Item& b) { return a.min.y != b.min.y ? a.min.y < b.min.y : a.min.x < b.min.x; });
    top = 0.0f;
    if (items.empty()) return items;
    const float row = items[0].min.y;
    for (const Item& i : items) if (i.min.y < row + 8.0f) top = std::max(top, std::min(i.max.y, row + 40.0f) + 8.0f);
    std::erase_if(items, [&](const Item& i) { return i.min.y < row + 8.0f || i.max.x - i.min.x < 8.0f || (g_clipEnd > 0.0f && i.min.y >= g_clipEnd); });
    return items;
}

struct Target { int w, h; std::vector<float> px; };

static void triangle(Target& t, const ImDrawVert& a, const ImDrawVert& b0, const ImDrawVert& c0, const ImVec4& clip, const ImTextureData* tex) {
    const ImDrawVert *b = &b0, *c = &c0;
    const auto fix = [](float v) { return (long long)std::lround(v * 256.0f); };
    long long ax = fix(a.pos.x), ay = fix(a.pos.y), bx = fix(b->pos.x), by = fix(b->pos.y), cx = fix(c->pos.x), cy = fix(c->pos.y);
    long long area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (!area) return;
    if (area < 0) { std::swap(b, c); std::swap(bx, cx); std::swap(by, cy); area = -area; }
    const int x0 = std::max({(int)std::floor(std::min({a.pos.x, b->pos.x, c->pos.x})), (int)clip.x, 0}), x1 = std::min({(int)std::ceil(std::max({a.pos.x, b->pos.x, c->pos.x})), (int)clip.z, t.w});
    const int y0 = std::max({(int)std::floor(std::min({a.pos.y, b->pos.y, c->pos.y})), (int)clip.y, 0}), y1 = std::min({(int)std::ceil(std::max({a.pos.y, b->pos.y, c->pos.y})), (int)clip.w, t.h});
    const auto edge = [](long long px, long long py, long long qx, long long qy, long long x, long long y) { return (qx - px) * (y - py) - (qy - py) * (x - px); };
    const auto topLeft = [](long long px, long long py, long long qx, long long qy) { return (py == qy && qx > px) || qy < py; };
    const int ea = topLeft(bx, by, cx, cy) ? 0 : 1, eb = topLeft(cx, cy, ax, ay) ? 0 : 1, ec = topLeft(ax, ay, bx, by) ? 0 : 1;
    const auto ch = [](ImU32 v, int s) { return (float)((v >> s) & 255) / 255.0f; };
    for (int y = y0; y < y1; ++y)
        for (int x = x0; x < x1; ++x) {
            const long long sx = x * 256 + 128, sy = y * 256 + 128;
            const long long wa = edge(bx, by, cx, cy, sx, sy), wb = edge(cx, cy, ax, ay, sx, sy), wc = edge(ax, ay, bx, by, sx, sy);
            if (wa < ea || wb < eb || wc < ec) continue;
            const float fa = (float)wa / (float)area, fb = (float)wb / (float)area, fc = (float)wc / (float)area;
            float col[4];
            for (int k = 0; k < 4; ++k) col[k] = fa * ch(a.col, k * 8) + fb * ch(b->col, k * 8) + fc * ch(c->col, k * 8);
            if (tex) {
                const float u = (fa * a.uv.x + fb * b->uv.x + fc * c->uv.x) * (float)tex->Width - 0.5f, v = (fa * a.uv.y + fb * b->uv.y + fc * c->uv.y) * (float)tex->Height - 0.5f;
                const int iu = (int)std::floor(u), iv = (int)std::floor(v);
                float s[4] = {};
                for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
                    const float w = (i ? u - (float)iu : 1 - u + (float)iu) * (j ? v - (float)iv : 1 - v + (float)iv);
                    const unsigned char* p = tex->Pixels + (std::clamp(iv + j, 0, tex->Height - 1) * tex->Width + std::clamp(iu + i, 0, tex->Width - 1)) * tex->BytesPerPixel;
                    for (int k = 0; k < 4; ++k) s[k] += w * (tex->BytesPerPixel == 4 ? (float)p[k] / 255.0f : k == 3 ? (float)p[0] / 255.0f : 1.0f);
                }
                for (int k = 0; k < 4; ++k) col[k] *= s[k];
            }
            float* d = &t.px[(size_t)(y * t.w + x) * 3];
            for (int k = 0; k < 3; ++k) d[k] += (col[k] - d[k]) * col[3];
        }
}

int main(int argc, char** argv) {
    if (argc < 7) return 2;
    Target t{std::atoi(argv[2]), std::atoi(argv[3]), {}};
    const float dt = 1.0f / (float)std::atof(argv[4]);
    const mealkit::game::ModuleWindow* demo = nullptr;
    for (const auto& w : mealkit::game::moduleWindows()) if (w.demo && !std::strcmp(w.module, argv[1])) demo = &w;
    if (!demo) { std::fprintf(stderr, "no demo %s\n", argv[1]); return 1; }
    ImGui::CreateContext();
    ImGuiIO& io = ImGui::GetIO();
    io.IniFilename = nullptr;
    io.BackendFlags |= ImGuiBackendFlags_RendererHasTextures | ImGuiBackendFlags_RendererHasVtxOffset;
    io.DisplaySize = ImVec2((float)t.w, (float)t.h);
    io.DeltaTime = dt;
    mkkit::applyStyle(1.0f);
    if (!mkkit::loadFonts(argv[5], mkkit::tokens::kBody).icons) std::fprintf(stderr, "no icon font\n");

    std::ifstream in(argv[6]);
    std::string line;
    ImVec2 mouse(-50, -50);
    bool record = false, down = false, still = false; // still: the demo's clock stands
    float ring = 0.0f;
    std::vector<unsigned char> out((size_t)(t.w * t.h) * 3);
    const auto frame = [&] {
        io.AddMousePosEvent(mouse.x, mouse.y);
        ImGui::NewFrame();
        ImGui::SetNextWindowPos({0, 0});
        ImGui::SetNextWindowSize(io.DisplaySize);
        ImGui::Begin("demo", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoMove);
        mealkit::game::ModuleWindowContext context;
        context.dt = still ? 0.0f : dt;
        demo->draw(context);
        ImGui::End();
        ImDrawList* top = ImGui::GetForegroundDrawList();
        if (down) ring = 1.0f; else ring = std::max(0.0f, ring - dt * 3.0f);
        if (ring > 0.0f) top->AddCircleFilled(mouse, 13.0f, IM_COL32(255, 176, 77, (int)(150 * ring)));
        const ImVec2 arrow[] = {{0, 0}, {0, 16}, {3.8f, 12.6f}, {6.2f, 18}, {8.8f, 16.9f}, {6.4f, 11.6f}, {11.4f, 11.4f}};
        ImVec2 pts[7];
        for (int i = 0; i < 7; ++i) pts[i] = ImVec2(mouse.x + arrow[6 - i].x, mouse.y + arrow[6 - i].y); // clockwise, as the fill needs
        top->AddConcavePolyFilled(pts, 7, IM_COL32_WHITE);
        top->AddPolyline(pts, 7, IM_COL32(0, 0, 0, 255), ImDrawFlags_Closed, 1.3f);
        ImGui::Render();
        ImDrawData* data = ImGui::GetDrawData();
        if (data->Textures) for (ImTextureData* tex : *data->Textures) {
            if (tex->Status == ImTextureStatus_WantDestroy) { tex->SetTexID(ImTextureID_Invalid); tex->SetStatus(ImTextureStatus_Destroyed); }
            else if (tex->Status != ImTextureStatus_OK && tex->Status != ImTextureStatus_Destroyed) { tex->SetTexID((ImTextureID)(intptr_t)tex); tex->SetStatus(ImTextureStatus_OK); }
        }
        if (!record) return;
        t.px.assign((size_t)(t.w * t.h) * 3, 0.0f);
        for (ImDrawList* list : data->CmdLists)
            for (const ImDrawCmd& cmd : list->CmdBuffer) {
                if (cmd.UserCallback) continue;
                const ImTextureData* tex = (const ImTextureData*)(intptr_t)cmd.GetTexID();
                for (unsigned i = 0; i + 2 < cmd.ElemCount; i += 3) {
                    const auto v = [&](unsigned k) -> const ImDrawVert& { return list->VtxBuffer[(int)(cmd.VtxOffset + list->IdxBuffer[(int)(cmd.IdxOffset + i + k)])]; };
                    triangle(t, v(0), v(1), v(2), cmd.ClipRect, tex);
                }
            }
        for (size_t i = 0; i < out.size(); ++i) out[i] = (unsigned char)std::clamp(t.px[i] * 255.0f + 0.5f, 0.0f, 255.0f);
        std::fwrite(out.data(), 1, out.size(), stdout);
    };
    const auto button = [&](int b, bool on) { io.AddMouseButtonEvent(b, on); down = on; frame(); };
    std::stringstream steps;
    steps << in.rdbuf();
    if (steps.str().rfind("auto", 0) == 0) {
        std::map<ImGuiID, Item> found;
        still = true;
        for (int i = 0; i < 3; ++i) frame();
        for (float y = 4; y < (float)t.h; y += 8)
            for (float x = 4; x < (float)t.w; x += 8) {
                mouse = ImVec2(x, y);
                frame();
                const ImGuiID id = ImGui::GetCurrentContext()->HoveredId;
                if (!id) continue;
                const auto [at, first] = found.try_emplace(id, Item{mouse, mouse});
                at->second.min = ImVec2(std::min(at->second.min.x, x), std::min(at->second.min.y, y));
                at->second.max = ImVec2(std::max(at->second.max.x, x), std::max(at->second.max.y, y));
            }
        mouse = ImVec2(-50, -50);
        frame();
        still = false;
        float top = 0.0f;
        std::vector<Item> items = findItems(found, top);
        float bottom = g_clipEnd;
        if (bottom <= 0.0f) for (const Item& i : items) bottom = std::max(bottom, i.max.y + 16.0f);
        bottom = std::min(bottom <= top + 60.0f ? (float)t.h : bottom, (float)t.h);
        std::fprintf(stderr, "crop %d %d\n", (int)top, (int)bottom);

        std::ostringstream path;
        path << "move " << t.w * 0.45f << ' ' << (top + bottom) * 0.5f << " 0\nwait 0.6\nrecord\nwait 0.5\n";
        size_t use = 6;
        // A canvas (more than an eighth of the picture) is where the demo happens: cross it and click in it
        const float area = (float)t.w * (bottom - top);
        const auto big = [&](const Item& i) { return (i.max.x - i.min.x) * (std::min(i.max.y, bottom) - i.min.y) > area / 8.0f; };
        for (const Item& i : items) {
            if (!big(i)) continue;
            const auto at = [&](float x, float y) { path << "move " << i.min.x + (i.max.x - i.min.x) * x << ' ' << i.min.y + (std::min(i.max.y, bottom) - i.min.y) * y << " 0.7\n"; };
            at(0.3f, 0.35f); path << "wait 0.2\n"; at(0.65f, 0.4f); path << "click\nwait 0.5\n"; at(0.5f, 0.7f); path << "click\nwait 0.4\n";
            use = 4;
            break;
        }
        std::erase_if(items, big);
        // Spread over the list, so not only the first group of settings is used
        const size_t n = std::min(use, items.size());
        for (size_t k = 0; k < (n < 3 ? n * 3 : n); ++k) { // a demo with one button is pressed three times
            const Item& i = items[k % n * items.size() / n];
            path << "move " << (i.min.x + i.max.x) * 0.5f << ' ' << (i.min.y + std::min(i.max.y, bottom)) * 0.5f << " 0.45\nclick\nwait 0.5\n";
        }
        path << "wait " << (n ? 0.6f : 4.0f) << '\n';
        steps.str(path.str());
        steps.clear();
    }
    while (std::getline(steps, line)) {
        std::istringstream s(line);
        std::string what;
        float x = 0, y = 0, z = 0;
        s >> what >> x >> y >> z;
        if (what == "record") record = true;
        else if (what == "wait") for (int i = 0; i < std::lround(x / dt); ++i) frame();
        else if (what == "move") {
            const ImVec2 from = mouse;
            const int n = std::max(1, (int)std::lround(z / dt));
            for (int i = 1; i <= n; ++i) {
                const float k = (float)i / (float)n, e = k * k * (3 - 2 * k);
                mouse = ImVec2(from.x + (x - from.x) * e, from.y + (y - from.y) * e);
                frame();
            }
        }
        else if (what == "down") button(0, true);
        else if (what == "up") button(0, false);
        else if (what == "click") { button(0, true); frame(); button(0, false); }
        else if (what == "rclick") { button(1, true); frame(); button(1, false); }
        else if (what == "wheel") { io.AddMouseWheelEvent(0, x); frame(); }
    }
    return 0;
}
