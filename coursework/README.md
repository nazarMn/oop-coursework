# Racetrack («Гонки на папері») — курсова робота з ООП

## Структура
```
coursework/
├── CMakeLists.txt
├── cpp/
│   ├── include/  Vec2.hpp Vehicle.hpp Track.hpp PhysicsEngine.hpp RaceState.hpp AIPlanner.hpp racetrack_c_api.h
│   └── src/      Vehicle.cpp Track.cpp PhysicsEngine.cpp RaceState.cpp AIPlanner.cpp racetrack_c_api.cpp
├── python/
│   ├── backend.py     ctypes-міст до libracetrack
│   ├── database.py    SQLite: Tracks, Leaderboard, Matches, TelemetryLog
│   ├── gui.py         Pygame: RaceScreen (9 клітинок прискорення, вектор інерції, план A*), EditorScreen
│   ├── network.py     TCP JSON-lines для мережевого PvP
│   ├── benchmark.py   ШІ vs ШІ + графіки швидкості (matplotlib)
│   └── main.py        меню режимів
└── tracks/hairpin.txt  формат: "W H" + рядки ('#' стіна, '.' дорога, 'S' старт, 'F' фініш)
```

## Збірка
```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release     # бібліотека копіюється у python/
# або вручну:
g++ -std=c++20 -O2 -shared -fPIC -Icpp/include cpp/src/*.cpp -o python/libracetrack.so
# Windows (MinGW): g++ -std=c++20 -O2 -shared -DRT_BUILD_DLL -Icpp/include cpp/src/*.cpp -o python/racetrack.dll
cd python && pip install -r requirements.txt
python main.py                 # меню
python main.py --host 5555     # мережевий PvP (хост)
python main.py --join IP 5555  # клієнт
python benchmark.py            # ШІ vs ШІ + speed_profile.png
```

## Ключові рішення
* Фізика: v' = v + a, a ∈ {-1,0,1}², p' = p + v'. Обмеження болідів — `Vehicle::canApply`
  (Sport: vmax 8, але при |v|≥5 заборонено діагональне прискорення — «занос»; Truck: vmax 4).
* Колізії: supercover-Брезенгем (`PhysicsEngine::supercover`) — перевіряються всі клітинки, яких торкається відрізок;
  `segmentsIntersect` — орієнтаційний тест перетину відрізків.
* Аварія: болід зупиняється в останній безпечній клітинці, v = 0, +1 штрафний хід.
* ШІ: A* у просторі (x,y,vx,vy); евристика h = ⌈d_BFS / vmax⌉ (допустима, бо за хід не можна пройти більше vmax клітинок).
  Агресивна стратегія — зважений A* (w = 1.4), без штрафів; Обережна — w = 1, штраф 0.6·(|v| − clearance)² за швидкість,
  більшу за відстань до стіни (раннє гальмування).
