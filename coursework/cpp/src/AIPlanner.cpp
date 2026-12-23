#include "AIPlanner.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <unordered_map>

namespace rt {
std::unique_ptr<AIStrategy> AIStrategy::create(int type) {
    if (type == 1) return std::make_unique<CautiousStrategy>();
    return std::make_unique<AggressiveStrategy>();
}

double CautiousStrategy::riskCost(const Track& t, const State& s) const {
    int speed = std::max(std::abs(s.vx), std::abs(s.vy));
    int clear = t.wallClearance(s.x, s.y);
    int excess = speed - clear; // cannot stop before reaching nearest wall
    return excess > 0 ? 0.6 * excess * excess : 0.0;
}

namespace {
uint64_t splitmix64(uint64_t x) noexcept {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct StateHash {
    size_t operator()(const State& s) const noexcept {
        uint64_t h1 = (uint64_t(uint32_t(s.x)) << 32) | uint32_t(s.y);
        uint64_t h2 = (uint64_t(uint32_t(s.vx + 1024)) << 32) | uint32_t(s.vy + 1024);
        return static_cast<size_t>(splitmix64(h1 ^ splitmix64(h2)));
    }
};

struct Node { double f, g; State s; };
struct Cmp { bool operator()(const Node& a, const Node& b) const { return a.f > b.f; } };
} // namespace

AIPlanner::AIPlanner(const RaceState& race, int carIdx, const AIStrategy& strat)
    : race_(race), car_(carIdx), strat_(strat) {}

double AIPlanner::heuristic(const State& s) const {
    int d = race_.physics().track().dist(s.x, s.y);
    if (d < 0) return 1e9;
    return std::ceil(double(d) / race_.car(car_).vehicle->maxSpeed());
}

std::vector<State> AIPlanner::plan(int maxExpansions) {
    expanded_ = 0;
    if (maxExpansions <= 0 || car_ < 0 || car_ >= race_.carCount()) return {};
    const CarState& c = race_.car(car_);
    const Track& t = race_.physics().track();
    if (c.finished || t.dist(c.pos.x, c.pos.y) < 0) return {};

    const Vehicle& veh = *c.vehicle;
    const State start{c.pos.x, c.pos.y, c.vel.x, c.vel.y};
    std::priority_queue<Node, std::vector<Node>, Cmp> open;
    std::unordered_map<State, double, StateHash> gScore;
    std::unordered_map<State, State, StateHash> parent;

    gScore[start] = 0.0;
    open.push({strat_.heuristicWeight() * heuristic(start), 0.0, start});

    State goal{};
    bool found = false;
    while (!open.empty() && expanded_ < maxExpansions) {
        Node n = open.top();
        open.pop();
        if (n.g > gScore[n.s] + 1e-9) continue;
        ++expanded_;

        if (t.isFinish(n.s.x, n.s.y)) {
            goal = n.s;
            found = true;
            break;
        }

        const Vec2 pos{n.s.x, n.s.y};
        const Vec2 vel{n.s.vx, n.s.vy};
        const bool isStartState = (n.g == 0.0);

        for (int ay = -1; ay <= 1; ++ay) {
            for (int ax = -1; ax <= 1; ++ax) {
                const Vec2 a{ax, ay};
                if (!veh.canApply(vel, a)) continue;
                const Vec2 nv = vel + a;
                if (nv == Vec2{0, 0} && vel == Vec2{0, 0}) continue;
                const Vec2 target = pos + nv;
                TraceResult tr = race_.physics().trace(pos, target);
                if (tr.outcome == MoveOutcome::Crash) continue;
                const Vec2 np = tr.outcome == MoveOutcome::Finish ? tr.lastSafe : target;
                if (t.dist(np.x, np.y) < 0) continue;
                // Only avoid other cars on the very first move (they will move on subsequent turns).
                if (isStartState && tr.outcome == MoveOutcome::Ok && np != pos && race_.occupied(np, car_)) {
                    continue;
                }
                const State ns{np.x, np.y, nv.x, nv.y};
                const double g = n.g + 1.0 + strat_.riskCost(t, ns);
                auto it = gScore.find(ns);
                if (it != gScore.end() && it->second <= g) continue;
                gScore[ns] = g;
                parent[ns] = n.s;
                open.push({g + strat_.heuristicWeight() * heuristic(ns), g, ns});
            }
        }
    }

    if (!found) return {};
    std::vector<State> path;
    for (State s = goal; !(s == start); s = parent[s]) path.push_back(s);
    path.push_back(start);
    std::reverse(path.begin(), path.end());
    return path;
}

bool AIPlanner::bestAcceleration(Vec2& out) {
    if (car_ < 0 || car_ >= race_.carCount()) return false;
    const CarState& c = race_.car(car_);
    if (c.finished) {
        out = {0, 0};
        return false;
    }

    auto p = plan();
    if (p.size() >= 2) {
        out = {p[1].vx - c.vel.x, p[1].vy - c.vel.y};
        return true;
    }
    if (p.size() == 1) {
        out = {0, 0};
        return true;
    }

    // Fallback: pick safe, unoccupied legal move minimizing distance to finish.
    const Track& t = race_.physics().track();
    const auto legal = race_.legalAccelerations(car_);
    if (legal.empty()) return false;

    int bestDist = std::numeric_limits<int>::max();
    int bestSpeed = std::numeric_limits<int>::max();
    bool ok = false;

    for (const Vec2& a : legal) {
        const Vec2 nv = c.vel + a;
        const Vec2 target = c.pos + nv;
        const auto tr = race_.physics().trace(c.pos, target);
        if (tr.outcome == MoveOutcome::Crash) continue;
        if (tr.outcome == MoveOutcome::Ok && target != c.pos && race_.occupied(target, car_)) continue;
        if (tr.outcome == MoveOutcome::Finish) {
            out = a;
            return true;
        }
        const int d = t.dist(target.x, target.y);
        if (d < 0) continue;
        const int spd = nv.cheb();
        if (!ok || d < bestDist || (d == bestDist && spd < bestSpeed)) {
            bestDist = d;
            bestSpeed = spd;
            out = a;
            ok = true;
        }
    }

    if (!ok) {
        // Every legal move crashes: pick a legal braking move (lowest resulting speed).
        int lowestSpeed = std::numeric_limits<int>::max();
        int bestCrashDist = std::numeric_limits<int>::max();
        for (const Vec2& a : legal) {
            const Vec2 nv = c.vel + a;
            const auto tr = race_.physics().trace(c.pos, c.pos + nv);
            const int spd = nv.cheb();
            const int d = t.dist(tr.lastSafe.x, tr.lastSafe.y);
            const int scoreDist = d < 0 ? std::numeric_limits<int>::max() / 2 : d;
            if (spd < lowestSpeed || (spd == lowestSpeed && scoreDist < bestCrashDist)) {
                lowestSpeed = spd;
                bestCrashDist = scoreDist;
                out = a;
            }
        }
    }
    return ok;
}
} // namespace rt
