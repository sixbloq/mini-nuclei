# Mini-Nuclei

**English** | [Español](README.es.md)

[![Tests](https://github.com/sixbloq/mini-nuclei/actions/workflows/tests.yml/badge.svg)](https://github.com/sixbloq/mini-nuclei/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Templates](https://img.shields.io/badge/templates-YAML-informational)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

A small web scanner driven by YAML templates, inspired by
[Nuclei](https://github.com/projectdiscovery/nuclei). It sends requests to the
paths declared in each template and reports matches based on HTTP status,
words, regex or headers.

> **Use it only on sites you own or have written authorization to test.**
> Scanning third-party systems may be illegal.

## Features

- **YAML templates** with `id`, `info` (name, severity, tags, description) and
  one or more `requests`.
- **Matchers**: `status`, `word`, `regex` and `header`, combinable with
  `and`/`or`, negatable with `negative: true`, over body, headers or both.
- **10 built-in templates**: exposed `.env`, exposed `.git`, directory listing,
  phpinfo, Apache server-status, missing security headers, robots.txt
  disclosure, backup files, Swagger UI and HTTP TRACE.
- **Concurrent scanning** by target (`-c`), per-request timeout, optional
  requests-per-second limit.
- **Redirects, TLS verification toggle, custom headers and User-Agent.**
- **Filters** by severity, tags and excluded tags.
- **Text or JSON reports**, `--silent` and `--debug` modes.
- **Exit codes** for CI: `0` clean, `1` findings, `2` error.
- **Tests** with a real local HTTP server.

## Installation

Requires Python 3.10+.

```bash
git clone https://github.com/sixbloq/mini-nuclei.git
cd mini-nuclei
python -m venv .venv
.venv/bin/pip install -e .
```

## Usage

```bash
# Scan a local server with every built-in template
.venv/bin/mininuclei -u http://127.0.0.1:8000

# Only high/critical templates, JSON report
.venv/bin/mininuclei -u https://example.com -s high,critical --json report.json

# Targets from a file, filter by tags
.venv/bin/mininuclei -l targets.txt --tags exposure,config

# Your own templates
.venv/bin/mininuclei -u http://host -t my-templates/

# List the available templates
.venv/bin/mininuclei --list-templates
```

### Options

| Option | Description | Default |
| --- | --- | --- |
| `URL...` / `-u URL` | Target(s), repeatable | — |
| `-l ARCHIVO` | File with one target per line | — |
| `-t RUTA` | Template file or directory, repeatable | built-in |
| `-s LISTA` | Severity filter (`info,low,medium,high,critical`) | all |
| `--tags` / `--exclude-tags` | Filter by template tags | — |
| `-c N` | Targets scanned in parallel | `10` |
| `--timeout S` | Per-request timeout | `10` |
| `-H 'Clave: Valor'` | Extra header, repeatable | — |
| `--insecure` | Skip TLS verification | off |
| `--rate-limit N` | Max requests per second | unlimited |
| `--user-agent` | User-Agent header | `mininuclei/0.1` |
| `--json ARCHIVO` | Save the report as JSON | — |
| `--silent` / `--debug` | Only matches / request trace | off |
| `--list-templates` | Show templates and exit | — |

### Sample output

```
Mini-Nuclei: 1 objetivo(s), 10 plantilla(s), concurrencia 10

[ALTO    ] exposed-env              http://127.0.0.1:8899/.env
           Archivo .env expuesto  (status 200; regex: (?m)^[A-Z][A-Z0-9_]+=)
[ALTO    ] exposed-git              http://127.0.0.1:8899/.git/config
           Repositorio .git expuesto  (status 200; palabra(s): [core])
[MEDIO   ] security-headers         http://127.0.0.1:8899/
           Faltan cabeceras de seguridad  (status 200; NO strict-transport-security: (ausente))
[BAJO    ] http-methods             http://127.0.0.1:8899/
           Método HTTP TRACE habilitado  (allow: GET, POST, OPTIONS, TRACE)
[INFO    ] robots-txt               http://127.0.0.1:8899/robots.txt
           robots.txt con rutas ocultas  (status 200; palabra(s): Disallow:)

Resumen: 2 alto, 1 medio, 1 bajo, 1 info
```

CLI messages are currently in Spanish.

## Writing templates

A template is a YAML file like `mininuclei/templates/exposed-env.yaml`:

```yaml
id: exposed-env
info:
  name: Archivo .env expuesto
  severity: high
  description: El servidor sirve un archivo .env con variables sensibles.
  tags: [exposure, config, secrets]
requests:
  - method: GET
    paths:
      - /.env
      - /.env.bak
    matchers:
      - type: status
        status: [200]
      - type: regex
        regex:
          - "(?m)^[A-Z][A-Z0-9_]+="
    matchers_condition: and
```

| Request field | Description |
| --- | --- |
| `method` | HTTP method (default `GET`) |
| `paths` | Paths appended to the target base URL |
| `headers` / `body` | Optional request headers and body |
| `matchers` | One or more matchers (required) |
| `matchers_condition` | `and` / `or` across matchers (default `or`) |
| `follow_redirects` | Follow 3xx (default `true`) |

| Matcher | Fields | Matches when |
| --- | --- | --- |
| `status` | `status: [200, 302]` | The status code is in the list |
| `word` | `words`, `condition`, `part` | The text contains any/all words |
| `regex` | `regex`, `condition`, `part` | Any/all regexes find a match |
| `header` | `header`, `words` | The header exists (and contains a word) |

Every matcher accepts `negative: true` (invert) and `part: body|headers|all`
for text matchers.

## JSON report

```json
{
  "generated_at": "2026-12-08T10:00:00",
  "targets": ["http://127.0.0.1:8899"],
  "templates": 10,
  "summary": { "critical": 0, "high": 2, "medium": 1, "low": 1, "info": 1 },
  "matches": [
    {
      "template_id": "exposed-env",
      "name": "Archivo .env expuesto",
      "severity": "high",
      "target": "http://127.0.0.1:8899",
      "url": "http://127.0.0.1:8899/.env",
      "detail": "status 200; regex: (?m)^[A-Z][A-Z0-9_]+="
    }
  ]
}
```

## How it works

```
templates (YAML) -> validation/filters
targets -> for each template request and path:
  HTTP request -> response -> matchers -> match report
```

Targets are scanned concurrently with a thread pool; each target walks the
templates sequentially. One match is reported per template and URL.

## Limitations

- HTTP/HTTPS only: no DNS, raw sockets or headless browser.
- No fuzzing, payload injection or authenticated flows.
- One request per path, no retries (a failed request is skipped).
- Built-in templates are generic examples, not a full vulnerability database.
- `--rate-limit` is global, not per host.

## Development

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Project layout:

```
mini-nuclei/
├── mininuclei/
│   ├── models.py      # Template, Matcher, Response, Match
│   ├── templates.py   # YAML loading, validation and filters
│   ├── matchers.py    # matcher evaluation
│   ├── client.py      # http.client wrapper, redirects, rate limit
│   ├── engine.py      # concurrent scan orchestration
│   ├── cli.py         # arguments and reports
│   └── templates/     # 10 built-in YAML templates
├── tests/
│   ├── test_matchers.py
│   ├── test_templates.py
│   └── test_integration.py
├── requirements.txt
└── pyproject.toml
```

## License

MIT. See [LICENSE](LICENSE).
