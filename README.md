# mibanco-challenge-api-py

Microservicio del reto técnico Mibanco en **Python 3.12 + FastAPI**, consumidor del framework
[`devops-azure-framework`](https://github.com/solutionserj-tech/devops-azure-framework).

| Endpoint | Respuesta |
| --- | --- |
| `GET /health` | `200` + `{"status":"ok","service":…,"version":…,"commit":…,"uptimeSeconds":…,"timestamp":…}` |
| `GET /` | `200` + `Hola Mibanco Challenge` en `text/plain` |

Es el **segundo consumidor** del framework. El primero,
[`mibanco-challenge-api`](https://github.com/solutionserj-tech/mibanco-challenge-api), es Node +
TypeScript. Los dos invocan los mismos diez workflows reusables y no mantienen ni una línea de lógica
de pipeline. Esa es la prueba que importa: el framework no estaba escrito para una aplicación concreta.

## 1. Qué aporta este repositorio y qué no

**Aporta**: código, pruebas, `Dockerfile`, dependencias fijadas y **parámetros**. Nada más.

**No aporta**: ningún YAML de Kubernetes, ningún script de smoke, ninguna lógica de gates, ninguna
versión de herramienta. Todo eso vive en el framework y no es editable desde aquí, que es el objetivo.

```
pull_request ──► .github/workflows/ci.yml ──► reusable-ci.yml          (lint, tipos, build, pruebas, cobertura)
                                          ├─► reusable-sast.yml        (CodeQL, language: python)
                                          ├─► reusable-sca.yml         (Trivy sobre requirements.txt)
                                          ├─► reusable-secrets.yml     (Gitleaks)
                                          └─► reusable-security-gates.yml  ← único check que bloquea

push a main ──► .github/workflows/cd.yml ──► reusable-release.yml
                                              └─► CI → build+escaneo → ACR → aprobación → AKS → smoke
                                                  → rollback automático si el rollout falla

manual ───────► .github/workflows/rollback.yml ──► reusable-aks-rollback.yml
```

### De qué versión del framework depende

Los workflows se invocan con `@v1`, un **tag móvil** que el framework reapunta al último `v1.x.y`
estable. Se resuelve al arrancar el workflow.

> **Este repositorio necesita que `v1` incluya el soporte de `runtime: python`.** Hasta que el tag se
> mueva a una versión que lo traiga, el job `CI` falla con
> `runtime 'python' no soportado`. No basta con mergear el cambio en el framework: en ese repositorio,
> mergear a `main` no entrega nada; lo que publica es mover el tag.

## 2. Prerrequisitos

### Infraestructura: se reutiliza la que ya existe

Este repositorio **no crea infraestructura**. Usa el mismo registro, el mismo clúster y el mismo
namespace que el consumidor de Node. Lo que no puede compartir son dos cosas:

| Qué | Por qué no se comparte |
| --- | --- |
| **La identidad federada** | El `subject` del token de OIDC lleva dentro el repositorio —y, en el formato inmutable, su ID numérico—. Una credencial emitida para `mibanco-challenge-api` no vale para este repositorio: el intercambio falla con `AADSTS700213`. Hacen falta **dos credenciales federadas nuevas**: una para `ref:refs/heads/main` y otra para `environment:<nombre>`. |
| **El nombre de la imagen y del Deployment** | Ambos consumidores conviven en el mismo namespace. Aquí son `mibanco-api-py`, no `mibanco-api`. |

El registro, el clúster, el namespace y los permisos (`AcrPush`, *Cluster User*, *RBAC Writer* acotado
al namespace) sí se reutilizan.

### Variables del repositorio

| Variable | Contenido | Usada por |
| --- | --- | --- |
| `ACR_NAME` | nombre del registro, sin `.azurecr.io` | `cd.yml` |
| `AKS_CLUSTER` | nombre del clúster | `cd.yml`, `rollback.yml` |
| `AKS_RESOURCE_GROUP` | resource group del clúster | `cd.yml`, `rollback.yml` |
| `AKS_NAMESPACE` | namespace destino | `cd.yml`, `rollback.yml` |
| `DEPLOY_ENVIRONMENT` | nombre del Environment protegido | `cd.yml`, `rollback.yml` |

Los cinco valores son **los mismos** que en el consumidor de Node, salvo que se decida separar el
namespace.

> **`DEPLOY_ENVIRONMENT` no es un nombre libre.** El mismo valor tiene que aparecer idéntico en tres
> sitios: esta variable, el nombre del Environment en `Settings → Environments` **de este repositorio**
> (los Environments no se comparten entre repositorios), y el que va dentro del `subject` de la
> credencial federada nueva. Si los tres no coinciden, el despliegue falla con `AADSTS700213`, un error
> que dice que no encuentra credencial pero **no dice qué nombre esperaba**.

### Secretos del repositorio

| Secreto | Contenido |
| --- | --- |
| `AZURE_CLIENT_ID` | Application (client) ID de la identidad federada **de este repositorio** |
| `AZURE_TENANT_ID` | Tenant de Entra ID |
| `AZURE_SUBSCRIPTION_ID` | Suscripción del ACR y del AKS |

**No hay ningún client secret.** La autenticación es OIDC; estos tres valores son identificadores, no
credenciales, y aun así se guardan como secretos para no exponer la topología del tenant en los logs.

## 3. Desarrollo local

```bash
python -m venv .venv && source .venv/bin/activate   # .venv\Scripts\activate en Windows
pip install -r requirements.txt -r requirements-dev.txt

ruff check . && ruff format --check .   # lint y formato
mypy                                     # tipos, en modo strict
python -m compileall -q src              # "build": falla ante sintaxis rota
pytest tests/unit                        # 14 pruebas unitarias
pytest tests/integration                 # 4 pruebas sobre la app HTTP real
pytest --cov=src --cov-report=json:coverage/coverage.json tests
```

Los comandos son **exactamente** los que `ci.yml` pasa al framework. No hay un segundo juego de
comandos para CI.

### Contenedor

```bash
docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg COMMIT_SHA="$(git rev-parse HEAD)" \
  -t mibanco-api-py:local .

docker run --rm -p 3081:3000 mibanco-api-py:local
curl -s http://127.0.0.1:3081/health; echo
curl -s http://127.0.0.1:3081/; echo
```

Estas dos comprobaciones las hace ya el pipeline sobre la imagen recién construida
(`smoke-image: true` en [`cd.yml`](.github/workflows/cd.yml)), incluido que el contenedor no corra
como root.

## 4. Decisiones de la aplicación

- **`slim` y no `alpine`.** Las ruedas binarias de PyPI se compilan contra glibc. En alpine, pip no
  encuentra rueda para varias dependencias y compila desde fuente, lo que obliga a meter `gcc` y
  cabeceras en la etapa de build; la imagen final acaba siendo **más grande**, no más pequeña.
- **`uvicorn` sin el extra `[standard]`.** Ese extra arrastra `watchfiles`, `websockets`, `httptools` y
  `python-dotenv`: recarga en caliente y websockets, nada que este servicio use. Son cuatro
  dependencias menos que el escáner tiene que mirar, y no traerlas es la corrección real, no una
  excepción en el gate.
- **`pip` y `setuptools` se eliminan del runtime.** El contenedor solo ejecuta `python -m app.server`.
  Verificado: `pip --version` dentro del contenedor da `executable file not found`.
- **Usuario con UID fijo (1001).** El `securityContext` del framework exige `runAsNonRoot`; con un UID
  asignado dinámicamente, Kubernetes no puede comprobarlo antes de arrancar el pod.
- **Sin entorno virtual en la imagen.** Las dependencias se instalan con `--prefix=/install` en una
  etapa y se copian de una vez. Un `venv` dentro del contenedor solo añade una ruta que activar.
- **`docs_url`, `redoc_url` y `openapi_url` desactivados.** Dos endpoints no necesitan interfaz de
  exploración, y publicarla regala el esquema y la versión del framework. Hay una prueba que lo fija.
- **La versión desconocida se informa como `0.0.0`, no como la del momento.** Si el fallback coincidiera
  con la versión real, una imagen construida sin `--build-arg APP_VERSION` informaría en `/health` de
  una versión que no tiene, y el campo que existe para trazabilidad confirmaría cualquier cosa.
- **Apagado ordenado**: `uvicorn` se arranca desde código con `timeout_graceful_shutdown=10` y Python
  queda como PID 1. Verificado: `docker stop` tarda 2 s, no los 10 del tiempo de gracia.
- **Dependencias fijadas con `pip freeze`, transitivas incluidas.** Sin eso,
  `pip install -r requirements.txt` no es determinista y dos builds del mismo commit pueden traer
  bibliotecas distintas.

## 5. Operación

| Acción | Cómo |
| --- | --- |
| Desplegar | Merge a `main`. El run se detiene esperando aprobación antes de tocar el clúster. |
| Re-desplegar | `gh workflow run cd.yml -f skip-ci=true`. **Reconstruye la imagen igual**: `skip-ci` solo omite las pruebas. Para redesplegar sin reconstruir, usar `rollback.yml` con `target-revision`. |
| Rollback | `gh workflow run rollback.yml -f reason="…" [-f target-revision=N] [-f target-image-ref=…@sha256:…]` |
| Ver qué está desplegado | `kubectl get deployment/mibanco-api-py -n <ns> -o jsonpath='{.spec.template.spec.containers[0].image}'` |
| Ver quién desplegó y desde qué run | `kubectl describe deployment/mibanco-api-py -n <ns>` → anotaciones `mibanco.challenge/*` |

## 6. Estado

| | |
| --- | --- |
| Lint, tipos, build, pruebas y cobertura | **Verificado ejecutándolo**: ruff limpio, mypy `strict` sin errores, 18 pruebas, cobertura 96 % |
| Imagen | **Verificada ejecutándola**: construye, arranca, responde `/health` 200 y `/` con el texto exacto, corre como UID 1001 y no tiene `pip` |
| CI en GitHub | **Pendiente**: necesita que `v1` incluya el soporte de `runtime: python` |
| CD contra Azure | **Pendiente**: necesita las dos credenciales federadas de este repositorio |
