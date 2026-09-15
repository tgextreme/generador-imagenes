"""Ensamblador de prompts SDXL desde parametros estructurados en espanol."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

DEFAULT_NEGATIVE = (
    "blurry, low quality, watermark, text, logo, distorted, deformed, ugly"
)

FORM_PRESETS: dict[str, dict[str, Any]] = {
    "cuadrado": {"width": 1024, "height": 1024},
    "square": {"width": 1024, "height": 1024},
    "retrato": {"width": 832, "height": 1216},
    "portrait": {"width": 832, "height": 1216},
    "panoramico": {"width": 1344, "height": 768},
    "landscape": {"width": 1216, "height": 832},
    "16:9": {"width": 1344, "height": 768},
    "isometrico": {"width": 1024, "height": 1024},
    "isometric": {"width": 1024, "height": 1024},
}

FORM_HINTS: dict[str, str] = {
    "cuadrado": "centered composition, plain neutral background",
    "square": "centered composition, plain neutral background",
    "retrato": "shoulders and head, dark vignette background, dialogue portrait framing",
    "portrait": "shoulders and head, dark vignette background, dialogue portrait framing",
    "panoramico": "cinematic wide shot, epic horizontal composition, atmospheric depth",
    "landscape": "wide horizontal composition, environmental depth",
    "16:9": "cinematic wide shot, epic horizontal composition, atmospheric depth",
    "isometrico": "2.5D orthographic isometric view, 30-degree angle, single object centered",
    "isometric": "2.5D orthographic isometric view, 30-degree angle, single object centered",
}

STYLE_BUNDLES: dict[str, dict[str, Any]] = {
    "pixel-art": {
        "label": "Sprite pixel art 16-bit",
        "prompt_lead": "pixel art game sprite of",
        "prompt_style": (
            "16-bit retro RPG style, limited 32-color palette, crisp hard pixels, "
            "clean silhouette, orthographic side view, plain solid white background, "
            "centered full body, single character, game asset"
        ),
        "negative": (
            "anti-aliased, smooth gradient, photorealistic, 3d render, "
            "realistic lighting, depth of field, multiple characters, cropped, "
            "noisy background"
        ),
        "default_form": "cuadrado",
        "steps": 28,
        "prefix": "gamedev/pixel-sprite",
        "default_tipo": "sprite",
    },
    "isometrico": {
        "label": "Prop isometrico 2.5D",
        "prompt_lead": "isometric game asset of",
        "prompt_style": (
            "2.5D orthographic isometric view, 30-degree angle, clean stylized "
            "illustration, hand-painted texture, soft ambient lighting, "
            "plain neutral gray background, single object centered, game-ready prop"
        ),
        "negative": (
            "perspective distortion, top-down view, side view, photorealistic, "
            "multiple objects, busy background"
        ),
        "default_form": "isometrico",
        "steps": 26,
        "prefix": "gamedev/isometric",
        "default_tipo": "prop",
    },
    "retrato": {
        "label": "Retrato dialogo pintado",
        "prompt_lead": "dialogue portrait bust of",
        "prompt_style": (
            "painterly digital illustration, expressive face, detailed costume, "
            "dramatic rim lighting, dark vignette background, shoulders and head, "
            "dialogue box portrait, highly detailed"
        ),
        "negative": (
            "full body, wide shot, landscape, multiple faces, cropped head, photograph"
        ),
        "default_form": "retrato",
        "steps": 24,
        "prefix": "gamedev/portrait",
        "default_tipo": "retrato",
    },
    "icono-ui": {
        "label": "Icono UI plano",
        "prompt_lead": "flat game UI icon of",
        "prompt_style": (
            "centered single symbol, bold readable silhouette, limited color palette, "
            "soft gradient background circle, mobile game inventory icon style, "
            "high contrast, no text, no letters"
        ),
        "negative": (
            "photorealistic, 3d render, complex scene, letters, numbers, "
            "multiple icons"
        ),
        "default_form": "cuadrado",
        "steps": 22,
        "prefix": "gamedev/ui-icon",
        "default_tipo": "icono",
    },
    "cinematico": {
        "label": "Plano cinematografico",
        "prompt_lead": "",
        "prompt_style": (
            "cinematic digital matte painting, volumetric light, dramatic clouds, "
            "painterly lighting, highly detailed, epic composition"
        ),
        "negative": (
            "fisheye, distorted perspective, hdr halos, photograph, oversaturated"
        ),
        "default_form": "16:9",
        "steps": 28,
        "prefix": "generated/cinematic",
        "default_tipo": "entorno",
    },
    "prop": {
        "label": "Prop medieval frontal",
        "prompt_lead": "game-ready medieval prop,",
        "prompt_style": (
            "orthographic front view, centered single object, painterly hand-textured "
            "stylized realism, soft neutral studio lighting, plain dark gray background, "
            "highly detailed"
        ),
        "negative": (
            "room interior, corridor, wide scene, multiple objects, character, hands, "
            "perspective distortion, isometric, top-down, modern hardware, plastic, "
            "busy background, cropped object"
        ),
        "default_form": "cuadrado",
        "steps": 26,
        "prefix": "gamedev/prop",
        "default_tipo": "prop",
    },
    "miravet": {
        "label": "Sombras de Miravet — historico Cataluna",
        "prompt_lead": "",
        "prompt_style": (
            "painterly digital illustration, historical realism not fantasy, "
            "Sombras de Miravet stealth adventure game, highly detailed"
        ),
        "negative": (
            "modern buildings, cars, anachronistic objects, anime, cartoon, "
            "glowing magic, oversaturated, photograph, hdr halos, fantasy armor"
        ),
        "default_form": "16:9",
        "steps": 28,
        "prefix": "gamedev/miravet/compose",
        "default_tipo": "entorno",
    },
    "acuarela": {
        "label": "Ilustracion acuarela historica",
        "prompt_lead": "",
        "prompt_style": (
            "traditional watercolor illustration, soft wet edges, paper texture, "
            "muted natural pigments, delicate brush strokes, atmospheric, "
            "historical art book style, highly detailed"
        ),
        "negative": (
            "photorealistic, 3d render, neon colors, oversaturated, hdr, "
            "digital hard edges, anime, cartoon, photograph"
        ),
        "default_form": "panoramico",
        "steps": 26,
        "prefix": "gamedev/watercolor",
        "default_tipo": "entorno",
    },
    "logo": {
        "label": "Emblema / logo de juego",
        "prompt_lead": "game logo symbol mark,",
        "prompt_style": (
            "stylized emblem, dark moody background, legible at small size, "
            "minimal high contrast composition, medieval historical drama, "
            "centered symbol, no text, no letters"
        ),
        "negative": (
            "readable text, letters, words, watermark, photorealistic, "
            "complex scene, multiple logos, busy background, neon colors, "
            "oversaturated, deformed"
        ),
        "default_form": "cuadrado",
        "steps": 26,
        "prefix": "gamedev/logo",
        "default_tipo": "logo",
    },
}

AMBIENTACION_BUNDLES: dict[str, dict[str, Any]] = {
    "neutro": {
        "positive": "",
        "negative": "",
        "prefix_root": "gamedev/custom",
    },
    "miravet": {
        "positive": (
            "Sombras de Miravet, medieval Catalonia 13th century, Crown of Aragon, "
            "muted earth tones, not high fantasy"
        ),
        "negative": (
            "modern buildings, cars, anachronistic objects, glowing magic, "
            "neon colors, oversaturated"
        ),
        "positive_by_tipo": {
            "entorno": (
                "Miravet castle limestone hill above the Ebro river, Tarragona Spain, "
                "cypress trees, olive groves, golden hour"
            ),
            "retrato": "historical realism, single face centered",
            "sprite": "limited palette, stealth adventure game asset",
        },
        "negative_by_tipo": {
            "entorno": "busy foreground characters, cartoon, anime",
            "retrato": "anime, cartoon, helmet covering face",
            "sprite": "anime, cartoon",
            "prop": "character, hands",
            "icono": "photorealistic, complex scene",
        },
        "prefix_root": "gamedev/miravet",
    },
    "tortosa": {
        "positive": (
            "medieval Tortosa river port on the Ebro, Crown of Aragon 14th century, "
            "muted earth tones, historical realism, Sombras de Miravet"
        ),
        "negative": (
            "modern buildings, cars, anachronistic objects, glowing magic, "
            "neon colors, oversaturated"
        ),
        "positive_by_tipo": {
            "entorno": (
                "stone quay, wooden boats, walled city in background, overcast "
                "dramatic sky, compact game level vista"
            ),
            "retrato": "river merchant or soldier, weathered face, historical costume",
            "prop": "medieval river trade object, worn wood and iron",
        },
        "negative_by_tipo": {
            "entorno": "busy modern port, cartoon, anime",
            "retrato": "anime, cartoon, modern clothing",
            "prop": "plastic, modern hardware",
        },
        "prefix_root": "gamedev/miravet/tortosa",
    },
    "monasterio": {
        "positive": (
            "medieval Catalan monastery, 13th century, candlelit stone interior, "
            "Sombras de Miravet, muted earth tones, historical realism"
        ),
        "negative": (
            "modern furniture, electric light, anachronistic objects, glowing magic, "
            "neon colors, oversaturated"
        ),
        "positive_by_tipo": {
            "entorno": (
                "scriptorium or cloister, stone arches, wooden desks, candles, "
                "warm amber light, deep shadows, atmospheric stealth game environment"
            ),
            "retrato": "monk or scribe, humble robes, serious expression",
            "prop": "medieval manuscript, ink pot, candle holder, wooden desk item",
            "icono": "simple medieval religious symbol, muted palette",
        },
        "negative_by_tipo": {
            "entorno": "modern library, fluorescent light, cartoon",
            "retrato": "anime, cartoon, fantasy magic",
            "prop": "modern office supplies, plastic",
        },
        "prefix_root": "gamedev/miravet/monasterio",
    },
}

ESCENA_BUNDLES: dict[str, dict[str, Any]] = {
    "sigilo": {
        "label": "Escena sigilo tercera persona",
        "extra_positive": (
            "third-person stealth game scene, soldier hiding in shadow of stone corridor, "
            "patrol torchlight ahead, moody low-key lighting, tense atmosphere, "
            "cinematic game screenshot style, historical medieval Catalonia"
        ),
        "extra_negative": (
            "bright daylight, open field, cartoon combat, fantasy magic glow, "
            "oversaturated action"
        ),
        "default_form": "16:9",
        "steps": 28,
        "default_tipo": "entorno",
        "prefix_suffix": "stealth",
    },
    "combate": {
        "label": "Vigneta combate espada y escudo",
        "extra_positive": (
            "medieval sword and shield combat, templar knight blocking with heater shield, "
            "stone courtyard under attack, smoke and chaos, realistic not exaggerated, "
            "dynamic action composition, painterly game art, Catalan 1307"
        ),
        "extra_negative": (
            "anime action lines, exaggerated pose, glowing magic, modern weapons, "
            "cartoon, oversaturated blood"
        ),
        "default_form": "16:9",
        "steps": 28,
        "default_tipo": "entorno",
        "prefix_suffix": "combate",
    },
}

TIPO_NEGATIVE: dict[str, str] = {
    "sprite": "multiple characters",
    "prop": "multiple objects, character",
    "retrato": "full body, wide shot, landscape, multiple faces",
    "entorno": "portrait, bust, busy foreground characters",
    "icono": "multiple icons, readable text, letters",
    "logo": "readable text, letters, words, multiple logos",
}


@dataclass(frozen=True)
class PromptRequest:
    sujeto: str
    estilo: str = "pixel-art"
    forma: str | None = None
    ambientacion: str = "neutro"
    tipo: str | None = None
    animo: str | None = None
    paleta: str | None = None
    escena: str | None = None
    extra: str = ""
    negativo_extra: str = ""
    pasos: int | None = None
    prefix: str | None = None
    raw_prompt: str | None = None
    raw_negative: str | None = None


@dataclass(frozen=True)
class PromptResult:
    prompt: str
    negative: str
    width: int
    height: int
    steps: int
    prefix: str
    meta: dict[str, str] = field(default_factory=dict)


def _normalize_key(value: str) -> str:
    return re.sub(r"[\s_]+", "-", value.strip().lower())


def _dedupe_fragments(*parts: str) -> str:
    seen: set[str] = set()
    tokens: list[str] = []
    for part in parts:
        for raw in part.split(","):
            fragment = raw.strip()
            if not fragment:
                continue
            key = fragment.lower()
            if key in seen:
                continue
            seen.add(key)
            tokens.append(fragment)
    return ", ".join(tokens)


def list_styles() -> None:
    print("Estilos (--estilo):")
    for key, bundle in STYLE_BUNDLES.items():
        form = bundle.get("default_form", "cuadrado")
        dims = FORM_PRESETS.get(form, FORM_PRESETS["cuadrado"])
        print(
            f"  {key}: {bundle['label']} — "
            f"{dims['width']}x{dims['height']}, {bundle['steps']} steps"
        )
    print("\nFormas (--forma): cuadrado, retrato, panoramico, 16:9, isometrico")
    print("Ambientaciones (--ambientacion): neutro, miravet, tortosa, monasterio")
    print("Escenas (--escena): sigilo, combate")


def resolve_style_bundle(estilo: str | None) -> dict[str, Any]:
    if not estilo:
        return STYLE_BUNDLES["pixel-art"]
    key = _normalize_key(estilo)
    if key not in STYLE_BUNDLES:
        known = ", ".join(sorted(STYLE_BUNDLES))
        raise ValueError(f"Estilo desconocido: {estilo!r}. Opciones: {known}")
    return STYLE_BUNDLES[key]


def resolve_ambientacion(name: str | None) -> dict[str, Any]:
    key = _normalize_key(name or "neutro")
    if key not in AMBIENTACION_BUNDLES:
        known = ", ".join(sorted(AMBIENTACION_BUNDLES))
        raise ValueError(f"Ambientacion desconocida: {name!r}. Opciones: {known}")
    return AMBIENTACION_BUNDLES[key]


def resolve_escena(name: str | None) -> dict[str, Any] | None:
    if not name:
        return None
    key = _normalize_key(name)
    if key not in ESCENA_BUNDLES:
        known = ", ".join(sorted(ESCENA_BUNDLES))
        raise ValueError(f"Escena desconocida: {name!r}. Opciones: {known}")
    return ESCENA_BUNDLES[key]


def resolve_form(name: str | None, bundle: dict[str, Any], escena: dict[str, Any] | None) -> tuple[str, dict[str, Any]]:
    default = escena.get("default_form") if escena else bundle.get("default_form", "cuadrado")
    key = _normalize_key(name or default)
    if key not in FORM_PRESETS:
        known = ", ".join(sorted(set(FORM_PRESETS.keys())))
        raise ValueError(f"Forma desconocida: {name!r}. Opciones: {known}")
    return key, FORM_PRESETS[key]


def resolve_tipo(estilo_key: str, tipo: str | None, bundle: dict[str, Any]) -> str:
    if tipo:
        key = _normalize_key(tipo)
        if key not in ("sprite", "prop", "retrato", "entorno", "icono", "logo"):
            raise ValueError(f"Tipo desconocido: {tipo!r}")
        return key
    return bundle.get("default_tipo", "sprite")


def resolve_prefix(
    *,
    ambientacion: dict[str, Any],
    estilo_key: str,
    tipo: str,
    sujeto: str,
    override: str | None,
    bundle: dict[str, Any],
    escena: dict[str, Any] | None = None,
) -> str:
    if override:
        return override.strip().strip("/")
    root = ambientacion.get("prefix_root", bundle.get("prefix", "generated/imagen"))
    slug = re.sub(r"[^a-z0-9]+", "-", sujeto.lower()).strip("-")[:36] or "asset"
    if escena:
        return f"{root}/{escena['prefix_suffix']}/{slug}"
    return f"{root}/{tipo}/{slug}"


def assemble_prompt(
    req: PromptRequest,
    bundle: dict[str, Any],
    ambientacion: dict[str, Any],
    *,
    form_key: str,
    tipo: str,
    escena: dict[str, Any] | None = None,
) -> str:
    if req.raw_prompt:
        return req.raw_prompt.strip()

    subject = req.sujeto.strip()
    lead = bundle.get("prompt_lead", "").strip()
    if lead:
        subject_part = f"{lead} {subject}"
    else:
        subject_part = subject

    parts = [
        subject_part,
        bundle.get("prompt_style", ""),
        FORM_HINTS.get(form_key, ""),
        ambientacion.get("positive", ""),
        ambientacion.get("positive_by_tipo", {}).get(tipo, ""),
        escena.get("extra_positive", "") if escena else "",
        req.ambientacion and req.animo and f"mood: {req.animo}",
        req.paleta and f"color palette: {req.paleta}",
        req.extra,
    ]
    return _dedupe_fragments(*(p for p in parts if p))


def assemble_negative(
    req: PromptRequest,
    bundle: dict[str, Any],
    ambientacion: dict[str, Any],
    *,
    tipo: str,
    escena: dict[str, Any] | None = None,
) -> str:
    if req.raw_negative:
        return req.raw_negative.strip()

    return _dedupe_fragments(
        DEFAULT_NEGATIVE,
        bundle.get("negative", ""),
        TIPO_NEGATIVE.get(tipo, ""),
        ambientacion.get("negative", ""),
        ambientacion.get("negative_by_tipo", {}).get(tipo, ""),
        escena.get("extra_negative", "") if escena else "",
        req.negativo_extra,
    )


def build_prompt(req: PromptRequest) -> PromptResult:
    estilo_key = _normalize_key(req.estilo)
    bundle = resolve_style_bundle(estilo_key)
    ambientacion = resolve_ambientacion(req.ambientacion)
    escena = resolve_escena(req.escena)
    form_key, form = resolve_form(req.forma, bundle, escena)
    tipo = resolve_tipo(estilo_key, req.tipo, bundle)
    if escena:
        tipo = escena.get("default_tipo", tipo)

    prompt = assemble_prompt(req, bundle, ambientacion, form_key=form_key, tipo=tipo, escena=escena)
    negative = assemble_negative(req, bundle, ambientacion, tipo=tipo, escena=escena)

    steps = req.pasos or form.get("steps") or (escena.get("steps") if escena else None) or bundle["steps"]
    prefix = resolve_prefix(
        ambientacion=ambientacion,
        estilo_key=estilo_key,
        tipo=tipo,
        sujeto=req.sujeto,
        override=req.prefix,
        bundle=bundle,
        escena=escena,
    )

    return PromptResult(
        prompt=prompt,
        negative=negative,
        width=int(form["width"]),
        height=int(form["height"]),
        steps=int(steps),
        prefix=prefix,
        meta={
            "estilo": estilo_key,
            "forma": form_key,
            "ambientacion": _normalize_key(req.ambientacion),
            "tipo": tipo,
            "escena": _normalize_key(req.escena) if req.escena else "",
        },
    )
