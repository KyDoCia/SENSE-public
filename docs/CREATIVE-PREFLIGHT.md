# Creative delivery preflight

A single local, machine-readable delivery gate for a website, 3D assets and animation source. It complements agent skills: instead of trusting that an agent reports success, verify concrete invariants against the actual files. It does not require an LLM, API key, paid service or account.

## Try it

From an installed SENSE source checkout (Python 3.10+):

    python examples/creative-preflight/build_demo.py --out creative-demo
    sense preflight --root creative-demo --strict-warnings

The example creates a website, a real GLB triangle with two keyframes and a manifest. For a practical Blender example, install Blender separately, make its executable available on PATH and run:

    python scripts/test_creative_preflight.py --with-blender

This creates an original cube, animates it, saves an actual .blend, exports an animated GLB and verifies all three deliverables, then deliberately breaks the website asset reference and lowers the polygon budgets to confirm failure. The Blender fixture needs a compatible glTF exporter. The native example and fault-injection test run without Blender.

## Manifest and coverage

A version-1 JSON manifest is explicit about what counts as delivery. Paths are relative to the project root. Set budgets for the project, not a universal definition of quality:

    {
      "version": 1,
      "checks": [
        {"type": "web", "path": "site/index.html", "web_root": "site",
         "max_total_bytes": 2000000, "max_asset_bytes": 1000000, "require_alt": true},
        {"type": "gltf", "path": "site/assets/cube.glb",
         "max_triangles": 100000, "max_total_bytes": 1000000, "require_animation": true},
        {"type": "blend", "path": "scene.blend",
         "max_triangles": 100000, "require_animation": true}
      ]
    }

Run:

    sense preflight --root . --manifest sense.preflight.json --allow-blender --strict-warnings

Standard output is JSON. Exit 0 = all requested gates passed (and no warnings in strict mode); 1 = invalid invocation/manifest; 2 = failed or skipped gate, or strict warnings. A skipped Blender gate cannot create a passing overall report.

| Domain | Actual validation | Not validated |
|---|---|---|
| Web | Explicit local HTML dependencies, simple CSS URLs/imports, local asset sizes, optional alt attribute presence | Browser/JS execution, responsive visual quality, SPA routing, remote URLs, full CSS/HTML conformance, accessibility completeness |
| glTF/GLB 2 | Container/declared buffer bounds, local dependencies, common accessor structure, triangle count, actual finite strictly increasing animation sample times and supported output counts/shapes | Full glTF spec, extension semantics, render, vertex/index values, animation output values/playback, sparse decoding; triangle count is mesh definitions, not scene instances |
| Blender | Active-scene raw mesh triangles, stored action keyframe ranges, basic unpacked image dependencies, using Blender itself | Evaluated modifiers, linked library completeness, material correctness, render, playback/NLA binding, animation aesthetic quality |

The require_animation option means a nonzero verifiable keyframe span, not that a scene animation plays correctly. Web size budgets cover unique discovered local files; glTF size budgets cover entry plus unique external dependencies. Embedded bytes are already included in the file size. They are not browser transfer-size measurements. Native checks are bounded, read-only and never fetch remote resources. Paths escaping the root or referenced through symlinks are rejected. The --allow-blender option explicitly starts a trusted local executable, with factory startup and autoexec disabled; this is **not a security sandbox**. Never inspect an untrusted .blend this way. Blender's own loading behavior and dependencies are outside the native no-network guarantee.

## Reproduction

    python -m unittest discover -s tests -v
    python scripts/test_creative_preflight.py
    python scripts/test_creative_preflight.py --with-blender

Reference fixture: Blender 4.3.2, one cube (12 raw mesh triangles), one stored action spanning 48 frames, exported GLB with 49 time samples and 2 seconds of verified animation span. The source, exported model, and website passed their independent gates. These are fixture results, not a production-quality or performance claim.
