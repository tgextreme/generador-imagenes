# AssetForge Local — Arquitectura técnica para generar assets de videojuegos mediante IA local

> **Nota de este repositorio (`generador-imagenes`).** Este archivo es la especificación original recibida (ChatGPT, 30/12/2026). **No** describe una aplicación instalada. El pipeline real de este proyecto es: concepto SDXL → malla Hunyuan3D-2 / 2.1 → textura GameAsset-Tex-4B → Blender → GLB. No se ha reescrito el repo como AssetForge (FastAPI/SQLite) ni se han instalado Stable Fast 3D, TripoSR o TRELLIS. El mapeo útil y las texturas 3D están en [`ARQUITECTURA_3D.md`](ARQUITECTURA_3D.md).

**Especificación funcional, técnica y plan de implementación**  
**Fecha de revisión:** 30/12/2026  
**Equipo objetivo:** NVIDIA RTX 5060 Ti 16 GB VRAM · 48 GB RAM · Windows 11 o Linux  
**Lenguaje principal:** Python · **Motor de destino prioritario:** Godot 4.x · **Formatos prioritarios:** GLB y PNG

> Documento diseñado para entregarlo a Cursor como especificación de proyecto. Define una aplicación que produce archivos reales mediante modelos locales, no una interfaz que únicamente escribe prompts. Las muestras de código son puntos de partida: no se ha ejecutado inferencia con una RTX 5060 Ti durante la elaboración del documento.

## 1. Objetivo y alcance

Construir una fábrica de recursos gráficos que acepte una descripción, una imagen propia o un manifiesto de varios objetos; genere candidatos mediante IA local; convierta sus resultados a formatos utilizables en videojuegos y permita revisarlos antes de publicarlos.

El flujo recomendado tiene dos ramas:

- **2D:** texto → imagen generada → limpieza/recorte → PNG con transparencia real o textura repetible → atlas opcional.
- **3D:** texto → imagen conceptual consistente → reconstrucción de malla y UV → material/textura → optimización y normalización de escala → GLB → comprobación en el motor.

Además, se incorporará una rama procedural tradicional para objetos geométricos. Para una escalera, pared modular o caja con dimensiones exactas, es preferible generar geometría parametrizada con Blender antes que depender de una red neuronal que no garantiza medidas.

### 1.1 Casos de uso

- Crear lotes de mobiliario, cajas, puertas, terminales, maquinaria, elementos decorativos, obstáculos y arquitectura modular.
- Crear iconos de inventario, ilustraciones, fondos, sprites estáticos, tiles, elementos de interfaz y texturas.
- Exportar props de mundos 3D cyberpunk, medievales, industriales, espaciales o de fantasía originales.
- Generar tres o cuatro candidatos por objeto, seleccionar uno y conservar su semilla.
- Regenerar solo una fase fallida sin repetir todo el proceso.
- Construir paquetes de recursos para proyectos propios o distribución posterior, condicionada a derechos y licencias.

### 1.2 Fuera del MVP

Personajes con deformación esquelética fiable, animaciones complejas, escenarios enteros jugables, retopología perfecta, UVs sin defectos en cualquier entrada, sincronización entre múltiples GPUs y entrenamiento de modelos desde cero. Se podrán añadir después de validar la producción de props. No se debe anunciar que una malla es game-ready solo porque existe un GLB.

### 1.3 Requisitos de aceptación inicial

1. Desde una descripción, obtener al menos un PNG de referencia y un GLB que pueda abrirse.
2. El GLB debe contener geometría y materiales válidos, no un archivo vacío ni una imagen plana.
3. Recibir un informe de triángulos, dimensiones, materiales, UV y revisión requerida.
4. Tener registro de modelo, revisión, parámetros, imagen de entrada, semilla, licencia y fecha.
5. Procesar una lista de al menos diez props sin intervención para las etapas automáticas; los fallos individuales no detienen el resto.
6. Importar las salidas aprobadas en Godot usando un proyecto de prueba.
7. Poder ejecutar el proceso sin servicios de inferencia remotos una vez descargadas las dependencias y pesos necesarios.

## 2. Selección de tecnologías y modelos

### 2.1 Stack recomendado

| Capa | Herramienta | Función |
|---|---|---|
| Orquestación | Python 3.11/3.12 según dependencias | Coordinar trabajos, rutas, procesos y métricas |
| Planificación semántica | Ollama + modelo local ligero, opcional | Convertir un briefing a JSON estructurado |
| Generación de imágenes | ComfyUI + SDXL | Crear concepciones, iconos y variantes |
| Imagen → 3D | Stable Fast 3D; TripoSR como alternativa | Reconstrucción de props |
| Calidad 3D experimental | TRELLIS | Reconstrucción avanzada y exportación |
| Geometría procedural | Blender Python API (bpy) | Modelado paramétrico, mallas y exportación |
| Manipulación 2D | Pillow, NumPy; segmentador local opcional | Alfa, dimensiones, canales y composición |
| Inspección 3D | Blender, trimesh, glTF Validator | Comprobar estructura y geometría |
| Servicio de aplicación | FastAPI + Pydantic | API privada y validación de datos |
| Catálogo y cola | SQLite + sistema de archivos | Persistencia de trabajos y metadatos |
| UI opcional | HTML/JS o React + visor Three.js | Revisar, comparar y aprobar candidatos |
| Pruebas | pytest | Pruebas unitarias, integración y regresión |

Mantener un entorno de Python separado por motor de inferencia. Las extensiones CUDA de un modelo antiguo pueden exigir versiones incompatibles con otro. Blender se ejecutará como proceso independiente utilizando su propio Python.

### 2.2 Motores 3D y decisión para 16 GB

| Modelo | Entradas y salidas | Consideración de memoria | Prioridad |
|---|---|---|---|
| Stable Fast 3D | Imagen → GLB con UV y textura | Su documentación indica unos 6 GB en configuración habitual de una imagen | Principal, si su licencia y dependencias encajan |
| TripoSR | Imagen → malla, colores o textura horneada | Aproximadamente 6 GB con opciones por defecto indicadas por el proyecto | Alternativa inicial, licencia MIT indicada por el proyecto |
| TRELLIS original | Imagen o texto según variante → representaciones 3D y malla GLB | Documentación: GPU NVIDIA con al menos 16 GB; poco margen en un PC de escritorio | Experimental |
| TRELLIS.2 oficial | Imagen → geometría y materiales | Documentación: al menos 24 GB de VRAM | Fuera del perfil estándar de 16 GB |
| Hunyuan3D-2 | Imagen → malla; módulo de texturas separado | El proyecto indica 6 GB para geometría y 24,5 GB para generación conjunta | No activar por defecto |

**Elección práctica:** empezar con Stable Fast 3D para GLB directo y TripoSR como respaldo. Si interesa maximizar el margen de licencias para distribución, evaluar primero TripoSR. No instalar todos los modelos al mismo tiempo.

**Importante para España:** la licencia comunitaria publicada de Hunyuan3D-2 excluye expresamente la Unión Europea de su territorio. No habilitar ese proveedor sin disponer de una licencia aplicable. La disponibilidad del código en GitHub no equivale a permiso universal. Stable Fast 3D usa condiciones comunitarias propias, no una licencia MIT; hay que verificar la versión concreta y las condiciones de uso y redistribución. Revisar también el checkpoint de imágenes y cualquier segmentador, LoRA o modelo auxiliar. Véanse las fuentes originales al final.

Las cifras de VRAM anteriores son referencias de los autores, no benchmarks de la RTX 5060 Ti. No garantizan que un modelo compile o funcione con Blackwell.

## 3. Preparación del entorno local

### 3.1 Hardware y compatibilidad

