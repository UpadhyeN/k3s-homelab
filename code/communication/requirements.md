# Requirements

Status: ready for Testing and Coding Agents.

## Approved workflow

1. Use the role definitions in `agents/`.
2. The Requirements Agent gathers and clarifies requirements first.
3. Give the resulting requirements to the Testing and Coding Agents, which work in parallel. The Testing Agent writes tests before application implementation, as required by its role definition.
4. Put new application work in `code/`.
5. Maintain three summary files in `code/`, one for each agent.

## Approved application scope

The user clarified: "just simple expose one endpoint that will say hello world".

Build a minimal Go HTTP service using the standard library. The following concrete HTTP and implementation defaults complete that request without adding application features.

## HTTP contract

| Request | Required response |
| --- | --- |
| `GET /` | HTTP `200 OK`, `Content-Type: text/plain; charset=utf-8`, body exactly `hello world` (11 bytes, no trailing newline). |
| Any method other than `GET` on `/` | HTTP `405 Method Not Allowed`, `Allow: GET`; error body is unspecified. |
| Any request whose URL path is not `/` | HTTP `404 Not Found`; error body is unspecified. |

Routing uses the URL path; query parameters do not change the root response. Path matching is exact: `/hello` and `/anything/nested` are unknown paths. Check the path before the method, so a non-GET request to an unknown path returns `404`. `HEAD` is not a supported method and receives `405` on `/`.

## Implementation and test integration

- Application and tests live under `code/` in Go package `main`.
- Expose `func NewHandler() http.Handler` so tests can exercise HTTP behavior with `net/http/httptest` without binding a network port.
- `main` starts the service on `:8080`; users can request `http://localhost:8080/`.
- Provide a minimal `go.mod` and use no third-party dependencies.
- No storage, authentication, cluster integration, configuration framework, or additional endpoints are needed.
- Testing Agent owns test files; Coding Agent must not change tests or these requirements. Coding Agent may prepare implementation structure in parallel and must read the tests before finalizing handler functionality. Respect the Coding Agent's five-attempt limit.

## Acceptance criteria

1. `GET /` returns the exact successful status, content type, and body above, including on repeated requests.
2. `GET /?name=test` returns the same success response.
3. Representative unsupported methods on `/`, including `POST`, `PUT`, `DELETE`, and `HEAD`, return `405` with `Allow: GET`.
4. Unknown paths return `404`, including nested paths and requests using unsupported methods.
5. From `code/`, `go run .` starts the service on port `8080`, and `curl http://localhost:8080/` prints `hello world`.
6. The Testing Agent's independent HTTP tests pass with `go test ./...` from `code/`; report any execution blocker honestly.
