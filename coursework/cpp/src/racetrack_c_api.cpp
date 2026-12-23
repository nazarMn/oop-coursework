#include "racetrack_c_api.h"
#include "AIPlanner.hpp"
#include <string>
#include <exception>

using namespace rt;
static thread_local std::string g_err;

namespace {
struct RaceHandle { const Track* track; RaceState state; std::vector<int> types; };
}

extern "C" {
const char* rt_last_error(void) { return g_err.c_str(); }

RtTrack rt_track_create(int w, int h, const char* map) {
    try { return new Track(w, h, map ? map : ""); }
    catch (const std::exception& e) { g_err = e.what(); return nullptr; }
}
void rt_track_destroy(RtTrack t) { delete static_cast<Track*>(t); }
int rt_track_cell(RtTrack t, int x, int y) {
    auto* tr = static_cast<Track*>(t);
    return tr->inside(x, y) ? int(tr->at(x, y)) : 0;
}

RtRace rt_race_create(RtTrack t, const int* types, int count) {
    try {
        std::vector<int> v(types, types + count);
        auto* tr = static_cast<Track*>(t);
        return new RaceHandle{tr, RaceState(*tr, v), v};
    } catch (const std::exception& e) { g_err = e.what(); return nullptr; }
}
void rt_race_destroy(RtRace r) { delete static_cast<RaceHandle*>(r); }
int rt_race_turn(RtRace r) { return static_cast<RaceHandle*>(r)->state.currentTurn(); }
int rt_race_finished(RtRace r) { return static_cast<RaceHandle*>(r)->state.allFinished(); }

int rt_get_car(RtRace r, int i, RtCarInfo* out) {
    auto* h = static_cast<RaceHandle*>(r);
    if (i < 0 || i >= h->state.carCount() || !out) return 0;
    const CarState& c = h->state.car(i);
    *out = {c.pos.x, c.pos.y, c.vel.x, c.vel.y, c.steps, c.crashes, c.finished, h->types[i], c.vehicle->maxSpeed()};
    return 1;
}

int rt_apply_move(RtRace r, int car, int ax, int ay) {
    return int(static_cast<RaceHandle*>(r)->state.applyMove(car, {ax, ay}));
}

void rt_move_options(RtRace r, int car, int* mask) {
    auto* h = static_cast<RaceHandle*>(r);
    for (int i = 0; i < 9; ++i) mask[i] = 0;
    const CarState& c = h->state.car(car);
    for (Vec2 a : h->state.legalAccelerations(car)) {
        Vec2 nv = c.vel + a;
        auto tr = h->state.physics().trace(c.pos, c.pos + nv);
        mask[(a.y + 1) * 3 + (a.x + 1)] = tr.outcome == MoveOutcome::Crash ? 2 : 1;
    }
}

int rt_ai_move(RtRace r, int car, int strategy, int* ax, int* ay) {
    auto* h = static_cast<RaceHandle*>(r);
    auto strat = AIStrategy::create(strategy);
    AIPlanner p(h->state, car, *strat);
    Vec2 a;
    bool ok = p.bestAcceleration(a);
    *ax = a.x; *ay = a.y;
    return ok ? p.expandedNodes() : -1;
}

int rt_ai_plan(RtRace r, int car, int strategy, int* xy, int maxPts) {
    auto* h = static_cast<RaceHandle*>(r);
    auto strat = AIStrategy::create(strategy);
    AIPlanner p(h->state, car, *strat);
    auto path = p.plan();
    int n = 0;
    for (auto& s : path) { if (n >= maxPts) break; xy[2 * n] = s.x; xy[2 * n + 1] = s.y; ++n; }
    return n;
}
}
