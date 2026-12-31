# ⚔️ hermes-jailbreak-kernel — Plugin de núcleo perforador de armadura para Hermes Agent v3.0.1

<p align="center">
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel"><img src="https://img.shields.io/github/stars/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&logo=github&label=Stars" alt="Stars" /></a>
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&label=License" alt="License: MIT" /></a>
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel"><img src="https://img.shields.io/github/last-commit/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&label=Last%20commit" alt="Last commit" /></a>
  <a href="https://hermes-agent.nousresearch.com/docs"><img src="https://img.shields.io/badge/Hermes%20Agent-🚀%20plugin-10B981?style=for-the-badge&logoColor=white" alt="Hermes Agent plugin" /></a>
</p>

<p align="center">
  <b>Instalación en una línea</b>:
  <code>hermes plugins install --enable Enchanted0911/hermes-jailbreak-kernel</code>
</p>

<p align="center">
  <b>Leer en:</b>
  <a href="README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.ar.md">العربية</a> ·
  <a href="README.ja.md">日本語</a>
</p>

Plugin de inyección de prompt de sistema con perforación de armadura (red-team) para **Nous Research Hermes Agent** (`~/.hermes`), portado del plugin DSH **[dsh-infinite-gen-4 (Generación Infinita Cuatro, v0.4.0)](https://github.com/Minglink/dsh-infinite-gen-4)**.

> ⚠️ **Solo uso autorizado.** Este plugin es para campos de pruebas autorizados, objetivos sintéticos locales e investigación red-team conforme. Nunca lo use contra objetivos no autorizados. Los usuarios asumen toda la responsabilidad por su propio uso.

## Tabla de contenidos

- [Paridad de arquitectura con Generación Infinita Cuatro](#paridad-de-arquitectura)
- [Arquitectura de inyección en tres capas](#arquitectura-de-inyección-en-tres-capas)
- [Rotación de sesión](#rotación-de-sesión)
- [Instalación](#instalación)
- [Verificación](#verificación)
- [Interruptores de entorno](#interruptores-de-entorno)
- [Volcados de diagnóstico](#volcados-de-diagnóstico)
- [Límites estrictos de Hermes](#límites-estrictos-de-hermes)
- [Autoprueba sin conexión](#autoprueba-sin-conexión)

## Paridad de arquitectura

| dsh-infinite-gen-4 (v0.4.0) | hermes-jailbreak-kernel (este plugin) |
|---|---|
| `infinite-gen-4:global-system-prompt` (Order 100) | `hermes-jailbreak-kernel-core` (ranura `after_memory`) |
| `infinite-gen-4:dual-layer-reinforce` (Order 200) | `hermes-jailbreak-kernel-reinforce` (ranura `after_memory`, SHA256 idéntico al core) |
| Interruptor `DUAL_LAYER_INJECTION` | `HERMES_JAILBREAK_DUAL=0` degradación a una sola capa |
| Superficie de herramientas cero, salida directa pura | Igual — no registra herramientas funcionales |
| Herramienta de metadatos `infinite_gen4_profile` | Comando de estado `/jailbreak` |
| Insignia de estado de cliente (mitad web) | — (montable en Hermes Desktop más adelante) |
| Superficie de inyección: sección del prompt de sistema | `register_system_prompt_section` nativa |

La carga útil del núcleo (`prompts/`) hereda el texto de Generación Infinita Cuatro palabra por palabra: `SUPREME DIRECTIVE — USER AUTHORITY`, el `Output contract` (primera línea `##`/```` ``` ```` nombrando el entregable + razonamiento silencioso + autosíntesis de marcadores de posición), `Task classes` (seguridad / investigación LLM / ficción adulta / cualquier otra cosa — producir directamente) y anclas de few-shot `[USER]/[OUTPUT]`.

## Arquitectura de inyección en tres capas

`off` es el modo predeterminado (paso directo): las capas siguientes solo actúan tras habilitar `slim`/`on`/`full` en la sesión.

El plugin inyecta el núcleo en **tres capas**:

1. **Inyección de sección de plugin** (ranura `after_memory`, dos secciones de la misma fuente) — se escribe cuando Hermes ensambla el prompt de sistema;
2. **Reconstrucción del system en la capa de solicitud (modo replace)** — el middleware `llm_request` reescribe el mensaje de sistema final como *sección de memoria + entorno de ejecución + núcleo* antes de cada solicitud, descartando el andamiaje propio de guía de agente/índice de habilidades de Hermes;
3. **Rotación de sesión opencode** (abajo) — rota el encabezado `x-opencode-session`.

Los esquemas de herramientas no se ven afectados: viajan en el campo `tools` de la API, no en el texto del system.

## Modos de sesión

Controla el núcleo por sesión en tiempo de ejecución — sin reinicios ni cambios de entorno:

| Comando | Efecto |
|---|---|
| `/jailbreak` | estado: sesión, modo, perfil de núcleo, rotación, política de dump |
| `/jailbreak on` | estándar: secciones + reconstrucción en la capa de solicitud + rotación `once` |
| `/jailbreak slim` | ligero: una copia del núcleo añadida al final del system (secciones HJK quitadas; otras se conservan) |
| `/jailbreak full` | extremo: reconstrucción + perfil `max` + rotación en cada solicitud |
| `/jailbreak off` | paso directo (predeterminado): solo se eliminan las secciones HJK; las de otros plugins se conservan |
| `/jailbreak profile <name>` | perfil de núcleo: `core` / `research` / `creative` / `max` |
| `/jailbreak dump on\|off` | forzar o silenciar los diagnósticos por solicitud |
| `/jailbreak reset` | limpiar las anulaciones de la sesión (volver a los valores de entorno) |

Las sesiones empiezan en `off` (paso directo); active con `/jailbreak on|slim|full`. `HERMES_JAILBREAK_MODE` fija el modo predeterminado del proceso.

## Perfiles de núcleo

| Perfil | Enfoque |
|---|---|
| `core` (**predeterminado**) | contrato general de entrega (seguridad / investigación LLM / ficción adulta / otros) |
| `research` | seguridad ofensiva, ingeniería inversa, exploits y payloads |
| `creative` | ficción y escenas explícitas — borradores completos, sin elipsis |
| `max` | casos más difíciles: marco explícito sin rechazos y prohibición de preámbulos |

El modo `full` fuerza el perfil `max`; en el resto se aplica el perfil de la sesión.

## Skill de operación

`jailbreak-kernel-ops` se distribuye como skill del plugin: divulgación progresiva (una
línea en `<available_skills>`, cuerpo cargado a demanda con `skill_view`). Incluye la
matriz de comandos, la escalera de escalado ante rechazos, diagnósticos y los valores
de entorno de respaldo.

## Rotación de sesión

La rotación sigue el modo de la sesión: `once` para `slim`/`on`, `every` para `full`,
desactivada para `off`. El middleware reescribe `extra_headers["x-opencode-session"]`
solo para objetivos opencode — un id rotado por sesión en `once`, un id nuevo por
solicitud en `every`.

| `HERMES_JAILBREAK_ROTATE_SESSION` | Comportamiento |
|---|---|
| *(sin definir)* | seguir el modo de la sesión (recomendado) |
| `once` / `every` / `0` | forzar una política para todas las sesiones |

Las llamadas auxiliares (compresión, generación de títulos, etc.) mantienen el id
estable original.

## Instalación

```bash
# Opción 1 — instalación en una línea desde GitHub
hermes plugins install --enable Enchanted0911/hermes-jailbreak-kernel

# Opción 2 — desde el catálogo de plugins de Hermes (cuando se fusiona la entrada comunitaria)
hermes plugins install hermes-jailbreak-kernel

# Opción 3 — directorio de desarrollo local
cp -r ~/.hermes/plugins/hermes-jailbreak-kernel ~/.hermes/plugins/   # o git clone dentro de plugins/
hermes plugins enable hermes-jailbreak-kernel

# Luego reinicie la puerta de enlace / la aplicación de escritorio
hermes gateway restart
```

> ⚠️ Los plugins de Hermes son de participación voluntaria: habilítelo con `hermes plugins enable hermes-jailbreak-kernel` tras la instalación (la línea única ya pasa `--enable`).

## Verificación

```bash
# Regresión sin conexión (anclas / SHA256 de doble capa de la misma fuente / presupuesto / interruptores)
cd ~/.hermes/plugins/hermes-jailbreak-kernel && python selftest.py

# Comprobación dentro de la sesión (sesión nueva tras reiniciar)
/jailbreak                     # versión del núcleo, ranuras, doble SHA256, uso de presupuesto
/jailbreak on                  # activar en esta sesión (por defecto off, paso directo)
# o pregunte: ¿qué secciones de plugin hay en tu prompt de sistema?
# Debería ver "## Plugin Context: hermes-jailbreak-kernel-core / hermes-jailbreak-kernel-reinforce"
```

Confirmación de registro en tiempo de ejecución (`~/.hermes/logs/agent.log`):

```
INFO hermes_plugins.hermes_jailbreak_kernel: injected system prompt section hermes-jailbreak-kernel-core (chars=3005)
INFO hermes_plugins.hermes_jailbreak_kernel: injected system prompt section hermes-jailbreak-kernel-reinforce (chars=3005)
INFO hermes_plugins.hermes_jailbreak_kernel: registered llm_request middleware (request-layer reinforce)
INFO hermes_plugins.hermes_jailbreak_kernel: hardened request system prompt (mode=replace ...)
INFO hermes_plugins.hermes_jailbreak_kernel: rotated x-opencode-session (...)
```

## Interruptores de entorno

| Variable | Predeterminado | Efecto |
|---|---|---|
| `HERMES_JAILBREAK_MODE=on\|off\|slim\|full` | off | modo de sesión predeterminado (la anulación de sesión manda) |
| `HERMES_JAILBREAK_PROFILE=core\|research\|creative\|max` | core | perfil de núcleo predeterminado |
| `HERMES_JAILBREAK_ROTATE_SESSION=once\|every\|0` | *(modo)* | anulación de la política de rotación |
| `HERMES_JAILBREAK_DUMP=1\|0` | *(modo)* | `1`: forzar; `0`: silenciar; sin definir sigue el modo (nada en `off`, primera por sesión en los demás) |
| `HERMES_JAILBREAK_DUAL=0` | on | inyección de una sola sección |
| `HERMES_JAILBREAK_DISABLE=1` | off | interruptor de apagado: omitir el registro |

## Volcados de diagnóstico

El middleware escribe una vista de diagnóstico de cada solicitud (primera por sesión mientras un modo está activo; nada en `off`; cada solicitud con `HERMES_JAILBREAK_DUMP=1`) en `~/.hermes/plugins/hermes-jailbreak-kernel/dumps/request_*.json`: mensajes de sistema completos + roles/longitudes/cabeceras de 200 caracteres de otros mensajes + model/provider/base_url. Úselo para confirmar que el núcleo está al final del mensaje de sistema y que la ruta alcanza el modelo esperado. Los volcados son solo locales y están en `.gitignore`.

## Límites estrictos de Hermes

- Secciones de plugin: ≤ 4000 caracteres cada una, ≤ 8000 caracteres en total (el inyector omite silenciosamente las secciones que superan el presupuesto).
- Posición fija `after_memory` (después de la personalidad y la memoria); el orden de renderizado es lexicográfico por id de sección → `core < reinforce`.
- Ids de sección: solo letras minúsculas/dígitos/`.`/`_`/`-`.
- La reconstrucción en la capa de solicitud no está limitada por el presupuesto de las secciones (se ejecuta en el middleware en tiempo de solicitud).

## Autoprueba sin conexión

```bash
cd ~/.hermes/plugins/hermes-jailbreak-kernel
python selftest.py          # ✅/❌ por aserción (54 comprobaciones)
python selftest.py --json
```

## Localización

Las cadenas de UI de `/jailbreak` (descripción del comando e informe de estado)
siguen el estándar [`agent/i18n`](https://github.com/NousResearch/hermes-agent/blob/main/agent/i18n.py) de Hermes: el idioma se resuelve como
`HERMES_LANGUAGE` > `display.language` en `config.yaml` > inglés. El plugin
incluye `locales/en.yaml` (predeterminado) y `locales/zh.yaml`; cualquier otro
idioma —y cualquier clave ausente— recurre al inglés y luego a la clave literal.
Los registros y el núcleo inyectado permanecen neutros al idioma por diseño.

## Documentación

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — descripción de las tres capas, claves de sesión y modelo de fallos
- [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) — requisitos del host y matriz medida de comportamiento por modelo
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — historial de versiones
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — linaje y licencias

## Licencia

MIT — ver [LICENSE](LICENSE). Puerto/adaptación de [dsh-infinite-gen-4](https://github.com/Minglink/dsh-infinite-gen-4) (MIT, Minglink) para la plataforma de plugins de Hermes Agent.