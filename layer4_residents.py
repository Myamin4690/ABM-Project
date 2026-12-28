import random
import mesa

class ResidentAgent(mesa.Agent):
    def __init__(self, model, street_id, elevation):
        super().__init__(model)
        self.street_id = street_id
        self.elevation = elevation
        self.risk_threshold = random.uniform(0.3, 0.8)
        self.trust = random.uniform(0.5, 0.9)
        self.fatigue = 0.0
        self.past_experience = random.choice([0, 1])
        self.state = "stay"
        self.alert_received = False
        self.alert_risk = "Low"
        self.first_alert_tick = None
        self.response_tick = None
        self.alerts_received_count = 0

    def step(self):
        # 1. Fatigue dynamics
        if self.alert_received:
            self.fatigue = min(1.0, self.fatigue + 0.12)
            self.trust = min(1.0, self.trust + 0.01)
            self.alerts_received_count += 1
        else:
            self.fatigue = max(0.0, self.fatigue - 0.06)
            self.trust = max(0.0, self.trust - 0.005)

        # 2. Warning fatigue causes residents to ignore alerts
        ignored = False
        if self.alert_received and random.random() < (self.fatigue * 0.65):
            ignored = True

        # 3. Perceived risk
        risk_map = {"Low": 0.1, "Advisory": 0.35, "Warning": 0.65, "Critical": 0.9}
        perceived = risk_map.get(self.alert_risk, 0.1)

        # 4. Decision
        effective_threshold = (
            self.risk_threshold
            + (0.30 * self.fatigue)
            - (0.10 * self.past_experience)
        )

        if not ignored and perceived > effective_threshold and self.trust > 0.3:
            if self.state == "stay":
                self.state = "prepare"
            elif self.state == "prepare":
                self.state = "evacuate"
                if self.response_tick is None:
                    base = self.first_alert_tick if self.first_alert_tick is not None else self.model.tick
                    self.response_tick = self.model.tick - base

        self.alert_received = False