- Usar drivers NVIDIA compatibles con la GPU.
- Elegir una distribución de PyTorch con soporte para la arquitectura de la tarjeta y comprobarlo ejecutando una operación CUDA real. No fijar automáticamente instalaciones CUDA antiguas copiadas de repositorios históricos.
- Para compilar extensiones, mantener un toolkit y compilador compatibles con el PyTorch del entorno correspondiente.
- Preferir Linux nativo para modelos 3D que oficialmente se prueban en Linux. Windows nativo puede ser suficiente para ComfyUI, Ollama, Blender y backends con soporte comprobado.
- WSL2 solo si funciona correctamente la virtualización y el acceso CUDA; no diseñar el MVP dependiendo de WSL si aún hay problemas de instalación.
- Reservar inicialmente 80–150 GB de SSD como presupuesto orientativo de proyecto, ajustándolo al tamaño real de modelos, cachés y lotes. No descargar todos los checkpoints.
- Una tarea GPU simultánea; permitir que las fases de CPU se ejecuten en paralelo solo si no agotan RAM.

### 3.2 Comprobar GPU

```bash
nvidia-smi
python -c "import torch; print(torch.__version__, torch.version.cuda); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0)); print(torch.cuda.get_device_capability(0)); print(torch.ones(8,device='cuda').sum().item())"
```

Ese comando debe ejecutarse dentro de cada entorno de inferencia. Si falla con «no kernel image», instalar una compilación apropiada o recompilar la extensión; no asumir que basta con aumentar VRAM.

### 3.3 Entorno del orquestador

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install fastapi uvicorn pydantic requests pillow numpy trimesh pytest
```

Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install fastapi uvicorn pydantic requests pillow numpy trimesh pytest
```

No introducir PyTorch dentro del entorno del orquestador salvo que sea necesario. Guardar un lock por entorno tras verificarlo. Mantener versiones de driver, CUDA, paquetes y commits en el informe de instalación.

### 3.4 Servicios

| Servicio | Dirección predeterminada de trabajo |
|---|---|
| AssetForge | http://127.0.0.1:8000 |
| ComfyUI | http://127.0.0.1:8188 |
| Ollama | http://127.0.0.1:11434 |
| Backend 3D | Subproceso local, sin puerto por defecto |
| Blender | Subproceso local |

Descargar pesos vía los repositorios oficiales, verificar la licencia y fijar revisión/hash cuando sea posible. Para ComfyUI, instalar SDXL base en su carpeta de checkpoints mediante el mecanismo de instalación elegido. Usar un workflow exportado en **formato API**, no un JSON de distribución visual de nodos. Testearlo manualmente primero.

## 4. Arquitectura lógica

```mermaid
flowchart TD
    U[CLI / Interfaz web / JSON de lote] --> A[FastAPI o CLI]
    A --> V[Validación Pydantic]
    V --> D[(SQLite: trabajos y activos)]
    D --> W[Worker persistente]
    W --> P[Planificador opcional: Ollama]
    P --> S[Especificación validada]
    W --> S
    S --> T{Tipo}
    T -->|2D| C[ComfyUI]
    T -->|3D desde texto| C
    T -->|3D desde imagen| I[Preprocesado de imagen]
    C --> I
    T -->|Procedural| B[Blender procedural]
    I -->|2D| F[Recorte / alfa / atlas]
    I -->|3D| M[Stable Fast 3D o TripoSR]
    M --> B2[Blender: normalización / optimización]
    B --> Q[QA automático]
    B2 --> Q
    F --> Q
    Q --> R[Revisión humana]
    R -->|Aprobado| X[Exportar paquete PNG / GLB]
    R -->|Rechazado| D
    X --> G[Godot / otros motores]
```

### 4.1 Principios

- Separación entre modelo de lenguaje, modelo gráfico y código de postproceso.
- El LLM nunca decide qué comando arbitrario del sistema ejecutar. Produce únicamente datos tipados, validados y con límites.
- Los adaptadores exponen contratos comunes, aunque utilicen CLIs o HTTP diferentes.
- Cada candidato tiene su propio directorio y trazabilidad.
- Pipeline idempotente por etapa; prefiere reutilizar resultados confirmados compatibles.
- El directorio final solo contiene assets aprobados.
- No enviar prompts, imágenes ni telemetría a servicios remotos durante ejecución local.

### 4.2 Estructura propuesta de repositorio

```text
assetforge/
├── README.md
├── pyproject.toml
├── .env.example
├── config/
│   ├── profiles.yaml
│   ├── models.yaml
│   └── stylepacks/
├── app/
│   ├── cli.py
│   ├── api.py
│   ├── domain/
│   │   ├── schemas.py
│   │   ├── jobs.py
│   │   └── policies.py
│   ├── services/
│   │   ├── planner.py
│   │   ├── pipeline.py
│   │   ├── scheduler.py
│   │   └── catalog.py
│   ├── adapters/
│   │   ├── ollama.py
│   │   ├── comfyui.py
│   │   ├── stable_fast_3d.py
│   │   ├── triposr.py
│   │   ├── trellis.py
│   │   └── blender.py
│   ├── processing/
│   │   ├── image_ops.py
│   │   ├── texture_ops.py
│   │   └── glb_checks.py
│   └── storage/
│       ├── sqlite.py
│       └── paths.py
├── blender_scripts/
│   ├── normalize_static.py
│   ├── procedural_prop.py
│   └── preview.py
├── workflows/
│   └── sdxl_reference_api.json
├── tests/
├── data/
│   ├── catalog.sqlite3
│   ├── jobs/
│   ├── approved/
│   └── rejected/
└── exports/
```

Los repositorios de modelos, pesos y ficheros grandes se almacenan fuera del código Git. No incluir archivos de terceros en un paquete de exportación sin verificar sus términos.

## 5. Contratos de datos y estilo

### 5.1 Ejemplo de especificación JSON

```json
{
  "schema_version": 1,
  "slug": "terminal_industrial_01",
  "kind": "prop_3d",
  "source": "text",
  "brief": "Terminal de minería futurista con carcasa naranja, pantalla oscura y base estable.",
  "style_id": "industrial_orbital_v1",
  "target_engine": "godot",
  "candidates": 3,
  "seed": 241008,
  "reference": {"width": 1024, "height": 1024},
  "geometry": {"target_height_m": 1.4, "max_triangles": 8000, "collision": "box"},
  "texture": {"resolution": 1024, "mode": "basecolor"},
  "formats": ["glb", "png"],
  "requires_review": true
}
```

Tipos previstos: prop_3d, modular_3d, character_3d (posterior), sprite_2d, icon_2d, texture_2d, tile_2d, procedural_3d. Origen: text, image, procedural. No utilizar el mismo formato de salida para todos.

### 5.2 Esquema de dominio inicial con Pydantic

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Reference(StrictModel):
    width: Literal[512, 768, 1024] = 1024
    height: Literal[512, 768, 1024] = 1024

class Geometry(StrictModel):
    target_height_m: float = Field(1.0, gt=0, le=50)
    max_triangles: int = Field(8000, ge=100, le=500_000)
    collision: Literal["none", "box", "convex", "manual"] = "box"

class Texture(StrictModel):
    resolution: Literal[512, 1024, 2048] = 1024
    mode: Literal["basecolor", "pbr"] = "basecolor"

class AssetSpec(StrictModel):
    schema_version: Literal[1] = 1
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,62}$")
    kind: Literal["prop_3d", "modular_3d", "sprite_2d", "icon_2d",
                  "texture_2d", "tile_2d", "procedural_3d"]
    source: Literal["text", "image", "procedural"]
    brief: str = Field(min_length=10, max_length=2000)
    style_id: str = Field(pattern=r"^[a-z0-9_-]{1,63}$")
    target_engine: Literal["godot", "unity", "unreal", "generic"] = "godot"
    candidates: int = Field(1, ge=1, le=4)
    seed: int = Field(1, ge=0, le=2**31-5)
    reference: Reference = Field(default_factory=Reference)
    geometry: Geometry = Field(default_factory=Geometry)
    texture: Texture = Field(default_factory=Texture)
    formats: list[Literal["png", "glb", "fbx", "obj"]] = ["glb", "png"]
    requires_review: Literal[True] = True
