# Pack de concept art — Sombras de Miravet

Assets generados con SDXL Base 1.0 via `generate.cmd`. Salida en `ComfyUI/output/`.

## Generar con compositor (`imagen.cmd`)

```powershell
.\imagen.cmd -s "goblin archer" -e pixel-art -f cuadrado -a miravet
.\imagen.cmd -s "river port at dawn" -e cinematico -f 16:9 -a tortosa
.\imagen.cmd -s "scriptorium with candles" -e acuarela -a monasterio
.\imagen.cmd -s "templar cross and castle" -e logo -a miravet
.\imagen.cmd -s "Arnau in dark corridor" -e miravet -f 16:9 -a miravet --escena sigilo
.\imagen.cmd -s "knight blocking attack" -e cinematico -a miravet --escena combate

Pack completo via compositor:

```powershell
.\imagen-miravet-pack.cmd
.\imagen-miravet-pack.cmd 4242
```

Estilos: `pixel-art`, `retrato`, `isometrico`, `icono-ui`, `cinematico`, `prop`, `acuarela`, `logo`, `miravet`

Ambientaciones: `miravet`, `tortosa`, `monasterio`, `neutro`

Escenas: `sigilo`, `combate`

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
| Guardia templario | `--preset miravet-guard` | `gamedev/miravet/guard/` |
| Puerto Tortosa | `--preset miravet-tortosa` | `gamedev/miravet/tortosa/` |
| Logo / emblema | `--preset miravet-logo` | `gamedev/miravet/logo/` |

## Assets de referencia (seed 1307–1308)

| Asset | Archivo |
|-------|---------|
| Arnau + documentos | `gamedev/miravet/npc_00001_.png` |
| Castillo Ebro atardecer | `gamedev/miravet/environment_00001_.png` |
| Puerta de castillo | `gamedev/miravet/prop_00001_.png` |
| Cofre archivo | `gamedev/miravet/prop_00002_.png` |
| Icono sospecha | `gamedev/miravet/stealth-ui_00001_.png` |
| Guardia templario | `gamedev/miravet/guard_00001_.png` |
| Puerto Tortosa | `gamedev/miravet/tortosa_00001_.png` |
| Emblema logo | `gamedev/miravet/logo_00001_.png` |
| Icono documento | `gamedev/miravet/document_00001_.png` |
| Escena sigilo (corredor) | `gamedev/miravet/stealth/arnau-hiding-in-castle-corridor_00001_.png` |
| Escena combate (courtyard) | `gamedev/miravet/combate/templar-knight-blocking-with-shield-_00001_.png` |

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
