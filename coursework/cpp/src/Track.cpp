#include "Track.hpp"
#include <queue>
#include <stdexcept>

namespace rt {
namespace {
Cell parseCell(char c) {
    switch (c) {
        case '.': return Cell::Road;
        case 'S': return Cell::Start;
        case 'F': return Cell::Finish;
        default: return Cell::Wall;
    }
}

int validateDim(int w, int h) {
    if (w <= 0 || h <= 0 || w > Track::kMaxDim || h > Track::kMaxDim) {
        throw std::invalid_argument("track size must be between 1x1 and 512x512");
    }
    return w;
}
} // namespace

Track::Track(int w, int h, const std::string& mapData)
    : w_(validateDim(w, h)),
      h_(h),
      cells_(static_cast<size_t>(w_) * static_cast<size_t>(h_), Cell::Wall) {
    int finishCount = 0;

    if (mapData.find('\n') != std::string::npos) {
        int y = 0;
        size_t pos = 0;
        while (pos <= mapData.size() && y < h_) {
            size_t end = mapData.find('\n', pos);
            size_t len = (end == std::string::npos ? mapData.size() : end) - pos;
            if (len > 0 && mapData[pos + len - 1] == '\r') --len;
            for (int x = 0; x < w_ && static_cast<size_t>(x) < len; ++x) {
                Cell cell = parseCell(mapData[pos + static_cast<size_t>(x)]);
                if (cell == Cell::Start) starts_.push_back({x, y});
                else if (cell == Cell::Finish) ++finishCount;
                cells_[static_cast<size_t>(y * w_ + x)] = cell;
            }
            if (end == std::string::npos) break;
            pos = end + 1;
            ++y;
        }
    } else {
        size_t i = 0;
        for (char c : mapData) {
            if (c == '\r') continue;
            if (i >= cells_.size()) break;
            Cell cell = parseCell(c);
            if (cell == Cell::Start) starts_.push_back({static_cast<int>(i % w_), static_cast<int>(i / w_)});
            else if (cell == Cell::Finish) ++finishCount;
            cells_[i++] = cell;
        }
    }

    if (starts_.empty()) {
        throw std::invalid_argument("track must contain at least one start cell ('S')");
    }
    if (finishCount == 0) {
        throw std::invalid_argument("track must contain at least one finish cell ('F')");
    }

    computeFields();

    bool anyReachable = false;
    for (const Vec2& s : starts_) {
        if (dist(s.x, s.y) >= 0) {
            anyReachable = true;
            break;
        }
    }
    if (!anyReachable) {
        throw std::invalid_argument("finish is unreachable from all start cells");
    }
}

Cell Track::at(int x, int y) const {
    if (!inside(x, y)) return Cell::Wall;
    return cells_[static_cast<size_t>(y * w_ + x)];
}

void Track::computeFields() {
    const size_t n = cells_.size();
    dist_.assign(n, -1);
    clear_.assign(n, 0);
    std::queue<Vec2> q;

    auto bfs = [&](std::vector<int>& field, auto canEnter, bool blockClosedDiag) {
        while (!q.empty()) {
            Vec2 p = q.front();
            q.pop();
            const int baseDist = field[static_cast<size_t>(p.y * w_ + p.x)];
            for (int dy = -1; dy <= 1; ++dy) {
                for (int dx = -1; dx <= 1; ++dx) {
                    int nx = p.x + dx;
                    int ny = p.y + dy;
                    if (!inside(nx, ny) || !canEnter(nx, ny)) continue;
                    if (blockClosedDiag && dx != 0 && dy != 0 &&
                        !canEnter(nx, p.y) && !canEnter(p.x, ny)) continue;
                    size_t idx = static_cast<size_t>(ny * w_ + nx);
                    if (field[idx] != -1) continue;
                    field[idx] = baseDist + 1;
                    q.push({nx, ny});
                }
            }
        }
    };

    for (int y = 0; y < h_; ++y) {
        for (int x = 0; x < w_; ++x) {
            if (at(x, y) == Cell::Finish) {
                dist_[static_cast<size_t>(y * w_ + x)] = 0;
                q.push({x, y});
            }
        }
    }
    bfs(dist_, [&](int x, int y) { return passable(x, y); }, true);

    // Clearance: multi-source BFS from all wall cells.
    std::vector<int> c(n, -1);
    for (int y = 0; y < h_; ++y) {
        for (int x = 0; x < w_; ++x) {
            if (at(x, y) == Cell::Wall) {
                c[static_cast<size_t>(y * w_ + x)] = 0;
                q.push({x, y});
            }
        }
    }
    bfs(c, [](int, int) { return true; }, false);
    for (size_t i = 0; i < n; ++i) clear_[i] = c[i] < 0 ? 99 : c[i];
}
} // namespace rt
