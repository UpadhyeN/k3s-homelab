# Basic UAV telemetry simulator

One synthetic quadcopter sends MAVLink `HEARTBEAT` and `GLOBAL_POSITION_INT`
using pymavlink, at 1 Hz by default. It follows a repeating 60-second, 10 m
horizontal circle near 47.397742, 8.545594 at 500 m MSL / 10 m relative altitude.
The local flat-Earth conversion uses 111320 m per degree latitude and a cosine
correction for longitude. Velocities and heading follow the circle. Telemetry
is synthetic: there is no autopilot, command handling, mission or flight physics.

## Run locally

Use Python 3.12 or newer. From the repository root:

```sh
python3 -m venv /tmp/uav-simulator-venv
. /tmp/uav-simulator-venv/bin/activate
python -m pip install -r code/requirements-uav.txt
python code/uavsim/uav_simulator.py
```

In another terminal, use the same environment and start this receiver (starting
it before or after the sender works):

```sh
. /tmp/uav-simulator-venv/bin/activate
python - <<'PY'
from pymavlink import mavutil
receiver = mavutil.mavlink_connection('udpin:127.0.0.1:14550')
try:
    while True:
        message = receiver.recv_match(blocking=True, timeout=2)
        if message is not None:
            print(message, flush=True)
except KeyboardInterrupt:
    pass
finally:
    receiver.close()
PY
```

Stop either process with Ctrl+C. The sender also closes its connection and exits
successfully on SIGTERM within five seconds, even at the lowest configured rate.
It does not wait for a receiver or verify that packets arrive. Configuration,
DNS and local send errors cause a message on stderr and a nonzero exit. Startup
details appear on stdout.

| Environment variable | Default | Allowed values |
| --- | --- | --- |
| `MAVLINK_ENDPOINT` | `udpout:127.0.0.1:14550` | `udpout:<hostname-or-IPv4>:<port>`, port 1–65535 |
| `MAVLINK_SYSTEM_ID` | `1` | Integer 1–255 |
| `MAVLINK_COMPONENT_ID` | `1` | Integer 1–255 |
| `SIM_RATE_HZ` | `1` | Finite number 0.1–50 |

Empty settings are errors. IPv6, inbound UDP, serial and TCP are outside this
interface. For example:

```sh
MAVLINK_ENDPOINT=udpout:127.0.0.1:14551 MAVLINK_SYSTEM_ID=2 SIM_RATE_HZ=5 \
  python code/uavsim/uav_simulator.py
```

## Run as a pod in the repository's k3d/k3s cluster

**The manifest's default `127.0.0.1` is inside the pod. Only a receiver in the
same pod can observe that destination.** The default pod can run without a
receiver, but its packets are discarded. Before deploying for useful telemetry,
edit `MAVLINK_ENDPOINT` in `code/k8s/uav-simulator.yaml` to reach your receiver:

- For an existing in-cluster UDP receiver Service, an example is
  `udpout:mavlink-receiver.default.svc.cluster.local:14550`. You must supply that
  receiver and a UDP Service targeting its listening port; no such receiver is
  created by this manifest. The receiver must bind to its pod interface or
  `0.0.0.0`, rather than only loopback.
- For a receiver on your host, use an address routable from the pod and permit
  its UDP port in the host firewall. Host discovery depends on your Docker/WSL
  setup; host loopback is not the pod's loopback.

The repository Terraform defaults to cluster `dev` and context `k3d-dev`. With
that cluster already running and Docker, k3d and kubectl installed, run these
commands from the repository root. They build/import an image and deploy it
only when you choose to execute them:

```sh
docker build -f code/Dockerfile.uav-simulator -t uav-simulator:local code/
k3d image import uav-simulator:local -c dev
kubectl --context k3d-dev -n default apply -f code/k8s/uav-simulator.yaml
kubectl --context k3d-dev -n default rollout status deployment/uav-simulator --timeout=60s
kubectl --context k3d-dev -n default get pods -l app=uav-simulator
kubectl --context k3d-dev -n default logs deployment/uav-simulator
```

The single replica runs as UID/GID 10001, without cluster credentials, host
mounts or privileges, with CPU/memory limits. `IfNotPresent` uses the image
imported into k3d; rebuild and reimport your image after source changes, then
restart the Deployment to run the updated image. Startup logs confirm the
sender configuration, not receiver delivery or end-to-end health.

The existing port 8081 mapping is for HTTP and does not expose MAVLink UDP.
`kubectl port-forward` does not forward UDP. This sender opens an outbound
UDP socket and needs no inbound Kubernetes Service.

Remove only the simulator when finished:

```sh
kubectl --context k3d-dev -n default delete -f code/k8s/uav-simulator.yaml
```

## Verify

The implementation is `code/uavsim/uav_simulator.py`; its tests are in the sibling
`test/uavsim/test_uav_simulator.py`. With the UAV environment activated, run from
the repository root:

```sh
python -m unittest discover -s test -p 'test_*.py' -v
```

Tests cover configuration, trajectory/units, encoded MAVLink messages and real
UDP subprocess startup, source IDs, movement and SIGINT/SIGTERM shutdown.
Image build and pod execution require their respective local tools and runtime; local Python tests
alone do not establish that an image builds or that a cluster rollout succeeds.