```

Completar validaciones cruzadas antes de usarlo: 2D admite solo formatos 2D; 3D exige GLB en el perfil principal; entrada image requiere un identificador de archivo previamente importado; modo procedural requiere una plantilla y parámetros conocidos. Reservar rutas y parámetros operativos para configuración interna, no para el LLM. Generar ID UUID de trabajo, independiente del slug. Pydantic es una barrera de forma, no una prueba de calidad artística.

### 5.3 Style packs

Un estilo se define mediante paleta, densidad geométrica, iluminación de referencia, escala gráfica y reglas visuales reproducibles.

```yaml
id: industrial_orbital_v1
palette: ["#28313A", "#66717B", "#D98B32", "#C6DED8"]
visual_language: "industrial sci-fi, utilitarian, original design, chamfered panels"
reference_view: "three-quarter view, whole single object"
lighting: "soft neutral studio lighting"
background: "uniform light gray background"
forbidden: "text, labels, watermark, signature, brand logo, other objects, clipping"
default_texture: 1024
default_triangles: 8000
```

Evitar copiar personajes, siluetas emblemáticas, niveles, logos y diseños de juegos comerciales. Utilizar una hoja de estilo propia y referencias cuyo uso esté autorizado. La temperatura del LLM baja y las semillas fijas no aseguran identidad visual absoluta: una colección exige revisión conjunta.

## 6. Planificador semántico local (opcional)

Ollama transforma una orden humana en AssetSpec. No crea modelos 3D directamente. Se puede omitir si el usuario ya aporta el JSON.

```python
import requests
from app.domain.schemas import AssetSpec

def plan(brief: str, model: str) -> AssetSpec:
    payload = {
        "model": model,
        "prompt": (
            "Devuelve un objeto JSON según el esquema. Diseña únicamente "
            "assets originales. No incluyas comandos ni rutas del sistema. "
            f"Petición: {brief}"
        ),
        "format": AssetSpec.model_json_schema(),
        "stream": False,
        "options": {"temperature": 0.1},
        "keep_alive": 0
    }
    res = requests.post("http://127.0.0.1:11434/api/generate",
                        json=payload, timeout=(5, 180))
    res.raise_for_status()
    return AssetSpec.model_validate_json(res.json()["response"])
```

Utilizar un modelo disponible en tu Ollama, por ejemplo el Qwen2.5-Coder que ya tengas descargado. Para este trabajo basta normalmente un modelo pequeño; no es necesario un modelo de 32B. Rechazar cualquier salida inválida, permitir un reintento de corrección controlado y mostrar error si no se ajusta al contrato. Tras la planificación, liberar el modelo de memoria y comprobar disponibilidad antes de pasar a ComfyUI.

## 7. Generación de referencias con ComfyUI

### 7.1 Prompts para 3D

Referencia positiva:

> Single isolated original industrial mining terminal, solid body, clear silhouette, beveled metal housing, muted orange and charcoal panels, dark recessed screen, full object visible, three-quarter view, neutral studio light, uniform light grey background, centered composition, no lettering.

Negativo:

> multiple objects, cropped object, floating detached parts, floor scenery, cast shadow merging with object, text, logo, watermark, excessive reflections, distorted perspective

Principios: cuerpo completo, sin suelo complejo, sin texto, sin elementos ajenos, buen contorno y forma legible. Evitar elementos muy finos, grandes superficies transparentes y objetos ocluidos al empezar. Una referencia de tres cuartos no resuelve la información de la parte posterior; la reconstrucción puede inventarla. No utilizar una imagen que combine vistas frontal/lateral/trasera como si fuera una sola vista.

### 7.2 Workflow mínimo SDXL mediante API

El siguiente constructor utiliza nodos estándar; el nombre del archivo de checkpoint debe existir en la instalación. Consultar /object_info y adaptar al workflow real si algún nodo cambia.

```python
def sdxl_graph(positive, negative, seed, checkpoint, width=1024, height=1024):
    def node(cls, **inputs):
        return {"class_type": cls, "inputs": inputs}
    return {
        "1": node("CheckpointLoaderSimple", ckpt_name=checkpoint),
        "2": node("CLIPTextEncode", text=positive, clip=["1", 1]),
        "3": node("CLIPTextEncode", text=negative, clip=["1", 1]),
        "4": node("EmptyLatentImage", width=width, height=height, batch_size=1),
        "5": node("KSampler", model=["1", 0], positive=["2", 0],
                  negative=["3", 0], latent_image=["4", 0], seed=seed,
                  steps=25, cfg=6.0, sampler_name="euler",
                  scheduler="normal", denoise=1.0),
        "6": node("VAEDecode", samples=["5", 0], vae=["1", 2]),
        "7": node("SaveImage", images=["6", 0], filename_prefix="assetforge/ref")
    }
```

Los números son identificadores internos del grafo. Con workflows exportados que incluyan ControlNet, LoRA, IP-Adapter u otros componentes, parametrizar los nodos correctos mediante una configuración versionada. Los valores anteriores son un perfil inicial, no una optimización universal.

### 7.3 Cliente HTTP de ComfyUI

```python
from pathlib import Path
import time
import requests

class ComfyClient:
    def __init__(self, base="http://127.0.0.1:8188"):
        self.base = base.rstrip("/")
        self.session = requests.Session()

    def generate(self, graph: dict, output: Path, timeout_s=600):
        r = self.session.post(self.base + "/prompt",
                              json={"prompt": graph}, timeout=(5, 30))
        r.raise_for_status()
        prompt_id = r.json()["prompt_id"]
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            r = self.session.get(self.base + f"/history/{prompt_id}",
                                 timeout=(5, 30))
            r.raise_for_status()
            item = r.json().get(prompt_id)
            if item:
                status = item.get("status", {})
                if status.get("status_str") == "error":
                    raise RuntimeError(f"ComfyUI error: {prompt_id}")
                images = item.get("outputs", {}).get("7", {}).get("images", [])
                if images:
                    image = images[0]
                    r = self.session.get(self.base + "/view", params={
                        "filename": image["filename"],
                        "subfolder": image.get("subfolder", ""),
                        "type": image.get("type", "output")
                    }, timeout=(5, 60))
                    r.raise_for_status()
                    output.parent.mkdir(parents=True, exist_ok=True)
                    tmp = output.with_suffix(".tmp")
                    tmp.write_bytes(r.content)
                    tmp.replace(output)
                    return prompt_id
                if status.get("completed"):
                    raise RuntimeError("Trabajo completado sin imagen esperada")
            time.sleep(2)
        raise TimeoutError(f"ComfyUI: {prompt_id}; reconciliar antes de repetir")
