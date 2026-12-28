# mibanco-challenge-api-py

Microservicio del reto técnico Mibanco en **Python 3.12 + FastAPI**, consumidor del framework
[`devops-azure-framework`](https://github.com/solutionserj-tech/devops-azure-framework).

| Endpoint | Respuesta |
| --- | --- |
| `GET /py/health` | `200` + `{"status":"ok","service":…,"version":…,"commit":…,"uptimeSeconds":…,"timestamp":…}` |
| `GET /py/` | `200` + `Hola Mibanco Challenge` en `text/plain` |

> **Por qué `/py` y no `/`.** La aplicación monta sus rutas bajo el prefijo que le llega en
> `BASE_PATH`, y el despliegue le pasa `/py`. Sin esa variable sirve en la raíz, que es lo que hace
> en local y en cualquier entorno que no se publique hacia fuera.
>
> El prefijo existe porque las dos aplicaciones del reto se publican por un túnel cuyo plan gratuito
> da **un solo dominio estático**: se reparten por ruta, no por host. Y **nadie reescribe esa ruta**
> por el camino —ni el `Ingress` que renderiza el framework ni el operador que lo traduce—, así que
> lo que el cliente pide es lo que llega aquí. Si la aplicación sirviera en `/health` mientras el
> público pide `/py/health`, la sonda de Kubernetes acertaría, el rollout terminaría en verde y el
> 404 solo aparecería pidiendo la URL pública a mano. Por eso el framework rechaza el perfil si las
> rutas no cuelgan del prefijo (D-059).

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

### El perfil declarativo

La **forma** de la aplicación —cómo se construye, qué expone, qué recursos pide, qué
comprobaciones pasa— vive en [`.github/framework.yml`](.github/framework.yml), no en el `with:`
de `cd.yml` ni en el de `ci.yml`. El framework lo lee, lo valida entero y falla antes de construir nada si algo no
cuadra: un `replicas: 0`, una ruta de salud sin barra inicial o una errata en un nombre de clave.

Antes eran 37 inputs sueltos en `cd.yml`, donde `workflow_call` solo podía comprobar tipo y
obligatoriedad. Ahora son 8, y los ocho que quedan son coordenadas de despliegue —registro,
clúster, grupo de recursos, namespace, environment— que cambian por entorno y no por aplicación,
y que salen de variables del repositorio.

El perfil de este repositorio es **más largo que el del consumidor de Node**, y no por descuido: el
framework no asume una cadena de herramientas de Python, así que aquí se declaran los siete comandos
—`install`, `lint`, `typecheck`, `build`, `test-unit`, `test-integration`, `coverage`— que en Node
salen por defecto. Esa diferencia es la que mide cuánto del runtime de Python es realmente del
framework y cuánto sigue siendo de cada consumidor.

El perfil lo leen **las dos rutas**: el despliegue, a través de `cd.yml`, y el pull request, a
través de `ci.yml`. Esa es la razón de que el `with:` de `ci.yml` se quedara en dos líneas: el
runtime, su versión, los siete comandos, la ruta de cobertura y el umbral estaban escritos **dos
veces en este repositorio**, con las cadenas copiadas y nada que las mantuviera en sintonía.
Cambiar `pytest tests/unit` en uno y no en el otro dejaba el PR probando una cosa y el despliegue
construyendo otra, los dos en verde.

La referencia de las 48 claves está en el framework:
`.github/actions/resolve-profile/README.md`.

### De qué versión del framework depende

Los workflows se invocan con `@v1`, un **tag móvil** que el framework reapunta al último `v1.x.y`
estable. Se resuelve al arrancar el workflow.

> **Este repositorio necesita dos cosas de `v1`.** La primera, el soporte de `runtime: python`: sin
> él, el job `CI` falla con `runtime 'python' no soportado`. La segunda, el input `profile` de
> `reusable-release.yml`: hasta que el tag lo traiga, el CD falla al arrancar con un input
> desconocido, porque `cd.yml` ya no escribe la forma de la aplicación. En los dos casos vale lo
> mismo: no basta con mergear el cambio en el framework; en ese repositorio, mergear a `main` no
> entrega nada, lo que publica es mover el tag.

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
| `PUBLIC_HOST` | host público por el que se publica; vacío no publica nada | `cd.yml` |
| `INGRESS_CLASS` | `ingressClassName` del controlador que atiende ese host | `cd.yml` |

`PUBLIC_HOST` e `INGRESS_CLASS` son opcionales: vacías, no se renderiza ningún `Ingress` y el
`Service` se queda `ClusterIP`, que es el comportamiento por defecto. Van en variables y no en el
perfil porque son **coordenadas**: el mismo commit se despliega en dos sitios con hosts distintos, y
cambiar de mecanismo no debería tocar un fichero versionado junto al código (D-057).

De las siete, `ACR_NAME`, `AKS_CLUSTER` y `AKS_RESOURCE_GROUP` son **las mismas** que en el
consumidor de Node: comparten registro y clúster. `AKS_NAMESPACE` **no**, y eso es deliberado: cada
consumidor despliega en el suyo, porque su permiso de escritura está acotado a ese namespace y
compartirlo dejaba que el CD de un repositorio borrase lo que despliega el de al lado (D-056).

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
pytest tests/unit                        # 18 pruebas unitarias
pytest tests/integration                 # 11 pruebas sobre la app HTTP real
pytest --cov=src --cov-report=json:coverage/coverage.json tests
```

Los comandos son **exactamente** los que declara
[`.github/framework.yml`](.github/framework.yml). No hay un segundo juego de comandos para CI, y
desde que el perfil alimenta también la ruta del pull request tampoco hay un segundo **sitio**
donde escribirlos: antes estos siete comandos estaban aquí, en el perfil y en el `with:` de
`ci.yml` a la vez.

Para levantar la aplicación sirviendo bajo su prefijo, como en el despliegue:

```bash
PYTHONPATH=src BASE_PATH=/py python -m app.server
curl -s localhost:3000/py/
curl -s localhost:3000/health   # 404: el prefijo es real, no decorativo
```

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
(`checks.smoke.enabled` en [`.github/framework.yml`](.github/framework.yml)), incluido que el contenedor no corra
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
