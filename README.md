# TWIN FORGE

## Synthetic engine evaluation and replay

[Research module](lab/study.py) · [Continuous evaluation](.github/workflows/engine-lab.yml)

From the repository root in a Python 3.12 environment, run

```sh
python -m pip install -r requirements.txt
python -m lab.study
python -m uvicorn lab.study:app --host 127.0.0.1 --port 8000
```

Open [the replay](http://127.0.0.1:8000), select overheating, play the sequence and export 48 readings. The evaluation saves metrics and holdout predictions under `lab/evidence`.

The experiment separated 120 simulated engines into 72 training, 24 calibration and 24 test units. On 1,152 held-out readings, the forest achieved an MAE of 129.95 simulated hours versus 279.40 for the training mean. Fault macro F1 was 0.906. The nominal 90% interval covered 93.75% of test readings. Rows within engines are correlated. These scores describe the generator and do not establish real aircraft performance. This software is for research and must never guide flight or maintenance decisions.


## AI-Enabled Real-Time Digital Twin for Aero Piston Engine Health Monitoring

Twin Forge is an AI-enabled digital twin system designed for real-time monitoring, fault prediction, Remaining Useful Life (RUL) estimation, and mission reliability assessment of aero piston engines used in MALE UAVs.

The system combines physics-based engine simulation with machine learning and AI-driven health assessment to provide an interactive view of engine condition and potential failures.

---

## 🚀 Key Features

- Real-time aero piston engine telemetry simulation
- Digital twin state monitoring
- Engine Health Index calculation
- AI-based anomaly detection
- Fault classification and fault probability estimation
- Remaining Useful Life (RUL) prediction
- Mission reliability assessment
- Engine degradation tracking
- Multiple fault simulation scenarios
- Interactive Streamlit monitoring dashboard
- FastAPI backend for simulation and AI services

---

## 🧠 System Capabilities

The digital twin continuously evaluates simulated engine parameters including:

- RPM
- Torque
- Power
- Throttle
- Engine Load
- Oil Temperature
- Cylinder Head Temperature
- Exhaust Gas Temperature (EGT)
- Oil Pressure
- Fuel Flow
- Vibration
- Engine Hours

These parameters are processed to estimate:

**Health → Anomaly → Fault → Degradation → RUL → Mission Reliability**

---

## ⚙️ Fault Scenarios

The dashboard supports demonstration scenarios such as:

1. Normal Operation
2. Overheating
3. Low Oil Pressure
4. High Vibration
5. Combustion Anomaly

Each scenario modifies engine conditions and allows the system to demonstrate how the digital twin responds to abnormal operating conditions.

---

## 🏗️ Architecture

```text
                    ┌─────────────────────┐
                    │   Engine Simulator  │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │   Digital Twin      │
                    │   Engine State      │
                    └──────────┬──────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
       ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
       │ Anomaly     │  │ Fault       │  │ Degradation │
       │ Detection   │  │ Detection   │  │ & RUL       │
       └──────┬──────┘  └──────┬──────┘  └──────┬──────┘
              │                │                │
              └────────────────┼────────────────┘
                               ▼
                    ┌─────────────────────┐
                    │ Mission Reliability │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ Streamlit Dashboard │
                    └─────────────────────┘
```