```

La ruta /prompt lleva a una cola, no devuelve directamente el PNG. En producción, guardar prompt_id en SQLite inmediatamente tras la respuesta del POST, antes del sondeo. Así, ante un apagado o timeout, consultar el historial del mismo trabajo en lugar de duplicar la inferencia. Implementar cancelación solo del trabajo propio cuando la API y su estado lo permitan. El nodo de salida 7 corresponde al grafo de ejemplo.

### 7.4 Preprocesado y variantes

- Verificar decodificación con Pillow y formato real, no solo extensión.
- Respetar corrección EXIF en entradas propias; convertir a RGB/RGBA según backend.
- Usar segmentación local para retirar fondo cuando sea necesario; conservar la máscara original y revisar halos.
- No convertir automáticamente todos los fondos blancos en transparentes: se perderían partes blancas del objeto.
- Conservar padding alrededor de la silueta; no cortar salientes.
- Generar candidatos secuenciales con seed + índice, guardando los prompts finales.
- Para pixel art, separar resolución conceptual y resolución final, aplicar cuantización de paleta controlada y escalado nearest neighbor cuando corresponda.

## 8. Backend 3D: convertir imágenes en GLB

### 8.1 Stable Fast 3D

Repositorio oficial:
https://github.com/Stability-AI/stable-fast-3d

Seguir sus instrucciones de instalación en un entorno dedicado, después de aceptar las condiciones del checkpoint y verificar CUDA. Windows está documentado como experimental; utilizar Linux si se necesita resolver compilación de extensiones. Primer ensayo una vez instalado:

```bash
python run.py demo_files/examples/chair1.png --output-dir output/
python run.py --help
```

La salida de este backend puede ser directamente GLB. Trabajar con una carpeta vacía exclusiva por candidato. Probar primero 1024 píxeles de textura y medir. No suponer que la malla ya tiene presupuesto de triángulos adecuado.

### 8.2 TripoSR

Repositorio oficial:
https://github.com/VAST-AI-Research/TripoSR

Instalar en su propio entorno, siguiendo compatibilidad de PyTorch y compilación de torchmcubes. Ejemplos iniciales:

```bash
python run.py examples/chair.png --output-dir output/
python run.py examples/chair.png --output-dir output-textured/ --bake-texture --texture-resolution 1024
python run.py --help
```

La variante horneada permite obtener textura en lugar de depender exclusivamente de colores por vértice. Si el resultado es OBJ, utilizar Blender para importar geometría, MTL e imágenes manteniendo sus rutas relativas y exportar GLB. No renombrar un OBJ a GLB: son formatos diferentes.

### 8.3 Adaptador Python de Stable Fast 3D (ejemplo)

```python
from pathlib import Path
import subprocess

def reconstruct_sf3d(repo: Path, python: Path, image: Path,
                      output: Path, texture_size: int = 1024) -> Path:
    if texture_size not in (512, 1024, 2048):
        raise ValueError("Resolución inválida")
    repo, python, image, output = (
        p.resolve() for p in (repo, python, image, output)
    )
    output.mkdir(parents=True, exist_ok=False)
    log = output / "inference.log"
    command = [str(python), str(repo / "run.py"), str(image),
               "--output-dir", str(output),
               "--texture-resolution", str(texture_size)]
    with log.open("wb") as stream:
        subprocess.run(command, cwd=repo, stdout=stream,
                       stderr=subprocess.STDOUT, timeout=1200, check=True)
    found = sorted(output.rglob("*.glb"))
    if len(found) != 1 or found[0].stat().st_size < 20:
        raise RuntimeError("No se obtuvo exactamente un GLB válido en apariencia")
    return found[0]
```

Se debe validar el GLB de verdad en la siguiente fase. Parámetros de instalación (repo, Python y entradas de ejecutables) son suministrados por un administrador local, nunca inventados por Ollama. Evitar shell=True. En producción matar el grupo de procesos cuando se agote el tiempo, conservar logs y liberar recursos. Si el directorio existe, reconciliar estado o crear una nueva tentativa con identificador independiente.

### 8.4 Interfaz común

```python
from typing import Protocol
from pathlib import Path

class ImageToMesh(Protocol):
    def generate(self, image: Path, workdir: Path,
                 texture_size: int) -> Path: ...
```

Crear clases para cada modelo que cumplan esta interfaz; mantener modelos que produzcan OBJ como adaptadores con conversión explícita. Si un backend no funciona en Blackwell, seleccionar otro por configuración, no cambiar silenciosamente el proveedor sin registrar la decisión.

## 9. Geometría procedural y postprocesado 3D con Blender

### 9.1 Cuándo usar procedimientos en vez de reconstrucción

| Elemento | Método aconsejado |
|---|---|
| Pared modular de 2 × 3 m | Primitivas parametrizadas y material |
| Caja, rejilla, tubería | Modelado procedural |
| Estatua fantástica original | Imagen → malla |
| Planta alienígena decorativa | Imagen → malla + revisión de silueta |
| Kit de escaleras | Geometría procedural con medidas exactas |
| Personaje jugable | Malla base original + retopología y rig manual/asistido |

La IA puede generar una receta permitida (dimensiones, número de paneles, color), no código bpy para ejecutar sin inspección. Implementar un catálogo cerrado de plantillas y validar límites.

### 9.2 Ejemplo procedural de caja industrial

Guardar como blender_scripts/procedural_prop.py. No depende de una red neuronal: sirve como referencia determinista y respaldo.

```python
import bpy
import sys
from pathlib import Path

output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, color, metallic=0.0, roughness=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = roughness
    return m

body = mat("body_orange", (0.62, 0.20, 0.04), 0.15)
frame = mat("frame_gray", (0.07, 0.08, 0.09), 0.65)

def box(name, loc, size, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = ob.modifiers.new("EdgeBevel", "BEVEL")
    bevel.width = 0.015
    bevel.segments = 2
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    ob.data.materials.append(material)
    return ob

box("crate_body", (0, 0, 0.35), (1.0, 0.8, 0.7), body)
for x in (-0.43, 0.43):
    box("vertical_frame", (x, 0, 0.355), (0.08, 0.83, 0.71), frame)
box("base_rail", (0, 0, 0.045), (1.04, 0.85, 0.09), frame)
output.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB")
```

```bash
blender -b --python-exit-code 1 --python blender_scripts/procedural_prop.py -- ./crate.glb
```

### 9.3 Normalización estática y presupuesto de malla

Blender permite ejecutar scripts sin ventana. Para un prop no animado, normalizar la escala en metros, centrar X/Y, colocar base en Z=0, dejar escala coherente, revisar normales y mantener materiales. glTF usa eje Y vertical; el exportador convierte el sistema de Blender. Evitar rotaciones compensatorias duplicadas.

Script de ejemplo para GLB estáticos. No utilizar con rigs, animaciones, constraints ni jerarquías complejas sin adaptar. Se crea un Empty que traslada y escala todos los objetos raíz para no alterar la geometría ni los UV.

```python
import bpy, sys, json, math
from mathutils import Vector
from pathlib import Path

source, dest, height, budget = sys.argv[sys.argv.index("--")+1:]
source = Path(source).resolve()
dest = Path(dest).resolve()
height, budget = float(height), int(budget)
if not (0 < height <= 50 and budget > 0):
    raise ValueError("Parámetros fuera de rango")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(source))

meshes = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
if not meshes:
    raise RuntimeError("Sin mallas")
if any(ob.type == "ARMATURE" or ob.animation_data
       for ob in bpy.context.scene.objects):
    raise RuntimeError("Solo props estáticos")
bpy.context.view_layer.update()
points = [ob.matrix_world @ Vector(corner)
          for ob in meshes for corner in ob.bound_box]
lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
if hi.z - lo.z < 1e-6 or not all(math.isfinite(v) for p in points for v in p):
    raise RuntimeError("Geometría degenerada")

root = bpy.data.objects.new("asset_root", None)
bpy.context.scene.collection.objects.link(root)
for ob in list(bpy.context.scene.objects):
    if ob != root and ob.parent is None:
        matrix = ob.matrix_world.copy()
        ob.parent = root
        ob.matrix_world = matrix
scale = height / (hi.z - lo.z)
root.scale = (scale, scale, scale)
root.location = -scale * Vector(((lo.x+hi.x)/2, (lo.y+hi.y)/2, lo.z))
bpy.context.view_layer.update()

triangles = 0
for ob in meshes:
    ob.data.calc_loop_triangles()
    triangles += len(ob.data.loop_triangles)
