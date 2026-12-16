# Home lab

## what
The goal is to simulate edge devices using k3d. Keep everything lightweight, secure and possible open source baremetal.

![Main_idea](./images/main_idea.png)

## Agent development workflow

See [the agent workflow guide](agents/README.md) for the coordinator, specialist roles, handoff rules, and an example task request.

## Run the Python hello world agent

The example in [`code/hello_agent.py`](code/hello_agent.py) uses Ollama's Python
library to let your local `qwen3:4b` model call a greeting function. Keep your
existing `ollama` container running with port `127.0.0.1:11434` published.

From the repository root:

```sh
cd code
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python hello_agent.py
```

To greet someone by name, run `python hello_agent.py Nachiket`.
See the [Python agent setup](code/README.md#python-agent-with-local-ollama)
for server/model configuration and troubleshooting.

## UAV telemetry simulator

The Python simulator sends MAVLink heartbeat and simulated moving-position
telemetry over UDP. See [the UAV simulator guide](code/README-uav-simulator.md)
for local setup, receiver configuration, and k3s deployment instructions.

## Tests

Tests live in the top-level `test/` folder alongside `code/`, using
`test_<module>.py` and mirroring source subfolders. For example,
`code/uavsim/uav_simulator.py` is tested by `test/uavsim/test_uav_simulator.py`.

With the UAV Python environment activated, run the Python tests from the repository root:

```sh
python -m unittest discover -s test -p 'test_*.py' -v
```
