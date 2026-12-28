import random

def generate_sensor_tick(tick, scenario="medium"):
    if scenario == "low":
        base_rain = 2 + tick * 1.0
    else:
        base_rain = 3 + tick * 1.8

    rainfall = max(0, base_rain + random.uniform(-1.0, 1.0))
    water_level = max(0, 0.8 + tick * 0.28 + random.uniform(-0.1, 0.1))

    return {
        "tick": tick,
        "rainfall_mm_h": round(rainfall, 2),
        "water_level_m": round(water_level, 2),
    }