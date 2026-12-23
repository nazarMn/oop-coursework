#pragma once
#include "Track.hpp"
#include "Vehicle.hpp"
#include <vector>

namespace rt {
enum class MoveOutcome : int { Ok = 0, Crash = 1, Finish = 2, Illegal = 3 };

struct TraceResult {
    MoveOutcome outcome{MoveOutcome::Ok};
    Vec2 lastSafe;               // last passable cell on the segment
    std::vector<Vec2> cells;     // all visited cells (supercover)
};

/// Discrete vector physics: v' = v + a, p' = p + v'.
class PhysicsEngine {
public:
    explicit PhysicsEngine(const Track& t) : track_(t) {}
    /// Supercover Bresenham: enumerates every cell the segment p0->p1 touches.
    [[nodiscard]] static std::vector<Vec2> supercover(Vec2 p0, Vec2 p1);
    /// Traces segment, detecting walls / leaving map / crossing the finish line.
    [[nodiscard]] TraceResult trace(Vec2 from, Vec2 to) const;
    /// Pure segment intersection test (alternative collision method, used for car-car checks).
    [[nodiscard]] static bool segmentsIntersect(Vec2 a, Vec2 b, Vec2 c, Vec2 d);
    [[nodiscard]] const Track& track() const { return track_; }
private:
    const Track& track_;
};
} // namespace rt
