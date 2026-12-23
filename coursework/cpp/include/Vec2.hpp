#pragma once
#include <cstdlib>
#include <algorithm>
#include <functional>

namespace rt {
/// Integer 2D vector on a discrete grid.
struct Vec2 {
    int x{0}, y{0};
    constexpr Vec2() = default;
    constexpr Vec2(int x_, int y_) : x(x_), y(y_) {}
    constexpr Vec2 operator+(const Vec2& o) const { return {x + o.x, y + o.y}; }
    constexpr Vec2 operator-(const Vec2& o) const { return {x - o.x, y - o.y}; }
    constexpr bool operator==(const Vec2&) const = default;
    /// Chebyshev norm: speed measured in "cells per turn".
    [[nodiscard]] int cheb() const { return std::max(std::abs(x), std::abs(y)); }
};
} // namespace rt
