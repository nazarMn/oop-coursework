#pragma once
#include "Vec2.hpp"
#include <memory>
#include <string>

namespace rt {
/// Abstract vehicle: defines physical limits (grip / max speed).
class Vehicle {
public:
    virtual ~Vehicle() = default;
    [[nodiscard]] virtual int typeId() const = 0;
    [[nodiscard]] virtual std::string name() const = 0;
    /// Max Chebyshev speed (cells per turn).
    [[nodiscard]] virtual int maxSpeed() const = 0;
    /// Grip in [0..1]: probability-free deterministic model — grip < 1 means
    /// that at speed >= skidThreshold() only acceleration along one axis is allowed.
    [[nodiscard]] virtual double grip() const = 0;
    [[nodiscard]] virtual int skidThreshold() const { return maxSpeed(); }
    /// Checks whether acceleration a (each comp in {-1,0,1}) is allowed at velocity v.
    [[nodiscard]] virtual bool canApply(const Vec2& v, const Vec2& a) const;
    [[nodiscard]] static std::unique_ptr<Vehicle> create(int type);
};

class StandardCar final : public Vehicle {
public:
    int typeId() const override { return 0; }
    std::string name() const override { return "Standard"; }
    int maxSpeed() const override { return 6; }
    double grip() const override { return 1.0; }
};

class SportCar final : public Vehicle {
public:
    int typeId() const override { return 1; }
    std::string name() const override { return "Sport"; }
    int maxSpeed() const override { return 8; }
    double grip() const override { return 0.7; }
    int skidThreshold() const override { return 5; }
};

class HeavyTruck final : public Vehicle {
public:
    int typeId() const override { return 2; }
    std::string name() const override { return "Truck"; }
    int maxSpeed() const override { return 4; }
    double grip() const override { return 1.0; }
};
} // namespace rt
