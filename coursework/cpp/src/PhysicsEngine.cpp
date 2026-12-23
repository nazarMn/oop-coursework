#include "PhysicsEngine.hpp"
#include <algorithm>
#include <cstdlib>

namespace rt {
std::vector<Vec2> PhysicsEngine::supercover(Vec2 p0, Vec2 p1) {
    std::vector<Vec2> out;
    int dx = p1.x - p0.x, dy = p1.y - p0.y;
    int nx = std::abs(dx), ny = std::abs(dy);
    int sx = dx > 0 ? 1 : -1, sy = dy > 0 ? 1 : -1;
    Vec2 p = p0;
    out.push_back(p);
    for (int ix = 0, iy = 0; ix < nx || iy < ny;) {
        // Compare (0.5 + ix) / nx vs (0.5 + iy) / ny without floating point.
        long long lhs = (1LL + 2 * ix) * ny;
        long long rhs = (1LL + 2 * iy) * nx;
        if (lhs == rhs) {
            p.x += sx;
            p.y += sy;
            ++ix;
            ++iy;
        } else if (lhs < rhs) {
            p.x += sx;
            ++ix;
        } else {
            p.y += sy;
            ++iy;
        }
        out.push_back(p);
    }
    return out;
}

TraceResult PhysicsEngine::trace(Vec2 from, Vec2 to) const {
    TraceResult r;
    r.cells = supercover(from, to);
    r.lastSafe = from;
    if (!track_.passable(from.x, from.y)) {
        r.outcome = MoveOutcome::Crash;
        return r;
    }
    for (size_t i = 1; i < r.cells.size(); ++i) {
        const Vec2& prev = r.cells[i - 1];
        const Vec2& c = r.cells[i];
        // Disallow squeezing diagonally through a closed wall corner.
        if (c.x != prev.x && c.y != prev.y &&
            !track_.passable(c.x, prev.y) && !track_.passable(prev.x, c.y)) {
            r.outcome = MoveOutcome::Crash;
            return r;
        }
        if (!track_.passable(c.x, c.y)) {
            r.outcome = MoveOutcome::Crash;
            return r;
        }
        r.lastSafe = c;
        if (track_.isFinish(c.x, c.y)) {
            r.outcome = MoveOutcome::Finish;
            return r;
        }
    }
    return r;
}

static int orient(Vec2 a, Vec2 b, Vec2 c) {
    long long v = 1LL * (b.x - a.x) * (c.y - a.y) - 1LL * (b.y - a.y) * (c.x - a.x);
    return (v > 0) - (v < 0);
}

static bool onSeg(Vec2 a, Vec2 b, Vec2 p) {
    return std::min(a.x, b.x) <= p.x && p.x <= std::max(a.x, b.x) &&
           std::min(a.y, b.y) <= p.y && p.y <= std::max(a.y, b.y);
}

bool PhysicsEngine::segmentsIntersect(Vec2 a, Vec2 b, Vec2 c, Vec2 d) {
    int o1 = orient(a, b, c), o2 = orient(a, b, d);
    int o3 = orient(c, d, a), o4 = orient(c, d, b);
    if (o1 != o2 && o3 != o4) return true;
    return (o1 == 0 && onSeg(a, b, c)) || (o2 == 0 && onSeg(a, b, d)) ||
           (o3 == 0 && onSeg(c, d, a)) || (o4 == 0 && onSeg(c, d, b));
}
} // namespace rt
