# ShiftWatch contract

## How to push your work

Repository: https://github.com/Siri-2030/TCS-Hackthon_AI

The lead adds each member under Settings > Collaborators. Accept the invite before you push.

| Who | Branch | Folders |
| --- | --- | --- |
| Member 2 | `m2-ml` | `ml/` |
| Member 3 | `m3-api` | `api/` |
| Member 4 | `m4-web` | `web/` |
| Member 5 (lead) | `m5-integration` | `data/`, `ai/`, `deploy/` |

First time (replace `m3-api` and `api` with yours):

```
git clone https://github.com/Siri-2030/TCS-Hackthon_AI.git
cd TCS-Hackthon_AI
git checkout -b m3-api
# copy your folder into this directory
git add api
git commit -m "api: first version"
git push -u origin m3-api
```

After that, every 20 minutes:

```
git add api
git commit -m "api: what changed"
git pull --no-rebase --no-edit origin main
git push
```

- Do not push to `main`. The lead merges your branch into `main`.
- Edit only your folders. Never commit API keys or `.env`.
- GitHub does not accept your account password on push. Sign in through the browser prompt or use a personal access token.
- Tell the lead after your first push.

## Stack and ownership

Python 3.12, FastAPI, SQLite (escalations), scikit-learn, plain HTML and JavaScript served by the same app.

```
data/    Member 5   get_lines() -> [Line], get_history()
ml/      Member 2   predict(values), metrics(), level(p), train()
api/     Member 3   app in api/main.py, serves web/     run: uvicorn api.main:app
web/     Member 4   index.html, app.js, styles.css
ai/      Member 5   explain(line, risk, role) -> text
deploy/  Member 5   Dockerfile, tests, README, requirements.txt
```

## Data

```
Line  {"id":"L2","name":"CNC machining","asset":"Spindle CNC-07","units":620,"margin":900,
       "penalty":450000,"order":"Brake housings, ships 15 Dec",
       "values":{"vib":7.4,"pm":18,"cover":26,"delay":2,"defect":3.1,"att":91,"change":8,"notes":3},
       "note_log":["06:40 Spindle noise on CNC-07."]}
History item  {"values":{8 keys},"disrupted":0 or 1}     3,000 items
```

| Key | Meaning | Unit | Healthy | Range |
| --- | --- | --- | --- | --- |
| vib | Machine vibration | mm/s | 2.8 | 1.5-9 |
| pm | Preventive maintenance overdue | days | 0 | 0-30 |
| cover | Material stock cover (lower is worse) | hours | 36 | 2-48 |
| delay | Inbound supplier delay | hours | 0 | 0-24 |
| defect | Defect rate | % | 1.2 | 0.5-8 |
| att | Skilled-operator attendance (lower is worse) | % | 96 | 65-100 |
| change | Schedule change from plan | % | 3 | 0-40 |
| notes | Operator issue notes, last 24 h | count | 0 | 0-6 |

## API

```
GET   /health
GET   /api/risks?role=manager|supervisor|maintenance   list of RiskItem, ranked for the role
GET   /api/risks/{line_id}?role=...                    one RiskItem
  RiskItem = Line fields + p, rupees_at_risk, drivers, explanation, level,
             actions: [{id, label, owner, cost}]
  drivers  = [{key, value, contribution}]

POST  /api/simulate          {line_id, action_id} or {line_id, values}, not both
  -> {p, rupees_at_risk, drivers, values, level}

GET   /api/escalations       [{id, line_id, action_id, owner, status, created_at}]
POST  /api/escalations       {line_id, action_id} -> escalation with status "open"
PATCH /api/escalations/{id}  {status} -> updated escalation
  status: open -> acknowledged -> closed

GET   /api/metrics
  {lines, high_risk, rupees_at_risk, model_recall, model_precision, limit_recall, limit_precision}
  lines = number of lines; high_risk = lines with p >= 0.6; recall and precision are 0 to 1
```

## Actions

Effects are target values, not amounts to subtract. For `cover` and `att` use max(current, target), for all others min(current, target).

| action_id | Owner | Cost (Rs) | Targets |
| --- | --- | --- | --- |
| machine_inspect | Maintenance | 18000 | vib 3.2, pm 0, notes 0 |
| machine_slow | Supervisor | 9000 | vib 5.0 |
| material_expedite | Stores | 22000 | delay 2, cover 24 |
| material_resequence | Supervisor | 8000 | cover 18 |
| quality_verify | Quality | 12000 | defect 2.0, notes 0 |
| workforce_reassign | Supervisor | 14000 | att 94 |
| demand_freeze | Plant manager | 6000 | change 8 |

## Model

- `level(p)`: "ok" (p < 0.3), "watch", "critical" (p >= 0.6). Only `ml/` holds the cut-offs. Metrics are measured at 0.3.
- Member 2 runs `ml.train()` once on real data and commits `ml/model.joblib` and `ml/metrics.json` (check `"data_source": "data"`). No retraining in the Docker build.
- Pins: numpy 2.5.4, joblib 1.6.0, scikit-learn 1.9.1. Image: `python:3.12`.
- Set `API_STRICT=1` only after the model files are committed.
