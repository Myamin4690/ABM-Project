from crewai import Agent, Task, Crew, Process, LLM

def build_alert_crew(risk_assessment, fatigue_state, policy="B3"):
    """
    risk_assessment: list of dicts from layer2 (street_id, risk_level, predicted_depth, ...)
    fatigue_state: dict street_id -> average fatigue
    Returns a Crew whose output is a list of alert decisions.
    """
    llm = LLM(model="gemini/gemini-flash-latest", temperature=0.2)

    monitoring_agent = Agent(
        role="Flood Monitoring Agent",
        goal="Assess flood severity and lead time from sensor-derived risk data",
        backstory=(
            "You are a hydrological monitoring expert. You read predicted water depth "
            "and street elevation, and summarize which streets are Critical or Warning."
        ),
        llm=llm,
        verbose=False,
    )

    strategy_agent = Agent(
        role="Alert Strategy & Personalization Agent",
        goal="Decide which streets should receive alerts and at what cadence, minimizing fatigue",
        backstory=(
            "You are a risk communication expert. You avoid over-alerting low-risk streets "
            "and streets where residents already show high fatigue. For Critical risk, always alert. "
            "For Warning risk, alert only if street fatigue is below 0.4. For Low/Advisory, do not alert."
        ),
        llm=llm,
        verbose=False,
    )

    dispatch_agent = Agent(
        role="Dispatch Agent",
        goal="Generate final alert messages for the selected streets",
        backstory=(
            "You are an emergency communication operator. For each selected street, "
            "produce a short alert with street name, risk level, predicted depth, and recommended action."
        ),
        llm=llm,
        verbose=False,
    )

    task1 = Task(
        description=(
            f"Risk assessment JSON: {risk_assessment}\n"
            "List every street with risk_level Critical or Warning. Keep it concise."
        ),
        agent=monitoring_agent,
        expected_output="A short list of Critical/Warning streets.",
    )

    task2 = Task(
        description=(
            f"Policy: {policy}. Fatigue state by street: {fatigue_state}.\n"
            "Apply the policy rules: Critical always alert; Warning only if fatigue < 0.4; "
            "Low/Advisory never alert. Return a JSON list of objects with keys: "
            "street_id, risk_level, reason."
        ),
        agent=strategy_agent,
        expected_output="JSON list of alert decisions.",
    )

    task3 = Task(
        description=(
            "For each street selected by the Strategy Agent, generate a final alert message. "
            "Return JSON list with keys: street_id, risk_level, predicted_depth, message, channel. "
            "Channel is 'SMS' for Critical, 'Push' for Warning."
        ),
        agent=dispatch_agent,
        expected_output="JSON list of final alert records.",
    )

    return Crew(
        agents=[monitoring_agent, strategy_agent, dispatch_agent],
        tasks=[task1, task2, task3],
        process=Process.sequential,
        verbose=False,
    )