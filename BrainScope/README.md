# BrainScope

Type a situation and watch which parts of the brain respond, in what order, and why.

An AI turns the text into a list of features, such as "seeing" or "outside danger". A Python model with one function per brain region then simulates how activity spreads between 43 regions. The AI never chooses the regions.

**This is a simplified educational model. It is not a brain scan and not medical advice.**

## Set up

You need Python 3.11 or newer and a recent Node.js (built with version 26).

```bash
python3 -m venv backend/.venv && backend/.venv/bin/pip install -e "backend[dev]"
```

```bash
npm --prefix frontend install
```

The example prompts work straight away. Your own prompts need an Anthropic API account. Either sign in with Anthropic's `ant` command (`ant auth login`), or set `ANTHROPIC_API_KEY` in the terminal that runs the server. Never put a key in this folder.

## Run

Start the server:

```bash
backend/.venv/bin/python -m brainscope
```

In a second terminal, start the app, then open http://localhost:5173:

```bash
npm --prefix frontend run dev
```

## Check

```bash
cd backend && .venv/bin/pytest && .venv/bin/ruff check .
```

```bash
npm --prefix frontend run lint && npm --prefix frontend run build
```

`backend/.venv/bin/python backend/tools/live_check.py` tests the real AI. It makes at least 22 paid requests.

## Settings

| Variable | Default | Purpose |
|---|---|---|
| `BRAINSCOPE_MODEL` | `claude-haiku-5-5` | Claude model that reads the prompt |
| `BRAINSCOPE_HOST`, `BRAINSCOPE_PORT` | `127.0.0.1`, `8000` | Where the server listens |
| `BRAINSCOPE_ORIGINS` | local addresses | Web addresses allowed to call the server, separated by commas |
| `VITE_API_URL` | `http://127.0.0.1:8000` | Server address built into the front end (see `frontend/.env.example`) |

## Where things are

- `backend/brainscope/regions.py`: the 43 region functions
- `backend/brainscope/data/connections.csv`: the connections between them
- `backend/brainscope/simulate.py`: the simulation
- `frontend/src/brainScene.ts` and `regionGeometry.json`: the 3D brain
- `docs/tuning.md`: which numbers changed, and which are chosen
- `docs/measurements.md`: speed and browser checks
- `specs/brainscope.md`: the full specification and sources
