import numpy as np
from fastapi.testclient import TestClient
from lab.study import app, models, trajectory, FEATURES, FAULTS, infer

client = TestClient(app)


def test_split():
    reg, _, radius, mean, holdout = models()
    assert set(holdout.unit) == set(range(96,120))
    assert not {"remaining","engine_hours","truth","unit"} & set(reg.feature_names_in_)
    assert 0 < radius < 600
    assert abs(holdout.remaining-reg.predict(holdout[FEATURES])).mean() < abs(holdout.remaining-mean).mean()


def test_replay():
    assert client.get("/").status_code == 200
    for fault in FAULTS:
        rows = client.get("/series",params={"scenario":fault}).json()
        assert len(rows)==48 and rows[0]["truth"]=="normal" and rows[-1]["truth"]==fault
        assert all(0<=r["lower"]<=r["estimate"]<=r["upper"] for r in rows)
    assert client.get("/series?scenario=bad").status_code==422
    assert client.get("/series?scenario=normal&unit=2").status_code==422


def test_ingest():
    row=trajectory(200)[FEATURES].iloc[0].to_dict()
    res=client.post("/reading",json=row).json()
    assert np.isclose(res["power_kw"],row["rpm"]*row["torque"]*np.pi/30000)
    assert client.post("/reading",json={**row,"rpm":-2}).status_code==422
    assert client.post("/reading",json={**row,"unit":1}).status_code==422


