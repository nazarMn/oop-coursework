#include "Track.hpp"
#include <queue>
#include <stdexcept>

namespace rt {
Track::Track(int w, int h, const std::string& mapData) : w_(w), h_(h), cells_(static_cast<size_t>(w * h), Cell::Wall) {
    if (w <= 0 || h <= 0) throw std::invalid_argument("bad track size");
    size_t i = 0;
    for (char c : mapData) {
        if (c == '\n' || c == '\r') continue;
        if (i >= cells_.size()) break;
        Cell cell = Cell::Wall;
        switch (c) {
            case '.': cell = Cell::Road; break;
            case 'S': cell = Cell::Start; starts_.push_back({int(i % w), int(i / w)}); break;
            case 'F': cell = Cell::Finish; break;
            default: cell = Cell::Wall;
        }
        cells_[i++] = cell;
    }
    computeFields();
}

Cell Track::at(int x, int y) const { return cells_[static_cast<size_t>(y * w_ + x)]; }

void Track::computeFields() {
    const size_t n = cells_.size();
    dist_.assign(n, -1);
    clear_.assign(n, 0);
    std::queue<Vec2> q;
    for (int y = 0; y < h_; ++y)
        for (int x = 0; x < w_; ++x)
            if (at(x, y) == Cell::Finish) { dist_[y * w_ + x] = 0; q.push({x, y}); }
    auto bfs = [&](std::vector<int>& f, auto pass) {
        while (!q.empty()) {
            Vec2 p = q.front(); q.pop();
            for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx) {
                    int nx = p.x + dx, ny = p.y + dy;
                    if (!inside(nx, ny) || !pass(nx, ny) || f[ny * w_ + nx] != -1) continue;
                    f[ny * w_ + nx] = f[p.y * w_ + p.x] + 1;
                    q.push({nx, ny});
                }
        }
    };
    bfs(dist_, [&](int x, int y) { return passable(x, y); });
    // clearance: multi-source BFS from walls
    std::vector<int> c(n, -1);
    for (int y = 0; y < h_; ++y)
        for (int x = 0; x < w_; ++x)
            if (at(x, y) == Cell::Wall) { c[y * w_ + x] = 0; q.push({x, y}); }
    bfs(c, [](int, int) { return true; });
    for (size_t i = 0; i < n; ++i) clear_[i] = c[i] < 0 ? 99 : c[i];
}
} // namespace rt
