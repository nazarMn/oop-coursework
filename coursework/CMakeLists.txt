cmake_minimum_required(VERSION 3.16)
project(Racetrack LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_library(racetrack SHARED
  cpp/src/Vehicle.cpp
  cpp/src/Track.cpp
  cpp/src/PhysicsEngine.cpp
  cpp/src/RaceState.cpp
  cpp/src/AIPlanner.cpp
  cpp/src/racetrack_c_api.cpp
)

target_include_directories(racetrack PUBLIC cpp/include)
target_compile_definitions(racetrack PRIVATE RT_BUILD_DLL)

if(WIN32)
  set_target_properties(racetrack PROPERTIES PREFIX "")
endif()

if(MSVC)
  target_compile_options(racetrack PRIVATE /W4)
else()
  target_compile_options(racetrack PRIVATE -Wall -Wextra -Wpedantic -O2)
endif()

if(MINGW)
  target_link_options(racetrack PRIVATE -static-libgcc -static-libstdc++ -static)
endif()

# Copy the library next to Python sources for ctypes
add_custom_command(TARGET racetrack POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy $<TARGET_FILE:racetrack> ${CMAKE_SOURCE_DIR}/python/
)
