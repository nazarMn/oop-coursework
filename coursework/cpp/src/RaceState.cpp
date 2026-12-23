#include "RaceState.hpp"
#include <stdexcept>

namespace rt {
RaceState::RaceState(const Track& track, const std::vector<int>& types)
    : track_(track), physics_(track) {
    if (track.starts().empty()) {
        throw std::runtime_error("track has no start cells");
    }
    if (types.empty()) {
        throw std::invalid_argument("at least one vehicle is required");
    }
    cars_.reserve(types.size());
    for (size_t i = 0; i < types.size(); ++i) {
        CarState c;
        c.pos = track.starts()[i % track.starts().size()];
        c.vehicle = Vehicle::create(types[i]);
        c.history.push_back(c.pos);
        cars_.push_back(std::move(c));
    }
}

bool RaceState::occupied(Vec2 p, int except) const {
    for (int i = 0; i < carCount(); ++i) {
        if (i != except && !cars_[static_cast<size_t>(i)].finished &&
            cars_[static_cast<size_t>(i)].pos == p) {
            return true;
        }
    }
    return false;
}

MoveOption RaceState::moveOption(int idx, Vec2 a) const {
    if (idx < 0 || idx >= carCount()) return MoveOption::Illegal;
    const CarState& c = cars_[static_cast<size_t>(idx)];
    if (c.finished || !c.vehicle->canApply(c.vel, a)) return MoveOption::Illegal;
    const Vec2 target = c.pos + c.vel + a;
    const TraceResult tr = physics_.trace(c.pos, target);
    if (tr.outcome == MoveOutcome::Crash) return MoveOption::Crash;
    if (tr.outcome == MoveOutcome::Finish) return MoveOption::Finish;
    if (target != c.pos && occupied(target, idx)) return MoveOption::Crash;
    return MoveOption::Safe;
}

std::vector<Vec2> RaceState::legalAccelerations(int idx) const {
    std::vector<Vec2> out;
    if (idx < 0 || idx >= carCount()) return out;
    const CarState& c = cars_[static_cast<size_t>(idx)];
    for (int ay = -1; ay <= 1; ++ay) {
        for (int ax = -1; ax <= 1; ++ax) {
            if (c.vehicle->canApply(c.vel, {ax, ay})) out.push_back({ax, ay});
        }
    }
    return out;
}

MoveOutcome RaceState::applyMove(int idx, Vec2 a) {
    if (idx < 0 || idx >= carCount() || allFinished() || idx != turn_) {
        return MoveOutcome::Illegal;
    }
    CarState& c = cars_[static_cast<size_t>(idx)];
    if (c.finished || !c.vehicle->canApply(c.vel, a)) return MoveOutcome::Illegal;

    const Vec2 nv = c.vel + a;
    const Vec2 target = c.pos + nv;
    const TraceResult tr = physics_.trace(c.pos, target);
    const bool carCrash = (tr.outcome == MoveOutcome::Ok && target != c.pos && occupied(target, idx));

    ++c.steps;
    if (tr.outcome == MoveOutcome::Crash || carCrash) {
        if (tr.outcome == MoveOutcome::Crash) {
            // Stop at the last passable cell along the path that is not occupied by another car.
            Vec2 stopPos = c.pos;
            bool passedLastSafe = false;
            for (auto it = tr.cells.rbegin(); it != tr.cells.rend(); ++it) {
                if (!passedLastSafe && *it == tr.lastSafe) passedLastSafe = true;
                if (passedLastSafe && (*it == c.pos || !occupied(*it, idx))) {
                    stopPos = *it;
                    break;
                }
            }
            c.pos = stopPos;
        }
        c.vel = {0, 0};
        ++c.crashes;
        c.skipTurns = 1;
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
    for (const auto& c : cars_) {
        if (!c.finished) return false;
    }
    return true;
}

void RaceState::advanceTurn() {
    if (allFinished()) return;
    while (true) {
        turn_ = (turn_ + 1) % carCount();
        CarState& next = cars_[static_cast<size_t>(turn_)];
        if (next.finished) continue;
        if (next.skipTurns > 0) {
            --next.skipTurns;
            ++next.steps;
            next.history.push_back(next.pos);
            continue;
        }
        break;
    }
}
} // namespace rt
