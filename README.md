# TACTILE

[![Lint-free](https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks/actions/workflows/lint.yml/badge.svg)](https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks/actions/workflows/lint.yml)
[![Machine Learning Client CI](https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks/actions/workflows/machine-learning-client.yml/badge.svg)](https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks/actions/workflows/machine-learning-client.yml)
[![Web App CI](https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks/actions/workflows/web-app.yml/badge.svg)](https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks/actions/workflows/web-app.yml)

TACTILE is an interactive music making platform where users can upload everyday sounds to view summary statistics about them and turn them into instruments and layer them together to create music compositions with the help of an ML client

## Team

- [Robert](https://github.com/rfang1224)
- [Belle](https://github.com/nonyembaezue)
- [Ben](https://github.com/benzaslavsky)
- [Sally](https://github.com/sallyhegab)
- [Selma](https://github.com/berrizy)

## Architecture

The system runs with 3 docker containers:

- MongoDB: The database
- Web-App: The python flask web app application
- Machine-Learning-Client: The machine learning client that processes and analyzes audio

## Prerequisites

- Git
- Docker and Docker Compose
- Python 3 with `pip` and `pipenv`

## Configuration

1. copy the example env file with dummy variables into the repo root:

MacOS/Linux:

```bash
cp .env.example .env
```

Windows Powershell:

```bash
Copy-Item .env.example .env
```

2. Open `.env` and replace `SECRET_KEY` with your string.

| Variable | Description |
| :--- | :--- |
| `MONGO_URI` | MongoDB connection string |
| `MONGO_DBNAME` | MongoDB database name |
| `SECRET_KEY` | Secret key used Flask for sessions and authentication |

When you use Docker Compose, `MONGO_URI` and `MONGO_DBNAME` are set for you in `docker-compose.yml`.

## Dependencies

Python dependencies for `web-app` and `machine-learning-client` are specified in each subsystem's `Pipfile` and `Pipfile.lock` and installed automatically during docker container building

## Running the app

1. Clone the repo

```bash
git clone https://github.com/software-students-fall2026/containerized-app-exercise-team-thanks.git
```

2. Create your env file in repo root and replace the variables with the correct values

MacOS/Linux:

```bash
cp .env.example .env
```

Windows Powershell:

```bash
Copy-Item .env.example .env
```

3. Build and start all containers

```bash
docker compose up --build
```

4. Open web app

open web app in your browser at `http://localhost:5001`

5. Stopping the web app

```bash
docker compose down
```

No starter data is required. To fill your account with five sample sounds, sign up first and then run:

docker compose exec web-app python seed.py <your-username>

## Running tests

Each subsystem has its own dependencies in its `Pipfile`. To run a subsystem's tests:

1. Install pipenv:

```bash
pip install pipenv
```

2. Go into the subsystem folder, either `web-app` or `machine-learning-client`:

```bash
cd web-app
```

3. Install its dependencies, including the test tools:

```bash
pipenv sync --dev
```

4. Run the tests with a coverage report:

```bash
pipenv run pytest --cov=.
```