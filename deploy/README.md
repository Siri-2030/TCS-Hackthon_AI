# Deploy

## Run locally (from the repo root)
    pip install -r deploy/requirements.txt
    uvicorn api.main:app --reload          # before the API exists: deploy.hello:app
    python -m pytest ai deploy

## Docker
    docker build -f deploy/Dockerfile -t app .
    docker run -p 8000:8000 app

## Hosting (Render)
New Web Service, connect the repo, runtime Docker, Dockerfile path `deploy/Dockerfile`,
build context `.`, health check path `/health`.

## Environment variables
| Name | Purpose |
|---|---|
| LLM_API_KEY | Optional. Without it, explanations use the template |
| LLM_BASE_URL | OpenAI-compatible base URL of your provider |
| LLM_MODEL | Model name from your provider |
| APP_MODULE | `api.main:app` for the real app |

## Switching to the real app (Merge 1)
Set `APP_MODULE=api.main:app` on the host and redeploy.

## Tests against the live site
    BASE_URL=https://your-app-address python -m pytest deploy
This creates one escalation and closes it.
