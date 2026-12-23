#include "RaceState.hpp"
#include <stdexcept>

namespace rt {
RaceState::RaceState(const Track& track, const std::vector<int>& types) : track_(track), physics_(track) {
    if (track.starts().empty()) throw std::runtime_error("track has no start cells");
    for (size_t i = 0; i < types.size(); ++i) {
        CarState c;
        c.pos = track.starts()[i % track.starts().size()];
        c.vehicle = Vehicle::create(types[i]);
        c.history.push_back(c.pos);
        cars_.push_back(std::move(c));
    }
}

bool RaceState::occupied(Vec2 p, int except) const {
    for (int i = 0; i < carCount(); ++i)
        if (i != except && !cars_[i].finished && cars_[i].pos == p) return true;
    return false;
}

std::vector<Vec2> RaceState::legalAccelerations(int idx) const {
    std::vector<Vec2> out;
    const CarState& c = cars_.at(idx);
    for (int ay = -1; ay <= 1; ++ay)
        for (int ax = -1; ax <= 1; ++ax)
            if (c.vehicle->canApply(c.vel, {ax, ay})) out.push_back({ax, ay});
    return out;
}

MoveOutcome RaceState::applyMove(int idx, Vec2 a) {
    CarState& c = cars_.at(idx);
    if (c.finished || !c.vehicle->canApply(c.vel, a)) return MoveOutcome::Illegal;
    Vec2 nv = c.vel + a;
    Vec2 target = c.pos + nv;
    TraceResult tr = physics_.trace(c.pos, target);
    ++c.steps;
    if (tr.outcome == MoveOutcome::Crash || (tr.outcome == MoveOutcome::Ok && occupied(target, idx))) {
        c.pos = tr.outcome == MoveOutcome::Crash ? tr.lastSafe : c.pos;
        c.vel = {0, 0};
        ++c.crashes;
        ++c.steps; // penalty turn
        c.history.push_back(c.pos);
        advanceTurn();
        return MoveOutcome::Crash;
    }
    c.pos = tr.outcome == MoveOutcome::Finish ? tr.lastSafe : target;
    c.vel = nv;
    c.history.push_back(c.pos);
    if (tr.outcome == MoveOutcome::Finish) c.finished = true;
    advanceTurn();
    return tr.outcome;
}

bool RaceState::allFinished() const {
    for (auto& c : cars_) if (!c.finished) return false;
    return true;
}

void RaceState::advanceTurn() {
    if (allFinished()) return;
    do { turn_ = (turn_ + 1) % carCount(); } while (cars_[turn_].finished);
}
} // namespace rt
