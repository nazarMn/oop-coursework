#pragma once
#include "Vec2.hpp"
#include <string>
#include <vector>

namespace rt {
/// Cell legend: '#' wall, '.' road, 'S' start, 'F' finish.
enum class Cell : unsigned char { Wall, Road, Start, Finish };

class Track {
public:
    static constexpr int kMaxDim = 512;

    /// mapData: either w*h chars concatenated or newline-separated rows.
    Track(int w, int h, const std::string& mapData);
    [[nodiscard]] int width() const { return w_; }
    [[nodiscard]] int height() const { return h_; }
    [[nodiscard]] Cell at(int x, int y) const;
    [[nodiscard]] bool inside(int x, int y) const { return x >= 0 && y >= 0 && x < w_ && y < h_; }
    [[nodiscard]] bool passable(int x, int y) const { return inside(x, y) && at(x, y) != Cell::Wall; }
    [[nodiscard]] bool isFinish(int x, int y) const { return inside(x, y) && at(x, y) == Cell::Finish; }
    [[nodiscard]] const std::vector<Vec2>& starts() const { return starts_; }
    /// BFS distance (8-neighbourhood) from every cell to the nearest finish cell; -1 = unreachable.
    [[nodiscard]] const std::vector<int>& distanceField() const { return dist_; }
    [[nodiscard]] int dist(int x, int y) const { return inside(x, y) ? dist_[static_cast<size_t>(y * w_ + x)] : -1; }
    /// Distance to nearest wall (Chebyshev), used by the cautious strategy.
    [[nodiscard]] int wallClearance(int x, int y) const { return inside(x, y) ? clear_[static_cast<size_t>(y * w_ + x)] : 0; }
private:
    int w_, h_;
    std::vector<Cell> cells_;
    std::vector<Vec2> starts_;
    std::vector<int> dist_, clear_;
    void computeFields();
};
} // namespace rt
