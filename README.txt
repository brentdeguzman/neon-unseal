NEON UNSEAL v0.14 — POP ARCADE

Extract all files together. Open Neon_Unseal.html in Chrome or Edge. Internet access is required for Three.js and VRM library CDN imports; both GLB characters are bundled. Choose Red Haired Girl or Juri Han. WASD/arrows to move, hold Space to cut, release to break closed loops.

Red Haired Girl: original asset title "anime girl" by demidrew, CC BY 4.0, per embedded GLB metadata. Source: https://sketchfab.com/3d-models/anime-girl-3dc65ecd2fc04f16bea1ec3d7b4673f0
License: https://creativecommons.org/licenses/by/4.0/
Changes: runtime normalization, model-specific puzzle grid, opaque regional shader, no changes to original textures or outfit. Original static pose retained (no rig).

Juri Han asset: lawlietrecluze, Sketchfab metadata CC BY 4.0; original character Capcom. Source: https://sketchfab.com/3d-models/streer-fighter-juri-han-t-pose-3b7fc93f59c04a668c108961168cf967. Verify third-party character rights before redistribution.
Other avatars use remote sources as before.

Pop Arcade: bundled characters now use merged four-sided tiles (Red 250 quads; Juri 247 quads and 6 triangles). Tiles follow the existing surface and retain opaque seal mapping. The remaining VRoid models use their existing grids. New title, help, credits and character select screens. Internet still required for the engine.


GITHUB PAGES HOTFIX v0.14.1
The old juri-model.js is not used. Remove it from the deployed folder. All six juri-part files and juri-assemble.js must be uploaded as regular Git files, not LFS pointers. If Git LFS uses a wildcard rule such as *.js, adjust .gitattributes so these files are not tracked by LFS. index.html is the Pages entry and Neon_Unseal.html is the equivalent local entry. Upload all files into the same publishing directory. Original model data is unchanged.
