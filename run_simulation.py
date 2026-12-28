import random
import csv
import json
import os
import mesa
from layers.layer2_prediction import assess_all_streets
from layers.layer4_residents import ResidentAgent
from layers.layer3_agents import build_alert_crew


class FloodModel(mesa.Model):
    def __init__(self, streets_data, policy="B1", false_alarm_rate=0.2, use_crewai=False):
        super().__init__()
        self.policy = policy
        self.streets = streets_data["streets"]
        self.tick = 0
        self.residents = []
        self.alert_log = []
        self.crew_trace = []
        self.current_sensor_tick = None
        self.false_alarm_rate = false_alarm_rate
        self.false_alarms_sent = 0
        self.total_alerts_sent = 0
        
        self.use_crewai = use_crewai and (policy == "B3")

        self.fatigue_history = []
        self.last_alerted_tick = {}
        self.residents_with_false_alarm = set()

        for s in self.streets:
            for _ in range(s["population"]):
                agent = ResidentAgent(self, s["id"], s["elevation"])
                self.residents.append(agent)

    def step(self):
        sensor_tick = self.current_sensor_tick
        if sensor_tick is None:
            return

        risk_assessment = assess_all_streets(sensor_tick, {"streets": self.streets})

        actual_flooded = {
            r["street_id"]: (r["predicted_depth"] > r["elevation"] + 0.3)
            for r in risk_assessment
        }

        if self.policy == "B1":
            alerts = [
                {"street_id": r["street_id"], "risk_level": "Warning"}
                for r in risk_assessment
            ]
        elif self.policy == "B2":
            alerts = [
                {"street_id": r["street_id"], "risk_level": r["risk_level"]}
                for r in risk_assessment
                if r["risk_level"] in ("Warning", "Critical")
            ]
        else:
            fatigue_state = {}
            for r in risk_assessment:
                sid = r["street_id"]
                s_res = [a for a in self.residents if a.street_id == sid]
                fatigue_state[sid] = round(
                    sum(a.fatigue for a in s_res) / max(1, len(s_res)), 2
                )

            if self.use_crewai and self.tick == 0:
                try:
                    crew = build_alert_crew(risk_assessment, fatigue_state, policy="B3")
                    crew_out = crew.kickoff()
                    self.crew_trace.append(
                        {"tick": self.tick, "agent_output": str(crew_out)}
                    )
                    alerts = json.loads(str(crew_out))
                    if not isinstance(alerts, list):
                        raise ValueError("Not a list")
                except Exception as e:
                    self.crew_trace.append(
                        {"tick": self.tick, "agent_output": f"CrewAI fallback used: {e}"}
                    )
                    alerts = self._rule_based_b3(risk_assessment, fatigue_state)
            else:
                alerts = self._rule_based_b3(risk_assessment, fatigue_state)

        for alert in alerts:
            is_false = not actual_flooded.get(alert["street_id"], False)
            self.total_alerts_sent += 1
            if is_false:
                self.false_alarms_sent += 1

            for res in self.residents:
                if res.street_id == alert["street_id"]:
                    res.alert_received = True
                    res.alert_risk = alert["risk_level"]
                    if getattr(res, "first_alert_tick", None) is None:
                        res.first_alert_tick = self.tick
                    if is_false:
                        self.residents_with_false_alarm.add(id(res))

            self.alert_log.append(
                {
                    "tick": self.tick,
                    "street_id": alert["street_id"],
                    "risk_level": alert["risk_level"],
                    "false_alarm": is_false,
                    "policy": self.policy,
                }
            )

        for res in self.residents:
            res.step()

        self.fatigue_history.append(
            sum(r.fatigue for r in self.residents) / max(1, len(self.residents))
        )

        self.tick += 1

    def _rule_based_b3(self, risk_assessment, fatigue_state):
        alerts = []
        for r in risk_assessment:
            sid = r["street_id"]
            elev = r["elevation"]
            pred = r["predicted_depth"]
            risk = r["risk_level"]

            if pred < elev + 0.1:
                continue

            last = self.last_alerted_tick.get(sid, -99)

            if risk == "Critical":
                if self.tick - last >= 2:
                    alerts.append({"street_id": sid, "risk_level": "Critical"})
                    self.last_alerted_tick[sid] = self.tick
            elif risk == "Warning":
                if fatigue_state.get(sid, 0) < 0.25 and (self.tick - last >= 3):
                    alerts.append({"street_id": sid, "risk_level": "Warning"})
                    self.last_alerted_tick[sid] = self.tick

        return alerts

    def metrics(self):
        total = len(self.residents)
        evacuated = sum(1 for r in self.residents if r.state == "evacuate")

        lags = [r.response_tick for r in self.residents if r.response_tick is not None]
        mean_lag = round(sum(lags) / len(lags), 2) if lags else 0.0

        mean_fatigue = (
            round(sum(self.fatigue_history) / len(self.fatigue_history), 3)
            if self.fatigue_history
            else 0.0
        )

        false_alarm_exposure = (
            round(len(self.residents_with_false_alarm) / total * 100, 1)
            if total
            else 0.0
        )

        return {
            "policy": self.policy,
            "evacuation_rate": round(evacuated / total * 100, 1),
            "mean_response_lag": mean_lag,
            "mean_fatigue": mean_fatigue,
            "false_alarm_exposure": false_alarm_exposure,
        }

    def save_csvs(self, results_dir="results"):
        os.makedirs(results_dir, exist_ok=True)
        if self.alert_log:
            with open(
                os.path.join(results_dir, f"alerts_log_{self.policy}.csv"),
                "w",
                newline="",
            ) as f:
                writer = csv.DictWriter(f, fieldnames=self.alert_log[0].keys())
                writer.writeheader()
                writer.writerows(self.alert_log)
        m = self.metrics()
        with open(
            os.path.join(results_dir, f"metrics_{self.policy}.csv"), "w", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=m.keys())
            writer.writeheader()
            writer.writerow(m)