/* Pure C interface for Python ctypes. */
#pragma once
#ifdef _WIN32
#  ifdef RT_BUILD_DLL
#    define RT_API __declspec(dllexport)
#  else
#    define RT_API __declspec(dllimport)
#  endif
#else
#  define RT_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

typedef void* RtTrack;
typedef void* RtRace;

typedef struct {
    int x, y, vx, vy;
    int steps, crashes, finished, vehicle_type;
    int max_speed, skip_turns;
} RtCarInfo;

RT_API RtTrack rt_track_create(int width, int height, const char* map_data);
RT_API void    rt_track_destroy(RtTrack t);
RT_API int     rt_track_cell(RtTrack t, int x, int y);   /* 0 wall, 1 road, 2 start, 3 finish */

/* vehicle_types: 0 Standard, 1 Sport, 2 Truck */
RT_API RtRace  rt_race_create(RtTrack t, const int* vehicle_types, int count);
RT_API void    rt_race_destroy(RtRace r);
RT_API int     rt_race_turn(RtRace r);
RT_API int     rt_race_finished(RtRace r);
RT_API int     rt_get_car(RtRace r, int car, RtCarInfo* out);
/* Writes car position history as x,y pairs (max_points), returns count or -1 on error. */
RT_API int     rt_get_history(RtRace r, int car, int* out_xy, int max_points);
/* Returns 0 ok, 1 crash, 2 finish, 3 illegal */
RT_API int     rt_apply_move(RtRace r, int car, int ax, int ay);
/* out_mask[9]: index (ay+1)*3+(ax+1) -> 0 illegal, 1 legal & safe, 2 legal but crash, 3 legal & finish */
RT_API void    rt_move_options(RtRace r, int car, int* out_mask);
/* strategy: 0 Aggressive, 1 Cautious. Writes accel; returns expanded nodes or -1. */
RT_API int     rt_ai_move(RtRace r, int car, int strategy, int* out_ax, int* out_ay);
/* Writes planned path as x,y pairs (max_points), returns count. */
RT_API int     rt_ai_plan(RtRace r, int car, int strategy, int* out_xy, int max_points);
RT_API const char* rt_last_error(void);

#ifdef __cplusplus
}
#endif
