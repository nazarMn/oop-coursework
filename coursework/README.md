# Racetrack («Гонки на папері») — курсова робота з ООП

Стек: **C++20** (бекенд: фізика, колізії, ігровий стан, ШІ A*, C ABI) + **Python 3.11** (фронтенд: Pygame, мережевий PvP, бенчмарк) + **SQLite** (траси, таблиця лідерів, матчі, телеметрія).

## Структура
```
coursework/
├── CMakeLists.txt
├── run.bat
├── cpp/
│   ├── include/  Vec2.hpp Vehicle.hpp Track.hpp PhysicsEngine.hpp RaceState.hpp AIPlanner.hpp racetrack_c_api.h
│   └── src/      Vehicle.cpp Track.cpp PhysicsEngine.cpp RaceState.cpp AIPlanner.cpp racetrack_c_api.cpp
├── python/
│   ├── backend.py     ctypes-міст до racetrack.dll / libracetrack.so
│   ├── database.py    SQLite: Tracks, Leaderboard, Matches, TelemetryLog
│   ├── gui.py         Pygame: RaceScreen, EditorScreen, LeaderboardScreen
│   ├── network.py     TCP JSON-lines для мережевого PvP
│   ├── benchmark.py   ШІ vs ШІ + графіки швидкості (matplotlib)
│   └── main.py        меню режимів та CLI
└── tracks/
    ├── hairpin.txt    формат: "W H" + рядки ('#' стіна, '.' дорога, 'S' старт, 'F' фініш)
    └── oval.txt
```

## Збірка C++ бекенду
```bash
cmake -S coursework -B coursework/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build coursework/build --config Release     # бібліотека автоматично копіюється у coursework/python/
```
На Windows із MinGW бібліотека збирається як `racetrack.dll` (без префікса `lib` і зі статичним лінкуванням runtime).

Вручну (Linux):
```bash
g++ -std=c++20 -O2 -shared -fPIC -Icoursework/cpp/include coursework/cpp/src/*.cpp -o coursework/python/libracetrack.so
```

## Запуск
```bash
cd coursework/python
pip install -r requirements.txt

python main.py                              # головне меню (PvAI, PvP, AIvAI, редактор, лідерборд)
python main.py --host 5555                  # мережевий PvP (хост)
python main.py --join 127.0.0.1 5555        # мережевий PvP (клієнт)
python main.py --track oval --host 5555     # вибір траси для мережевої гри
python benchmark.py                         # ШІ vs ШІ + speed_profile.png
python benchmark.py --vehicle 1 --no-show   # бенчмарк для Sport без відкриття вікна
```
Або запустіть `start_game.bat` у корені репозиторію (`coursework/run.bat` — усередині `coursework/`).

## Керування
* **Меню**: `1` PvAI, `2` PvP (hot-seat), `3` AI vs AI, `4` редактор, `L` таблиця лідерів, `T` наступна траса, `V` вибір боліда (`Standard`/`Sport`/`Truck`), `Q` вихід.
* **Гонка**: ЛКМ по підсвіченій клітинці (`зелений` — безпечно, `жовтий` — фініш, `червоний` — аварія), `P` показ плану ШІ (кешується), `S` стратегія підказки (`Aggressive`/`Cautious`), `R` перезапуск (офлайн), `Esc` меню.
* **Редактор**: ЛКМ малювання, ПКМ стирання, `0` стіна (`#`), `1` дорога (`.`), `2` старт (`S`), `3` фініш (`F`), `S` зберегти (з валідацією досяжності фінішу), `Esc` меню.

## Ключові рішення
* Фізика: `v' = v + a`, `a ∈ {-1, 0, 1}²`, `p' = p + v'`. Обмеження болідів — `Vehicle::canApply`
  (`Sport`: `vmax = 8`, при `|v| ≥ 5` заборонено діагональне прискорення — «занос»; `Truck`: `vmax = 4`; `Standard`: `vmax = 6`).
* Колізії: supercover-Брезенгем (`PhysicsEngine::supercover`) із блокуванням «протискання» по діагоналі між двома стінами;
  `segmentsIntersect` — орієнтаційний тест перетину відрізків; перевірка зайнятості клітинок іншими болідами узгоджена між `RaceState`, `rt_move_options` та `AIPlanner`.
* Порядок ходів і аварія: `applyMove` суворо перевіряє чергу ходу. При аварії болід зупиняється в останній безпечній вільній клітинці, `v = 0`, отримує реальний пропуск наступного ходу (`skipTurns = 1`, `+1` штрафний крок).
* ШІ: A* у просторі `(x, y, vx, vy)` із `splitmix64`-хешуванням та допустимою евристикою `h = ⌈d_BFS / vmax⌉`.
  `Aggressive` — зважений A* (`w = 1.4`); `Cautious` — `w = 1.0`, штраф `0.6·(|v| − clearance)²` за перевищення безпечної швидкості біля стін. У fallback-гілці гарантується повернення легального ходу (або легального гальмування).
* C API: усі функції перевіряють вказівники, індекси та розміри і перехоплюють C++ винятки (помилка доступна через `rt_last_error()`). Історія координат (`rt_get_history`) зберігається в одному місці — у C++.
