#pragma once
#include "RaceState.hpp"
#include <memory>
#include <vector>

namespace rt {
/// Search node in the discrete state space (x, y, vx, vy).
struct State {
    int x, y, vx, vy;
    bool operator==(const State&) const = default;
};

/// Strategy pattern: heuristic weight and extra cost shaping.
class AIStrategy {
public:
    virtual ~AIStrategy() = default;
    [[nodiscard]] virtual const char* name() const = 0;
    /// Weighted A*: f = g + w*h. w > 1 => greedier, faster search, riskier lines.
    [[nodiscard]] virtual double heuristicWeight() const = 0;
    /// Extra cost of entering state s (risk penalty).
    [[nodiscard]] virtual double riskCost(const Track& t, const State& s) const = 0;
    [[nodiscard]] static std::unique_ptr<AIStrategy> create(int type);
};

/// Aggressive: pure shortest-time, hugs walls at max speed, greedy weight.
class AggressiveStrategy final : public AIStrategy {
public:
    const char* name() const override { return "Aggressive"; }
    double heuristicWeight() const override { return 1.4; }
    double riskCost(const Track&, const State&) const override { return 0.0; }
};

/// Cautious: penalises speed larger than distance to nearest wall => brakes early.
class CautiousStrategy final : public AIStrategy {
public:
    const char* name() const override { return "Cautious"; }
    double heuristicWeight() const override { return 1.0; }
    double riskCost(const Track& t, const State& s) const override;
};

/// A* planner over (x,y,vx,vy) with admissible heuristic ceil(dist/vmax).
class AIPlanner {
public:
    AIPlanner(const RaceState& race, int carIdx, const AIStrategy& strat);
    /// Returns full planned path (sequence of states) from current state to finish.
    [[nodiscard]] std::vector<State> plan(int maxExpansions = 400000);
    /// Convenience: first acceleration of the plan. Returns false if no plan.
    bool bestAcceleration(Vec2& out);
    [[nodiscard]] int expandedNodes() const { return expanded_; }
private:
    const RaceState& race_;
    int car_;
    const AIStrategy& strat_;
    int expanded_{0};
    [[nodiscard]] double heuristic(const State& s) const;
};
} // namespace rt
