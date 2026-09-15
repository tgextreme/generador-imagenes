# Pack de concept art — Sombras de Miravet

Assets generados con SDXL Base 1.0 via `generate.cmd`. Salida en `ComfyUI/output/`.

## Generar todo el pack

```powershell
.\generate-miravet-pack.cmd
.\generate-miravet-pack.cmd 4242
```

## Presets y rutas

| Preset | Comando | Carpeta de salida |
|--------|---------|-------------------|
| Escena 16:9 (caballero) | `--preset miravet` | `miravet/` |
| Entorno castillo | `--preset miravet-environment` | `gamedev/miravet/environment/` |
| Retrato Arnau/NPC | `--preset miravet-npc` | `gamedev/miravet/npc/` |
| Prop (puerta/cofre) | `--preset miravet-prop` | `gamedev/miravet/prop/` |
| Icono sigilo HUD | `--preset miravet-stealth-ui` | `gamedev/miravet/stealth-ui/` |
| Icono documento | `--preset ui-icon --prefix gamedev/miravet/document` | `gamedev/miravet/document/` |

## Assets de referencia (seed 1307–1308)

| Asset | Archivo |
|-------|---------|
| Arnau + documentos | `gamedev/miravet/npc_00001_.png` |
| Castillo Ebro atardecer | `gamedev/miravet/environment_00001_.png` |
| Puerta de castillo | `gamedev/miravet/prop_00001_.png` |
| Cofre archivo | `gamedev/miravet/prop_00002_.png` |
| Icono sospecha | `gamedev/miravet/stealth-ui_00001_.png` |

## Direccion de arte

- Ano **1307**, persecucion templaria, Corona de Aragon
- **Sin magia fantasy** — documentos, politica, sigilo
- Paleta: piedra caliza, tierra, rojo templario `#8B1A1A`, cielo dorado
- Locaciones: Miravet, Ebro, Tortosa, monasterio

## Post-proceso sugerido

1. Recortar fondos grises/blancos en props e iconos
2. Downscale retratos a 512px ancho para UI dialogo
3. Entornos 16:9 como matte painting de referencia para blockout 3D
4. Iterar con `--seed` distinta hasta obtener variante usable
