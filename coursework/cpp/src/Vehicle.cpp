#include "Vehicle.hpp"
#include <stdexcept>

namespace rt {
bool Vehicle::canApply(const Vec2& v, const Vec2& a) const {
    if (std::abs(a.x) > 1 || std::abs(a.y) > 1) return false;
    const Vec2 nv = v + a;
    if (nv.cheb() > maxSpeed()) return false;
    // Low grip: at high speed diagonal acceleration (two axes) causes a skid -> forbidden.
    if (grip() < 1.0 && v.cheb() >= skidThreshold() && a.x != 0 && a.y != 0) return false;
    return true;
}

std::unique_ptr<Vehicle> Vehicle::create(int type) {
    switch (type) {
        case 0: return std::make_unique<StandardCar>();
        case 1: return std::make_unique<SportCar>();
        case 2: return std::make_unique<HeavyTruck>();
        default: throw std::invalid_argument("unknown vehicle type: " + std::to_string(type));
    }
}
} // namespace rt
