#pragma once
#include "PhysicsEngine.hpp"
#include <memory>
#include <vector>

namespace rt {
enum class MoveOption : int { Illegal = 0, Safe = 1, Crash = 2, Finish = 3 };

struct CarState {
    Vec2 pos, vel;
    int steps{0}, crashes{0}, skipTurns{0};
    bool finished{false};
    std::unique_ptr<Vehicle> vehicle;
    std::vector<Vec2> history;
};

/// Holds all cars, turn order and rules (crash => stop at last safe unoccupied cell, v = 0, skip 1 turn).
class RaceState {
public:
    RaceState(const Track& track, const std::vector<int>& vehicleTypes);
    MoveOutcome applyMove(int car, Vec2 accel);
    [[nodiscard]] MoveOption moveOption(int car, Vec2 accel) const;
    [[nodiscard]] std::vector<Vec2> legalAccelerations(int car) const;
    [[nodiscard]] const CarState& car(int i) const { return cars_.at(static_cast<size_t>(i)); }
    [[nodiscard]] int carCount() const { return static_cast<int>(cars_.size()); }
    [[nodiscard]] int currentTurn() const { return turn_; }
    [[nodiscard]] bool allFinished() const;
    [[nodiscard]] const PhysicsEngine& physics() const { return physics_; }
    [[nodiscard]] bool occupied(Vec2 p, int except) const;
private:
    const Track& track_;
    PhysicsEngine physics_;
    std::vector<CarState> cars_;
    int turn_{0};
    void advanceTurn();
};
} // namespace rt
