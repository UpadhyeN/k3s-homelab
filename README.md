# Home lab

## what
The goal is to simulate edge devices using k3d. Keep everything lightweight, secure and possible open source baremetal.

![Main_idea](./images/main_idea.png)

## Agent development workflow

See [the agent workflow guide](agents/README.md) for the coordinator, specialist roles, handoff rules, and an example task request.

## Repository structure

- `code/` contains application source, dependencies, Dockerfiles and application documentation.
- `test/` mirrors the application directories for tests.
- `deploy/terraform/` provisions the local k3d clusters.
- `deploy/ansible/` contains infrastructure configuration.
- `deploy/k8s/` contains Kubernetes workload manifests.
- `deploy/local-ollama/` contains the Docker Compose stack and its runtime configuration.

## Applications

- [UAV telemetry simulator](code/uavsim/README.md) sends MAVLink heartbeat and simulated moving-position telemetry over UDP. The guide covers local setup, receiver configuration and k3s deployment.
- [Ollama monitor](code/ollama_monitor/README.md) forwards inference requests and provides metrics and historical measurements. See the [local Ollama stack](deploy/local-ollama/README.md) for running the services and dashboards.

## Tests

Tests live in the top-level `test/` folder alongside `code/`, using
`test_<module>.py` and mirroring source subfolders. For example,
`code/uavsim/uav_simulator.py` is tested by `test/uavsim/test_uav_simulator.py`.

With the UAV Python environment activated, run the Python tests from the repository root:

```sh
python -m unittest discover -s test -p 'test_*.py' -v
```
