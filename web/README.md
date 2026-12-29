# AgentHat landing page

Static site: HTML, CSS and vanilla JavaScript. No build step, no CDN, no tracking.

## Run it

Open `index.html`, or serve the folder:

```bash
python -m http.server 8000 --directory web
```

## Files

| Path | Purpose |
|:--|:--|
| `index.html` | Page content |
| `css/` | `main` (tokens, layout), `components`, `animations`, `responsive` |
| `js/animations.js` | Reveals, scroll drift |
| `js/navigation.js` | Active section marker, mobile menu |
| `js/interactions.js` | Provider index, copy button |
| `js/hat-data.js`, `js/mesh.js` | The traced hat solid and its brushed-metal WebGL renderer |
| `js/stage.js` | Hero emblem entrance and pointer response |
| `js/hero.js` | Full-size screenshot viewer |
| `js/workstation.js` | Scroll-driven tour of the app screens |
| `assets/images/` | Captures of the v0.1.0 frontend with demo data and a scripted model; refresh when the UI changes |
| `js/operations.js` | Illustrative agent session |
| `js/evidence.js` | SHA-256 integrity demo (needs https, localhost or a local file) |

## Keeping claims accurate

Provider, tool and feature text follows the source at v0.1.0. Update it when the app changes,
for example when an installer ships or providers are tested with live keys.

## Third-party

- Archivo and JetBrains Mono (SIL Open Font License 1.1), see `assets/fonts/`
- Lucide icons (ISC License), inlined as SVG, see `assets/icons/`
