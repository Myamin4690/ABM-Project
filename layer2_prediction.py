
import json

def load_streets(path="data/streets.json"):
    with open(path) as f:
        return json.load(f)

def predict_water_depth(sensor_tick):
    level = sensor_tick["water_level_m"]
    rain = sensor_tick["rainfall_mm_h"]
    predicted_depth = level + (rain / 100.0) * 1.5
    return round(predicted_depth, 2)

def estimate_street_risk(predicted_depth, elevation):
    margin = predicted_depth - elevation
    if margin >= 0.5:
        return "Critical"
    elif margin >= 0.2:
        return "Warning"
    elif margin >= 0.0:
        return "Advisory"
    return "Low"

def assess_all_streets(sensor_tick, streets_data):
    predicted_depth = predict_water_depth(sensor_tick)
    results = []
    for street in streets_data["streets"]:
        risk = estimate_street_risk(predicted_depth, street["elevation"])
        results.append({
            "street_id": street["id"],
            "street_name": street["name"],
            "elevation": street["elevation"],
            "predicted_depth": predicted_depth,
            "risk_level": risk,
            "population": street["population"],
        })
    return results
