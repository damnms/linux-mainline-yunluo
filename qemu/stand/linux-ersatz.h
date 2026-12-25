/* SPDX-License-Identifier: GPL-2.0-only */
/* Das wenige, was xiaomi-yunluo-soc.h vom Kernel braucht */
typedef long long s64; typedef unsigned int u32;
#define div_s64(a, b) ((s64)(a) / (s64)(b))
#define div64_s64(a, b) div_s64(a, b)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define min_t(t, a, b) min((t)(a), (t)(b))
#define max_t(t, a, b) max((t)(a), (t)(b))
#define clamp(v, l, h) min(max(v, l), h)
#define DIV_ROUND_CLOSEST(a, b) (((a) + (b) / 2) / (b))
#define DIV_ROUND_UP(a, b) (((a) + (b) - 1) / (b))
#include <limits.h>
struct power_supply_battery_ocv_table { int ocv; int capacity; };
