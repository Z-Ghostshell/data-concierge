# Data Concierge

Data Concierge runs YAML pipelines that collect data, normalize it, and store it as versioned signals. A pipeline is a small graph of nodes: sources, transforms, and sinks. The included examples pull a weather forecast, aviation arrivals, RSS feeds, and web pages, and they do not need a paid data vendor.

The API and scheduler are Python. The UI is a React app in `frontend/`.

## Quickstart

```sh
make up
```

That builds the API, scheduler, and UI, starts Postgres on port 5436 and Redis on 6379, applies migrations, and loads the example pipelines. Open http://localhost:3041. The API is at http://localhost:8030.

The weather example (`examples/pipelines/templates/weather/weather_forecast_ingest.yaml`) calls Open-Meteo and writes a signal entity named `weather`. Trigger it from the UI or:

```sh
docker compose exec api pipeline list
docker compose exec api run trigger weather_forecast_ingest
```

Copy `.env.example` to `.env` before you need an LLM or the optional OpenSky and Parallel keys. `make up` creates `.env` from the example if you do not have one.

## Local Python and Node

Requires Python 3.11 or 3.12, [uv](https://docs.astral.sh/uv/), and Node 20.

```sh
make install
make test
make lint
make fe-dev
```

`make fe-dev` serves the UI at http://localhost:3041 and proxies `/api` to http://localhost:8030. Run the API yourself against the compose Postgres:

```sh
docker compose up postgres redis -d
export DATABASE_URL=postgresql://postgres:postgres@localhost:5436/data_concierge
export SIGNAL_STORE_DATABASE_URL="$DATABASE_URL"
uv run data-concierge database upgrade
uv run data-concierge server start
```

## Configuration

Settings come from the environment. See `.env.example`.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | App database. Signal tables live here too. |
| `SIGNAL_STORE_DATABASE_URL` | Signal reads and writes. Point it at the same database locally. |
| `WORKER_STATE_REDIS_URL` | Progress for worker runs. |
| `PIPELINES_CONFIG_DIR` | Directory auto-loaded on API startup. Default in the image is `/app/examples/pipelines`. |
| `LLM_ROUTER_BASE_URL` / `LLM_ROUTER_API_KEY` | OpenAI-compatible chat endpoint for LLM nodes. `OPENAI_BASE_URL` and `OPENAI_API_KEY` are accepted as fallbacks. |
| `PARALLEL_API_KEY` | Optional. Parallel site crawler. |
| `OPENSKY_CLIENT_ID` / `OPENSKY_CLIENT_SECRET` | Optional. Aviation arrivals. |

Node environments in the UI store the same keys per profile, so a pipeline can use a different endpoint than the process environment.

## Layout

```text
data_concierge_app/    API, engine, nodes
alembic/               schema migrations
examples/pipelines/    pipelines you can load
examples/config/       crawler specs for the site-crawler examples
frontend/              React UI
tests/
```

Pipelines under `examples/pipelines/templates/` are the supported starting point: weather, aviation, RSS, signal JSON analysis, and two site crawlers.

## License

MIT. See [LICENSE](LICENSE).
