#include "racetrack_c_api.h"
#include "AIPlanner.hpp"
#include <exception>
#include <string>
#include <vector>

using namespace rt;
static thread_local std::string g_err;

namespace {
struct RaceHandle {
    const Track* track;
    RaceState state;
};

void setError(const char* msg) { g_err = msg ? msg : "unknown error"; }
} // namespace

extern "C" {
const char* rt_last_error(void) { return g_err.c_str(); }

RtTrack rt_track_create(int w, int h, const char* map) {
    g_err.clear();
    if (!map) {
        setError("map_data is null");
        return nullptr;
    }
    try {
        return new Track(w, h, map);
    } catch (const std::exception& e) {
        setError(e.what());
        return nullptr;
    } catch (...) {
        setError("unknown error creating track");
        return nullptr;
    }
}

void rt_track_destroy(RtTrack t) { delete static_cast<Track*>(t); }

int rt_track_cell(RtTrack t, int x, int y) {
    if (!t) return 0;
    auto* tr = static_cast<Track*>(t);
    return tr->inside(x, y) ? int(tr->at(x, y)) : 0;
}

RtRace rt_race_create(RtTrack t, const int* types, int count) {
    g_err.clear();
    if (!t || !types || count <= 0) {
        setError("invalid track or vehicle list");
        return nullptr;
    }
    try {
        std::vector<int> v(types, types + count);
        auto* tr = static_cast<Track*>(t);
        return new RaceHandle{tr, RaceState(*tr, v)};
    } catch (const std::exception& e) {
        setError(e.what());
        return nullptr;
    } catch (...) {
        setError("unknown error creating race");
        return nullptr;
    }
}

void rt_race_destroy(RtRace r) { delete static_cast<RaceHandle*>(r); }

int rt_race_turn(RtRace r) {
    return r ? static_cast<RaceHandle*>(r)->state.currentTurn() : -1;
}

int rt_race_finished(RtRace r) {
    return r ? int(static_cast<RaceHandle*>(r)->state.allFinished()) : 1;
}

int rt_get_car(RtRace r, int i, RtCarInfo* out) {
    if (!r || !out) return 0;
    auto* h = static_cast<RaceHandle*>(r);
    if (i < 0 || i >= h->state.carCount()) return 0;
    const CarState& c = h->state.car(i);
    *out = {c.pos.x, c.pos.y, c.vel.x, c.vel.y, c.steps, c.crashes,
            int(c.finished), c.vehicle->typeId(), c.vehicle->maxSpeed(), c.skipTurns};
    return 1;
}

int rt_get_history(RtRace r, int car, int* xy, int maxPts) {
    if (!r || !xy || maxPts <= 0) return -1;
    auto* h = static_cast<RaceHandle*>(r);
    if (car < 0 || car >= h->state.carCount()) return -1;
    const auto& hist = h->state.car(car).history;
    int start = 0;
    if (static_cast<int>(hist.size()) > maxPts) {
        start = static_cast<int>(hist.size()) - maxPts;
    }
    int n = 0;
    for (size_t k = static_cast<size_t>(start); k < hist.size(); ++k) {
        xy[2 * n] = hist[k].x;
        xy[2 * n + 1] = hist[k].y;
        ++n;
    }
    return n;
}

int rt_apply_move(RtRace r, int car, int ax, int ay) {
    if (!r) {
        setError("race handle is null");
        return int(MoveOutcome::Illegal);
    }
    try {
        return int(static_cast<RaceHandle*>(r)->state.applyMove(car, {ax, ay}));
    } catch (const std::exception& e) {
        setError(e.what());
        return int(MoveOutcome::Illegal);
    } catch (...) {
        setError("unknown error applying move");
        return int(MoveOutcome::Illegal);
    }
}

void rt_move_options(RtRace r, int car, int* mask) {
    if (!mask) return;
    for (int i = 0; i < 9; ++i) mask[i] = 0;
    if (!r) return;
    auto* h = static_cast<RaceHandle*>(r);
    if (car < 0 || car >= h->state.carCount()) return;
    for (int ay = -1; ay <= 1; ++ay) {
        for (int ax = -1; ax <= 1; ++ax) {
            mask[(ay + 1) * 3 + (ax + 1)] = int(h->state.moveOption(car, {ax, ay}));
        }
    }
}

int rt_ai_move(RtRace r, int car, int strategy, int* ax, int* ay) {
    if (!r || !ax || !ay) {
        setError("invalid argument to rt_ai_move");
        return -1;
    }
    auto* h = static_cast<RaceHandle*>(r);
    if (car < 0 || car >= h->state.carCount()) {
        setError("car index out of range");
        return -1;
    }
    try {
        auto strat = AIStrategy::create(strategy);
        AIPlanner p(h->state, car, *strat);
        Vec2 a{0, 0};
        bool ok = p.bestAcceleration(a);
        *ax = a.x;
        *ay = a.y;
        return ok ? p.expandedNodes() : -1;
    } catch (const std::exception& e) {
        setError(e.what());
        return -1;
    } catch (...) {
        setError("unknown error in rt_ai_move");
        return -1;
    }
}

int rt_ai_plan(RtRace r, int car, int strategy, int* xy, int maxPts) {
    if (!r || !xy || maxPts <= 0) return 0;
    auto* h = static_cast<RaceHandle*>(r);
    if (car < 0 || car >= h->state.carCount()) return 0;
    try {
        auto strat = AIStrategy::create(strategy);
        AIPlanner p(h->state, car, *strat);
        auto path = p.plan();
        int n = 0;
        for (const auto& s : path) {
            if (n >= maxPts) break;
            xy[2 * n] = s.x;
            xy[2 * n + 1] = s.y;
            ++n;
        }
        return n;
    } catch (const std::exception& e) {
        setError(e.what());
        return 0;
    } catch (...) {
        setError("unknown error in rt_ai_plan");
        return 0;
    }
}
}
