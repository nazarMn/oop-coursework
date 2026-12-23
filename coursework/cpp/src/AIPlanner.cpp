#include "AIPlanner.hpp"
#include <queue>
#include <unordered_map>
#include <cmath>
#include <algorithm>

namespace rt {
std::unique_ptr<AIStrategy> AIStrategy::create(int type) {
    if (type == 1) return std::make_unique<CautiousStrategy>();
    return std::make_unique<AggressiveStrategy>();
}

double CautiousStrategy::riskCost(const Track& t, const State& s) const {
    int speed = std::max(std::abs(s.vx), std::abs(s.vy));
    int clear = t.wallClearance(s.x, s.y);
    int excess = speed - clear;                 // can't stop before reaching wall
    return excess > 0 ? 0.6 * excess * excess : 0.0;
}

namespace {
struct StateHash {
    size_t operator()(const State& s) const noexcept {
        return (size_t(s.x) * 73856093u) ^ (size_t(s.y) * 19349663u) ^
               (size_t(s.vx + 32) * 83492791u) ^ (size_t(s.vy + 32) * 2654435761u);
    }
};
struct Node { double f, g; State s; };
struct Cmp { bool operator()(const Node& a, const Node& b) const { return a.f > b.f; } };
}

AIPlanner::AIPlanner(const RaceState& race, int carIdx, const AIStrategy& strat)
    : race_(race), car_(carIdx), strat_(strat) {}

double AIPlanner::heuristic(const State& s) const {
    int d = race_.physics().track().dist(s.x, s.y);
    if (d < 0) return 1e9;
    return std::ceil(double(d) / race_.car(car_).vehicle->maxSpeed());
}

std::vector<State> AIPlanner::plan(int maxExpansions) {
    const CarState& c = race_.car(car_);
    const Track& t = race_.physics().track();
    const Vehicle& veh = *c.vehicle;
    State start{c.pos.x, c.pos.y, c.vel.x, c.vel.y};
    std::priority_queue<Node, std::vector<Node>, Cmp> open;
    std::unordered_map<State, double, StateHash> gScore;
    std::unordered_map<State, State, StateHash> parent;
    gScore[start] = 0;
    open.push({strat_.heuristicWeight() * heuristic(start), 0, start});
    expanded_ = 0;
    State goal{}; bool found = false;
    while (!open.empty() && expanded_ < maxExpansions) {
        Node n = open.top(); open.pop();
        if (n.g > gScore[n.s] + 1e-9) continue;
        ++expanded_;
        if (t.isFinish(n.s.x, n.s.y)) { goal = n.s; found = true; break; }
        for (int ay = -1; ay <= 1; ++ay)
            for (int ax = -1; ax <= 1; ++ax) {
                Vec2 v{n.s.vx, n.s.vy};
                if (!veh.canApply(v, {ax, ay})) continue;
                Vec2 nv = v + Vec2{ax, ay};
                if (nv == Vec2{0, 0} && n.s.vx == 0 && n.s.vy == 0) continue; // standing still is useless
                TraceResult tr = race_.physics().trace({n.s.x, n.s.y}, Vec2{n.s.x, n.s.y} + nv);
                if (tr.outcome == MoveOutcome::Crash) continue;
                Vec2 np = tr.outcome == MoveOutcome::Finish ? tr.lastSafe : Vec2{n.s.x, n.s.y} + nv;
                // only avoid other cars on the very first move (they will move later)
                if (n.g == 0 && race_.occupied(np, car_)) continue;
                State ns{np.x, np.y, nv.x, nv.y};
                double g = n.g + 1.0 + strat_.riskCost(t, ns);
                auto it = gScore.find(ns);
                if (it != gScore.end() && it->second <= g) continue;
                gScore[ns] = g;
                parent[ns] = n.s;
                open.push({g + strat_.heuristicWeight() * heuristic(ns), g, ns});
            }
    }
    std::vector<State> path;
    if (!found) return path;
    for (State s = goal; !(s == start); s = parent[s]) path.push_back(s);
    path.push_back(start);
    std::reverse(path.begin(), path.end());
    return path;
}

bool AIPlanner::bestAcceleration(Vec2& out) {
    auto p = plan();
    const CarState& c = race_.car(car_);
    if (p.size() < 2) {
        // fallback: greedy step minimising distance field, else brake
        double best = 1e18; bool ok = false;
        for (Vec2 a : race_.legalAccelerations(car_)) {
            Vec2 nv = c.vel + a;
            auto tr = race_.physics().trace(c.pos, c.pos + nv);
            if (tr.outcome == MoveOutcome::Crash) continue;
            double h = race_.physics().track().dist(tr.lastSafe.x, tr.lastSafe.y);
            if (h < best) { best = h; out = a; ok = true; }
        }
        if (!ok) out = {c.vel.x > 0 ? -1 : (c.vel.x < 0 ? 1 : 0), c.vel.y > 0 ? -1 : (c.vel.y < 0 ? 1 : 0)};
        return ok;
    }
    out = {p[1].vx - c.vel.x, p[1].vy - c.vel.y};
    return true;
}
} // namespace rt
