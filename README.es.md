# Mini-Nuclei

**Español** | [English](README.md)

[![Tests](https://github.com/sixbloq/mini-nuclei/actions/workflows/tests.yml/badge.svg)](https://github.com/sixbloq/mini-nuclei/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Templates](https://img.shields.io/badge/plantillas-YAML-informational)
[![License: MIT](https://img.shields.io/badge/licencia-MIT-yellow.svg)](LICENSE)

Escáner web pequeño guiado por plantillas YAML, inspirado en
[Nuclei](https://github.com/projectdiscovery/nuclei). Envía peticiones a las
rutas declaradas en cada plantilla y reporta coincidencias por código de
estado, palabras, regex o cabeceras HTTP.

> **Úsalo solo en sitios que te pertenezcan o para los que tengas autorización
> escrita.** Escanear sistemas de terceros puede ser ilegal.

## Características

- **Plantillas YAML** con `id`, `info` (nombre, gravedad, etiquetas,
  descripción) y una o más `requests`.
- **Matchers**: `status`, `word`, `regex` y `header`, combinables con
  `and`/`or`, invertibles con `negative: true`, sobre cuerpo, cabeceras o ambos.
- **10 plantillas incluidas**: `.env` expuesto, `.git` expuesto, listado de
  directorios, phpinfo, server-status de Apache, cabeceras de seguridad
  ausentes, robots.txt, copias de seguridad, Swagger UI y TRACE.
- **Escaneo concurrente** por objetivo (`-c`), timeout por petición y límite
  opcional de peticiones por segundo.
- **Redirecciones, verificación TLS opcional, cabeceras y User-Agent propios.**
- **Filtros** por gravedad, etiquetas y etiquetas excluidas.
- **Informes de texto o JSON**, modos `--silent` y `--debug`.
- **Códigos de salida** para CI: `0` limpio, `1` hallazgos, `2` error.
- **Tests** con un servidor HTTP local real.

## Instalación

Requiere Python 3.10+.

```bash
git clone https://github.com/sixbloq/mini-nuclei.git
cd mini-nuclei
python -m venv .venv
.venv/bin/pip install -e .
```

## Uso

```bash
# Escanear un servidor local con todas las plantillas incluidas
.venv/bin/mininuclei -u http://127.0.0.1:8000

# Solo plantillas altas/críticas, informe JSON
.venv/bin/mininuclei -u https://ejemplo.com -s high,critical --json informe.json

# Objetivos desde archivo, filtrando por etiquetas
.venv/bin/mininuclei -l objetivos.txt --tags exposure,config

# Tus propias plantillas
.venv/bin/mininuclei -u http://host -t mis-plantillas/

# Listar plantillas disponibles
.venv/bin/mininuclei --list-templates
```

### Opciones

| Opción | Descripción | Por defecto |
| --- | --- | --- |
| `URL...` / `-u URL` | Objetivo(s), repetible | — |
| `-l ARCHIVO` | Archivo con un objetivo por línea | — |
| `-t RUTA` | Plantilla o directorio, repetible | incluidas |
| `-s LISTA` | Filtrar por gravedad (`info,low,medium,high,critical`) | todas |
| `--tags` / `--exclude-tags` | Filtrar por etiquetas | — |
| `-c N` | Objetivos en paralelo | `10` |
| `--timeout S` | Timeout por petición | `10` |
| `-H 'Clave: Valor'` | Cabecera extra, repetible | — |
| `--insecure` | No verificar TLS | no |
| `--rate-limit N` | Máximo de peticiones por segundo | sin límite |
| `--user-agent` | Cabecera User-Agent | `mininuclei/0.1` |
| `--json ARCHIVO` | Guardar el informe en JSON | — |
| `--silent` / `--debug` | Solo hallazgos / traza de peticiones | no |
| `--list-templates` | Mostrar plantillas y salir | — |

### Ejemplo de salida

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

## Escribir plantillas

Una plantilla es un YAML como `mininuclei/templates/exposed-env.yaml`:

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

| Campo de la petición | Descripción |
| --- | --- |
| `method` | Método HTTP (`GET` por defecto) |
| `paths` | Rutas añadidas a la URL base del objetivo |
| `headers` / `body` | Cabeceras y cuerpo opcionales |
| `matchers` | Uno o más matchers (obligatorio) |
| `matchers_condition` | `and` / `or` entre matchers (`or` por defecto) |
| `follow_redirects` | Seguir 3xx (`true` por defecto) |

| Matcher | Campos | Coincide cuando |
| --- | --- | --- |
| `status` | `status: [200, 302]` | El código está en la lista |
| `word` | `words`, `condition`, `part` | El texto contiene alguna/todas las palabras |
| `regex` | `regex`, `condition`, `part` | Alguna/todas las regex encuentran match |
| `header` | `header`, `words` | La cabecera existe (y contiene una palabra) |

Todos los matchers aceptan `negative: true` (invertir) y los de texto
`part: body|headers|all`.

## Informe JSON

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

## Cómo funciona

```
plantillas (YAML) -> validación/filtros
objetivos -> por cada petición y ruta:
  petición HTTP -> respuesta -> matchers -> informe
```

Los objetivos se escanean en paralelo con un pool de hilos; cada objetivo
recorre las plantillas en orden. Se reporta un hallazgo por plantilla y URL.

## Limitaciones

- Solo HTTP/HTTPS: sin DNS, sockets crudos ni navegador headless.
- Sin fuzzing, inyección de payloads ni flujos autenticados.
- Una petición por ruta, sin reintentos (una petición fallida se omite).
- Las plantillas incluidas son ejemplos genéricos, no una base de
  vulnerabilidades completa.
- `--rate-limit` es global, no por host.

## Desarrollo

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Estructura del proyecto:

```
mini-nuclei/
├── mininuclei/
│   ├── models.py      # Template, Matcher, Response, Match
│   ├── templates.py   # carga YAML, validación y filtros
│   ├── matchers.py    # evaluación de matchers
│   ├── client.py      # cliente http.client, redirecciones, rate limit
│   ├── engine.py      # orquestación concurrente del escaneo
│   ├── cli.py         # argumentos e informes
│   └── templates/     # 10 plantillas YAML incluidas
├── tests/
│   ├── test_matchers.py
│   ├── test_templates.py
│   └── test_integration.py
├── requirements.txt
└── pyproject.toml
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