report = {
    "triangles": triangles,
    "budget": budget,
    "within_budget": triangles <= budget,
    "dimensions_m": [scale * (hi[i]-lo[i]) for i in range(3)],
    "mesh_count": len(meshes),
    "meshes_without_uv": [ob.name for ob in meshes if not ob.data.uv_layers]
}
dest.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(dest), export_format="GLB",
                          export_animations=False)
dest.with_suffix(".qa.json").write_text(json.dumps(report, indent=2),
                                      encoding="utf-8")
```

```bash
blender -b --python-exit-code 1 --python blender_scripts/normalize_static.py -- raw.glb final.glb 1.4 8000
```

El script informa de excesos, no reduce automáticamente triángulos. La política del worker debe impedir publicación en caso de incumplimiento. La escala queda en el nodo raíz; si el motor o la colisión requiere transformaciones aplicadas a cada malla, añadir una etapa específica y verificar reimportación. Mantener la fuente original intacta.

### 9.4 Optimización real

1. Medir triángulos de todas las instancias tal como se utilizarán en escena.
2. Limpiar geometría degenerada y revisar vértices duplicados sin destruir costuras UV.
3. Generar LOD0 mediante reducción controlada; usar Decimate de Blender o retopología cuando proceda.
4. Medir de nuevo; si el límite no se cumple, repetir con criterio o marcar revisión.
5. Crear LOD1 y LOD2 con menor complejidad, preservando silueta; no sobrescribir LOD0.
6. Hornear texturas de la malla original a la reducida si el proceso altera UV/materiales.
7. Generar colisionadores simplificados (caja, cápsula o envolvente convexa). Evitar malla visual como colisión dinámica sin estudiar coste.
8. Renderizar al menos frontal, lateral, posterior y vista tres cuartos; verificar iluminación neutra.
9. Para personajes, aplicar un flujo independiente de retopología, rig, pesos, pruebas de animación y pose.

## 10. Texturas, materiales y recursos 2D

### 10.1 Diferencias entre mapa de color y material PBR

| Mapa | Interpretación | Tratamiento |
|---|---|---|
| Base color / albedo | Color superficial sin luces proyectadas | sRGB |
| Normal | Relieve aparente mediante vectores | Lineal / non-color; comprobar orientación |
| Roughness | Rugosidad | Lineal, valores 0–1 |
| Metallic | Metalicidad | Lineal |
| AO | Oclusión ambiental | Lineal |
| Height | Altura relativa | Lineal |
| Emission | Color emisivo | Según diseño del material |

Una textura RGB producida por IA no es automáticamente un material PBR; las luces de la imagen pueden estar horneadas en el albedo. Para el MVP, aceptar base color y parámetros de rugosidad/metalicidad manuales por material. Un normal derivado de luminancia es solo una aproximación artística, no una reconstrucción física fiable. Las superficies especulares exigirán revisión especial.

Si se combina una imagen ORM para glTF, los canales usuales son R=occlusion, G=roughness, B=metallic. Para un material que no usa AO, rellenar R con blanco. No permutar canales ni aplicar gamma sRGB a los datos numéricos. Confirmar cómo conecta esos canales el exportador Blender.

### 10.2 Texturas repetibles

- Generar texturas cuadradas, evitando objetos aislados y perspectiva marcada.
- Crear copia desplazada la mitad del ancho y alto para comprobar las costuras.
- Reparar con inpainting local o un workflow tileable verificado.
- Validar bordes y crear una vista repetida 3×3 con inspección visual.
- Mantener originales sin pérdida y exportar según el formato del motor.
- Para un terreno real, generar sus variantes y máscaras de transición; una textura seamless no garantiza un tileset de navegación coherente.

### 10.3 Limpieza de sprites con alfa real

Generar sprites con el objeto completo y fondo sencillo. Si el checkpoint no produce alfa, usar segmentación local (por ejemplo un backend basado en rembg con una variante y licencia verificadas) y guardar PNG RGBA. No confundir un patrón de cuadrícula gris con transparencia.

```python
from PIL import Image, ImageOps

