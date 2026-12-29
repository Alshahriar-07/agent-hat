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
| `js/hat-data.js` | Mesh traced from `assets/icon.png` |
| `js/mesh.js` | Canvas renderer for the hat |
| `js/intro.js` | Opening sequence (once per tab session; Esc skips; off for reduced motion) |
| `js/animations.js` | Hero loop, reveals, scroll drift |
| `js/navigation.js` | Active section marker, mobile menu |
| `js/interactions.js` | Tabs, provider index, copy button |
| `js/operations.js` | Illustrative agent session |
| `js/evidence.js` | SHA-256 integrity demo (needs https, localhost or a local file) |

## Keeping claims accurate

Provider, tool and feature text follows the source at v0.1.0. Update it when the app changes,
for example when an installer ships or providers are tested with live keys.

## Third-party

- Space Grotesk and JetBrains Mono (SIL Open Font License 1.1), see `assets/fonts/`
- Lucide icons (ISC License), inlined as SVG, see `assets/icons/`