def prepare_sprite(image_path, output_path, size=256, padding=12):
    if not (0 <= padding < size / 2):
        raise ValueError("Padding inválido")
    with Image.open(image_path) as source:
        im = ImageOps.exif_transpose(source).convert("RGBA")
    if im.getchannel("A").getextrema()[0] == 255:
        raise ValueError("La entrada aún no tiene transparencia")
    bbox = im.getchannel("A").getbbox()
    if not bbox:
        raise ValueError("Sprite completamente transparente")
    im = im.crop(bbox)
    usable = size - 2*padding
    im.thumbnail((usable, usable), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(im, ((size-im.width)//2, (size-im.height)//2))
    canvas.save(output_path)
```

Para sprites que deben conservar un anclaje común, usar el mismo rectángulo de referencia y pivote de todas las animaciones en vez de recortar cada fotograma por separado. Para pixel art usar escalado nearest neighbor y revisar que no aparezcan píxeles parciales de alfa.

### 10.4 Atlases, tiles y animaciones

Agrupar sprites de una categoría mediante un empaquetador determinista, añadiendo padding y extrusión de borde según el filtrado. Guardar atlas PNG y manifiesto JSON con x, y, w, h, origen/pivote y nombre. No depender de una cuadrícula inferida desde la imagen. Animar un personaje generado fotograma a fotograma con IA puede introducir parpadeos y cambios de anatomía; es mejor animación 2D por piezas, un rig o renders de un modelo 3D original en poses controladas.

## 11. Orquestación de trabajos, persistencia y recuperación

### 11.1 Máquina de estados

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> VALIDATING
    VALIDATING --> GENERATING_REFERENCE
    VALIDATING --> GENERATING_MESH
    VALIDATING --> PROCESSING
    GENERATING_REFERENCE --> GENERATING_MESH
    GENERATING_REFERENCE --> PROCESSING
    GENERATING_MESH --> PROCESSING
    PROCESSING --> QA
    QA --> NEEDS_REVIEW
    QA --> FAILED
    NEEDS_REVIEW --> APPROVED
    NEEDS_REVIEW --> REJECTED
    APPROVED --> EXPORTED
    REJECTED --> [*]
    EXPORTED --> [*]
    FAILED --> QUEUED: nueva tentativa
```

CANCEL_REQUESTED es una señal adicional: el worker termina el proceso propio o espera un punto seguro y cambia a CANCELLED. No dar por cancelado un proceso externo mientras siga activo.

### 11.2 SQLite

```sql
PRAGMA foreign_keys=ON;
PRAGMA journal_mode=WAL;

CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    asset_slug TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    state TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    attempt INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    lease_until TEXT,
    worker_id TEXT,
    error_code TEXT,
    error_message TEXT
);
CREATE INDEX idx_jobs_queue ON jobs(state, priority DESC, created_at);

CREATE TABLE stages (
    id INTEGER PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id),
    candidate INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    stage_name TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    output_path TEXT,
    output_sha256 TEXT,
    external_id TEXT,
    state TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    UNIQUE(job_id, candidate, attempt, stage_name)
);

CREATE TABLE assets (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id),
    candidate INTEGER NOT NULL,
    status TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(job_id, candidate)
);
```

Configurar foreign_keys en cada conexión SQLite. Un worker GPU inicialmente; reclamo de trabajos mediante transacción BEGIN IMMEDIATE para evitar carreras. Guardar heartbeat y lease. Si una ejecución cae, reconciliar su estado y artefactos; recuperar un trabajo expirado solo cuando se confirme que no queda un proceso externo ejecutándose.

### 11.3 Pipeline de referencia (pseudocódigo)

```text
reclamar trabajo
validar especificación y política de licencias
para candidato en 0..n-1:
    construir claves de caché por fase
    si entrada es texto:
        generar referencia con seed + candidato
        validar y preparar referencia
    si entrada es imagen:
        importar copia autorizada y preprocesar
    si tipo es 3D:
        construir malla desde imagen o plantilla procedural
        convertir si es necesario
        normalizar y optimizar
    si tipo es 2D:
        recortar, aplicar alfa, preparar textura o atlas
    ejecutar QA y generar vistas previas
    guardar manifiesto, métricas y checksums
    registrar resultado; si falla, conservar error y continuar
si ningún candidato es válido:
    FAILED
si existe un candidato válido:
    NEEDS_REVIEW
esperar selección humana explícita
exportar solo el candidato aprobado
```

Clave de caché = SHA-256 de JSON canónico con entrada, hash de fichero, proveedor, revisión exacta, parámetros, semilla, workflow y versión de código de la fase. Una misma semilla no implica resultado idéntico entre versiones de GPU, kernels o modelos.

### 11.4 Reintentos y memoria

| Error | Conducta propuesta |
|---|---|
| GPU sin memoria | Liberar modelo previo; una nueva tentativa con perfil reducido explícito |
| Timeout HTTP | Reconciliar trabajo externo mediante ID antes de enviar otro |
| Dependencia CUDA rota | Detener ese proveedor, informar y solicitar a usuario repararlo |
| Imagen corrupta | Repetir fase solo si se puede regenerar con parámetros válidos |
| Malla vacía o NaN | Rechazar candidato; probar otra referencia o semilla |
| Triángulos excesivos | Pasar a optimización o revisión; no aprobar |
| Licencia no comprobada | Bloquear distribución |
| Disco lleno | Pausar cola; limpiar mediante política explícita sin borrar fuentes aprobadas |

Implementar backoff limitado para errores transitorios de conexión, no para errores de datos. Registrar stdout/stderr en rutas por intento, en lugar de mezclar todos los trabajos en una consola.

## 12. API local y experiencia de usuario

### 12.1 Endpoints propuestos de AssetForge (no son endpoints de los modelos)

| Método | Ruta | Acción |
|---|---|---|
| POST | /v1/jobs | Validar y encolar una especificación |
| POST | /v1/batches | Encolar varias especificaciones |
| GET | /v1/jobs/{id} | Estado, candidato actual, fase y errores |
| GET | /v1/jobs/{id}/candidates | Listar resultados y QA |
| POST | /v1/jobs/{id}/cancel | Solicitar cancelación |
| POST | /v1/jobs/{id}/retry | Nueva tentativa explícita |
| POST | /v1/assets/{id}/approve | Aprobar candidato revisado |
| POST | /v1/assets/{id}/reject | Rechazar con motivo |
| POST | /v1/assets/{id}/export | Crear paquete de exportación |
| GET | /v1/assets | Buscar por estilo, tipo y estado |
| GET | /v1/health | Disponibilidad de proveedores y VRAM |

Responder 202 para nuevos trabajos en cola, 422 para especificaciones inválidas, 404 para IDs inexistentes y 409 para transiciones incompatibles. No mantener el request HTTP abierto durante la inferencia. Devolver resultados con rutas lógicas relativas o endpoints de descarga autorizados.

### 12.2 CLI prevista

Estos comandos pertenecen a la aplicación a desarrollar; aún no existen en el sistema:

```bash
python -m app.cli doctor
python -m app.cli generate --spec examples/terminal.json
python -m app.cli batch --manifest examples/industrial_pack.json
python -m app.cli worker
python -m app.cli status --job-id UUID
python -m app.cli approve --asset-id UUID
python -m app.cli export --asset-id UUID --target godot
```

### 12.3 Interfaz web opcional

- Formulario de descripción y selección de tipo, estilo, número de candidatos, presupuesto de triángulos y textura.
- Entrada por imagen local con previsualización.
- Tablero de cola con estado, tiempo por fase y errores.
- Galería comparativa de candidatos, PNG de referencia y medidas.
- Visor GLB con rotación orbital, fondo neutro, vistas frontal/lateral/trasera, modo wireframe y luminancia de entorno controlada.
- Botones de aprobar, rechazar, regenerar y descargar.
- Catálogo filtrable de assets aprobados.
- Configuración de proveedores separada del formulario de usuario.

Para este sistema privado puede bastar FastAPI + HTML/JS y un visor Three.js cargado desde ficheros locales. No empezar por una interfaz sofisticada antes de producir un GLB válido.

## 13. Perfiles de calidad y consumo de recursos

### 13.1 Presupuesto orientativo, no estándar universal

| Uso | Triángulos objetivo | Textura inicial |
|---|---:|---:|
| Prop pequeño / móvil | 300–2.000 | 512 |
| Decorado low-poly | 1.000–5.000 | 512–1024 |
| Prop medio PC | 3.000–10.000 | 1024 |
| Prop destacado PC | 10.000–30.000 | 2048 |
| Colisionador simple | Primitiva o pocas caras | Sin textura |
| Icono | No aplica | 128–512 PNG |
| Textura tileable | No aplica | 512–2048 |

Los límites dependen del número de instancias visibles, tamaño de pantalla, plataforma, shaders y renderizador. En Godot, medir FPS, draw calls, consumo de VRAM y tiempos de render en una escena real. Un nivel con 500 cajas pequeñas puede ser más costoso que uno con una malla compleja.

### 13.2 Perfiles de configuración

```yaml
profiles:
  draft:
    image_size: 768
    image_steps: 20
    candidates: 1
    texture_resolution: 512
    max_triangles: 3000
  production:
    image_size: 1024
    image_steps: 25
    candidates: 3
    texture_resolution: 1024
    max_triangles: 8000
  hero:
    image_size: 1024
    image_steps: 35
    candidates: 2
    texture_resolution: 2048
    max_triangles: 30000
scheduler:
  gpu_concurrency: 1
  cpu_concurrency: 2
  gpu_safety_margin_mb: 2048
  stage_timeout_seconds: 1200
```

Medir pico real de VRAM por proveedor y dejar margen para escritorio y navegador. No lanzar Ollama, ComfyUI y reconstrucción simultáneamente. Después de ComfyUI, descargar modelos de GPU mediante mecanismos documentados de su versión o detener su proceso dedicado antes del backend 3D. Medir con nvidia-smi; una lectura puntual no garantiza ausencia de picos. No utilizar resolución 2048 de referencia sin pruebas previas. Separar imagen de entrada de resolución de textura exportada.

### 13.3 Benchmark de arranque

Diseñar un lote fijo: caja industrial, silla, farol, barril, terminal y objeto con asas. Para cada modelo/imagen registrar:

- Tiempo de carga de pesos, generación e inferencia.
- Pico de VRAM/RAM, tamaño de GLB y texturas.
- Triángulos antes y después, número de materiales.
- Acierto de la silueta, calidad posterior, estabilidad de UV y ausencia de agujeros indebidos.
- Fallos por etapa.
- Compatibilidad al importar en Godot.

No afirmar tiempos de segundos concretos para tu RTX hasta medirlos. Las cifras publicadas con A100/H100 no se extrapolan directamente.

## 14. QA automático y revisión visual

### 14.1 Validación GLB preliminar

```python
import struct
from pathlib import Path
import trimesh
import numpy as np

def inspect_glb(path: Path):
    with path.open("rb") as f:
        header = f.read(12)
    if len(header) != 12:
        raise ValueError("Encabezado incompleto")
    magic, version, declared_size = struct.unpack("<4sII", header)
    if magic != b"glTF" or version != 2 or declared_size != path.stat().st_size:
        raise ValueError("Encabezado GLB inválido")
    scene = trimesh.load(str(path), force="scene", process=False)
    if not scene.geometry or not scene.graph.nodes_geometry:
        raise ValueError("Escena sin geometría visible")
    total = 0
    for node in scene.graph.nodes_geometry:
        _, geom_name = scene.graph[node]
        mesh = scene.geometry[geom_name]
        if not isinstance(mesh, trimesh.Trimesh):
            raise ValueError("Geometría inesperada")
        if not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
            raise ValueError("Geometría vacía o no finita")
        total += len(mesh.faces)
    bounds = scene.bounds
    if bounds is None or not np.isfinite(bounds).all():
        raise ValueError("Dimensiones inválidas")
    extents = (bounds[1] - bounds[0]).tolist()
    return {"triangles_instanced": total, "bounds_m": extents,
            "geometry_count": len(scene.geometry)}
```

Este control detecta defectos básicos, no valida todo glTF. Integrar el validador de Khronos, leer su informe JSON y bloquear errores. Reimportar el GLB en Blender y Godot. Las mallas abiertas pueden ser legítimas (láminas o paredes), por lo que watertight no es una exigencia universal.

### 14.2 Matriz de aprobación

| Control | Bloquea exportación |
|---|---|
| PNG ilegible o GLB corrupto | Sí |
| Ninguna geometría / coordenadas no finitas en 3D | Sí |
| Triángulos superiores al perfil acordado | Sí, salvo revisión de presupuesto registrada |
| Texturas o materiales requeridos ausentes | Sí |
| Escala fuera de tolerancia del perfil | Sí |
| Pivote incorrecto | Sí para props y módulos que lo exijan |
| Silueta defectuosa o partes flotantes no deseadas | Revisión visual |
| Agujeros donde debe haber sólido | Revisión visual |
| Licencia/entrada sin autorización verificada | Sí |
| Fuente, semilla, versiones y manifiesto ausentes | Sí |

### 14.3 Checklist humano

- [ ] Las vistas frontal, lateral y trasera corresponden al briefing.
- [ ] No hay letras falsas, logotipos o marcas de agua.
- [ ] El recurso es coherente con la colección y no copia un diseño ajeno.
- [ ] No hay geometría basura, suelo involuntario ni partes separadas inesperadas.
- [ ] UV, texturas, albedo, escala y pivote son utilizables.
- [ ] La colisión es adecuada a su función.
- [ ] Se importó y visualizó correctamente en el motor.
- [ ] Licencia y procedencia documentadas.

## 15. Exportación, catálogo e integración en motores

### 15.1 Estructura de salida por prop

```text
exports/industrial_orbital_v1/terminal_industrial_01/
├── terminal_industrial_01.glb
├── terminal_industrial_01_lod1.glb
├── terminal_industrial_01_lod2.glb
├── preview/
│   ├── front.png
│   ├── rear.png
│   └── perspective.png
├── manifest.json
├── qa.json
└── LICENSES_AND_PROVENANCE.md
```

La imagen conceptual y el GLB bruto se guardan en la zona de trabajo; su inclusión en un paquete de distribución debe ser decisión expresa. No copiar pesos, repositorios, imágenes ajenas o modelos de IA al ZIP de assets. Guardar texturas externas únicamente si lo requiere el formato de exportación.

### 15.2 Manifiesto individual

```json
{
  "schema_version": 1,
  "asset_id": "uuid",
  "slug": "terminal_industrial_01",
  "kind": "prop_3d",
  "style": "industrial_orbital_v1",
  "format": "glb",
  "units": "meters",
  "up_axis": "Y",
  "target_height_m": 1.4,
  "triangle_budget": 8000,
  "actual_triangles": null,
  "texture_resolution": 1024,
  "reference_backend": "comfyui-sdxl",
  "mesh_backend": "stable-fast-3d",
  "backend_revision": null,
  "seed": 241008,
  "source_sha256": null,
  "file_sha256": null,
  "license_review": "pending",
  "qa_status": "pending",
  "approval": null
}
```

Los campos null son valores de ejemplo pendientes, no mediciones reales. Completar desde los artefactos y los resultados de inferencia. No inventar semilla del backend si este no la admite: conservar la de la referencia y registrar que la otra fase no es determinista.

### 15.3 Integración en Godot 4.x

1. Crear proyecto QA separado en Godot.
2. Copiar GLB aprobado a res://assets/props/ y esperar que el importador lo incorpore.
3. Abrir la escena importada y verificar que aparecen la malla, los materiales y texturas.
4. Instanciar en una escena propia (conservar la escena importada como fuente de solo lectura).
5. Añadir StaticBody3D o RigidBody3D y una CollisionShape3D apropiada en la escena propia.
6. Medir contra un objeto referencia de un metro.
7. Revisar luces, sombras y material en el renderizador de destino.
8. Para assets 2D, importar PNG, configurar filtrado y compresión según pixel art o alta resolución.
9. Añadir LOD y medir rendimiento cuando existan muchas instancias.
10. Automatizar prueba de importación en CI o local con una versión concreta del ejecutable Godot, usando su modo headless y la opción de importación correspondiente.

GLB es el destino preferente porque el formato glTF 2.0 puede conservar geometría y materiales en un único fichero binario y Godot recomienda glTF. FBX puede añadirse como exportador opcional para otros motores, con una prueba de ida y vuelta; OBJ sirve como intercambio básico, pero no conserva todas las características de escenas modernas.

## 16. Seguridad, derechos y privacidad

- APIs ligadas a localhost; no usar 0.0.0.0 por comodidad si no hay autenticación y configuración de red.
- Limitar el tamaño de las imágenes subidas y el número de píxeles antes de procesar.
- Validar magic bytes, formato y dimensiones; no confiar en extensiones.
- Resolver rutas con pathlib dentro de un directorio autorizado. Rechazar rutas absolutas y traversal en nombres recibidos.
- No ejecutar archivos, scripts, modelos pickle o nodos de terceros de origen dudoso. Preferir safetensors cuando el proveedor los soporte.
- Revisar código de custom nodes: pueden ejecutar Python arbitrario con permisos locales.
- Guardar hashes y revisiones Git; no instalar dependencias nuevas automáticamente a partir de texto de un modelo.
- Conservar términos de licenciantes, fecha de consulta, versión exacta de pesos y cadena de procedencia. No confundir licencia del código, pesos, imágenes de entrada y archivos generados.
- Bloquear paquetes de exportación si la licencia está marcada como desconocida, si hay referencias sin permiso o símbolos de terceros.
- Los permisos de un modelo no garantizan por sí solos que un resultado sea registrable, exclusivo, comercialmente libre de reclamaciones o que un marketplace lo acepte.
- Verificar condiciones específicas del canal de distribución. No borrar metadatos de procedencia exigidos.
- Para roles y usuarios adicionales, implementar autenticación, permisos por proyecto, auditoría y separaciones de trabajo.

## 17. Pruebas y definición de terminado

### 17.1 Pruebas del software

| Prueba | Resultado esperado |
|---|---|
| JSON válido | Se obtiene AssetSpec |
| Slug con ../ | Rechazado |
| Resolución 99999 | Rechazada |
| Tipo 2D y GLB | Rechazado por validación cruzada |
| ComfyUI desconectado | Error controlado, sin crear candidato falso |
| Historial de ComfyUI pendiente | Worker consulta hasta límite |
| Timeout después de encolar | Mantener ID y reconciliar |
| GLB de 10 bytes | Rechazado |
| GLB válido con exceso de triángulos | No publicable hasta resolver |
| PNG sin alfa para sprite | Rechazado o pasa a segmentación |
| Dos workers compiten por una GPU | No ejecutan inferencia GPU simultánea |
| Reinicio durante la inferencia | Recuperación o revisión sin duplicado ciego |
| Asset no aprobado | Exportación denegada |
| Modelo con licencia pendiente | Bloquear publicación |
| Exportación aprobada | Archivos presentes, checksums coinciden, importación exitosa |

Separar pruebas rápidas con proveedores simulados de pruebas de integración que requieren GPU. El fake backend puede devolver un GLB fixture original generado por Blender procedural; nunca vender ese resultado como inferencia real. Preparar fixtures de archivos dañados, imágenes sin alfa, JSON adverso y un archivo de malla válido.

### 17.2 Comandos de prueba previstos

```bash
python -m pytest -q
python -m pytest -m integration -q
python -m pytest -m gpu -q
```

Las marcas deben declararse en pyproject.toml; las pruebas rápidas no descargarán pesos ni iniciarán programas externos. Las de integración documentarán sus requisitos y podrán omitirse si el proveedor no está instalado.

## 18. Plan de construcción por fases para Cursor

| Fase | Entrega concreta | Criterio de aceptación |
|---|---|---|
| 0. Diagnóstico | Entornos aislados y doctor | CUDA funcional y Blender accesible |
| 1. Estructura | Dominio, SQLite, CLI, adaptadores falsos | Crear trabajo y recuperar estado |
| 2. Texto → PNG | ComfyUI cliente + workflow | PNG generado localmente desde texto |
| 3. Imagen → GLB | Stable Fast 3D o TripoSR | GLB generado que abre en visor |
| 4. Blender + QA | Normalización de props y validación | Escala, GLB y manifiesto comprobados |
| 5. Cola por lotes | Worker, checkpoints y caché | Diez trabajos y reinicio controlado |
| 6. 2D | Alfa, tiles, PNG y atlas | Importación de sprites y textura |
| 7. Catálogo | FastAPI y UI de revisión | Selección y exportación explícitas |
| 8. Producción | Benchmarks, LOD, pruebas Godot | Pack original consistente y revisado |

No comenzar por las fases 7 u 8. La primera prueba de concepto debe consistir en una sola terminal o caja, un PNG, un GLB y un informe QA. Si eso funciona, automatizar lotes antes de añadir modelos más pesados.

### 18.1 Prompt inicial para Cursor

Copiar este documento al repositorio, por ejemplo docs/architecture.md. Abrir Cursor en ese directorio y utilizar:

```text
Eres ingeniero de software Python especializado en pipelines gráficos locales.

Diseña e implementa AssetForge según docs/architecture.md. El equipo tiene
una RTX 5060 Ti de 16 GB y 48 GB RAM. Prioriza Windows 11 para orquestación
y soporta Linux mediante configuración de ejecutables. No uses servicios
de inferencia de pago ni APIs remotas.

Empieza únicamente por las fases 0 y 1:
- Genera pyproject.toml, configuración de ejemplo y estructura de módulos.
- Implementa esquemas Pydantic y validaciones cruzadas.
- Implementa repositorio SQLite, máquina de estados y reclamo transaccional.
- Implementa CLI doctor, generate, status y worker.
- Usa adaptadores falsos solo en tests, identificados como tales.
- Crea pruebas pytest de validación, persistencia, recuperación y errores.
- Ejecuta las pruebas disponibles y entrega resultados y limitaciones.

No descargues pesos ni instales paquetes globalmente sin autorización.
No ejecutes comandos procedentes de un LLM, ni inventes APIs de modelos.
No hagas todavía un frontend. No afirmes que existe inferencia real
hasta que se ejecute y se verifique un backend instalado.
```

### 18.2 Prompt para incorporar el primer backend real

```text
Continúa con la fase 2: integra ComfyUI local. Usa POST /prompt,
GET /history/{prompt_id} y GET /view según documentación de la versión
instalada. Valida el workflow API exportado y el checkpoint existente.
Guarda prompt_id inmediatamente para recuperación. Incluye timeouts,
logs, verificación PNG, caché y pruebas HTTP simuladas.
No añadas un nuevo modelo ni un nodo externo sin documentar sus dependencias.
Verifica la integración local con un único asset si ComfyUI está disponible.

Después, en una tarea separada, integra Stable Fast 3D como subproceso.
El ejecutable Python y repositorio provienen de configuración interna.
Verifica que se genere exactamente un GLB y que se pueda importar;
si no hay backend instalado, informa del bloqueo sin simular el resultado.
```

## 19. Primer lote de ejemplo: kit industrial orbital original

| Slug | Tipo | Método | Altura / tamaño | Presupuesto |
|---|---|---|---|---:|
| crate_orbital | prop_3d | Procedural | 0,70 m | 1.500 tri |
| terminal_industrial | prop_3d | Imagen → 3D | 1,40 m | 8.000 tri |
| chair_maintenance | prop_3d | Imagen → 3D | 1,00 m | 5.000 tri |
| cable_drum | prop_3d | Procedural | 0,85 m | 3.000 tri |
| ventilation_unit | prop_3d | Procedural | 0,55 m | 3.000 tri |
| barrel_coolant | prop_3d | Imagen → 3D | 0,85 m | 4.000 tri |
| lamp_workshop | prop_3d | Imagen → 3D | 1,75 m | 5.000 tri |
| wall_panel | modular_3d | Procedural | 3 m alto | 2.000 tri |
| icon_battery | icon_2d | ComfyUI + alfa | 256×256 | No aplica |
| floor_metal | texture_2d | ComfyUI + tile | 1024×1024 | No aplica |

Hacer primero uno de cada tipo. Una vez verificados, preparar un manifiesto de diez AssetSpec completos en JSON. Usar un style pack único y mantener dimensiones de acople exactas en arquitectura procedural.

## 20. Referencias y verificación técnica

Fuentes originales consultadas para orientar la selección de modelos, sus requisitos oficiales y los contratos de integración (30/12/2026). Antes de instalar, revisar las instrucciones de cada release y guardar un enlace a su revisión exacta. La arquitectura evita suponer que la rama principal futura es compatible con los ejemplos actuales.

| Fuente | Enlace |
|---|---|
| ComfyUI, rutas HTTP y WebSocket | https://github.com/Comfy-Org/docs/blob/main/development/comfyui-server/comms_routes.mdx |
| SDXL base, ficha y licencia | https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0 |
| Stable Fast 3D, instalación e inferencia | https://github.com/Stability-AI/stable-fast-3d |
| Stable Fast 3D, licencia | https://github.com/Stability-AI/stable-fast-3d/blob/main/LICENSE.md |
| TripoSR, instalación e inferencia | https://github.com/VAST-AI-Research/TripoSR |
| TripoSR, licencia | https://github.com/VAST-AI-Research/TripoSR/blob/main/LICENSE |
| TRELLIS | https://github.com/microsoft/TRELLIS |
| TRELLIS.2 | https://github.com/microsoft/TRELLIS.2 |
| Hunyuan3D-2, requisitos | https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/docs/source/modelzoo.md |
| Hunyuan3D-2, licencia territorial | https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE |
| Ollama, salidas estructuradas | https://docs.ollama.com/capabilities/structured-outputs |
| Ollama, generación | https://docs.ollama.com/api/generate |
| Blender, exportador glTF | https://docs.blender.org/api/main/bpy.ops.export_scene.html |
| Godot, formatos 3D | https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/available_formats.html |
| PyTorch, instalación | https://pytorch.org/get-started/locally/ |
| Validador glTF (herramienta complementaria) | https://github.com/KhronosGroup/glTF-Validator |

## 21. Conclusión y límites

El proyecto no necesita generar escenas inmensas ni entrenar redes neuronales desde el principio. Su valor está en conectar generación de imágenes, reconstrucción 3D, modelado procedural, validación y exportación reproducible en un único flujo controlado. Con 16 GB de VRAM, el enfoque secuencial y los backends ligeros son el perfil de partida más razonable.

La especificación no constituye una aplicación instalada. Los fragmentos de código son ejemplos de implementación y no se ha probado su ejecución con los modelos ni con Blender en el hardware de destino. El rendimiento, la compatibilidad de las extensiones CUDA y la calidad artística requieren validación práctica. La aprobación humana sigue siendo esencial antes de introducir un modelo en un juego o distribuirlo.

**Primer hito recomendado: escribir una descripción de un prop original y obtener un GLB válido, con textura, escala, pivote y un manifiesto reproducible.**
