# Campus backgrounds

The active game now uses the pixel-art versions in `pixel/`. This folder retains the photo-based originals. See `pixel/README.md` for the conversion prompt and rendering details.

Generated from the user's classroom, ECE laboratory and ECE department photographs using the built-in image generator. Original photographs and the previous courtyard asset are preserved.

Camera: mean horizontal fighter position, exponential smoothing, maximum 72 pixels each way, frozen during world-freezing cinematics. Each new arena randomly selects a location excluding the previous one; rounds share the same location. Training retains its dojo. Combat coordinates and HUD stay unchanged.

Images keep their aspect ratio and cover 1280x720 with 96 pixels of horizontal margin each side. All three load/scale at renderer startup. No color filter. The entire photographed room pans coherently; furniture is not split into independent layers.

## Generation prompts

### classroom.png

Source: KakaoTalk_20261126_233447316.jpg

Use case: precise-object-edit. Asset: photorealistic school fighting-game background, landscape 16:9. Use attached photo as edit target and faithfully preserve the actual room identity, colors, material texture, ordinary fluorescent lighting and photographic appearance. Recompose into a level straight-on wide fighting stage: ceiling only upper 18%, recognizable room objects in middle/back, continuous unobstructed floor across full width in bottom 32%, fighters will stand at 80% image height. Keep scenery behind that fighting lane. Extend sides naturally for horizontal scrolling. No people, fighters, UI, text overlays, borders or watermark. No cartoon, pixel art, dramatic grading, new neon or fantasy. Preserve cream walls, silver-framed large whiteboard, fluorescent fixtures, red extinguisher at left, gray lectern at far right. Remove foreground desk edge; widen empty pale vinyl floor. Preserve original subtly warm gray/cream colors.

### ece_lab.png

Source: KakaoTalk_20261126_233447316_03.jpg

Use case: precise-object-edit. Asset: photorealistic school fighting-game background, landscape 16:9. Use attached photo as edit target and faithfully preserve the actual room identity, colors, material texture, ordinary fluorescent lighting and photographic appearance. Recompose into a level straight-on wide fighting stage: ceiling only upper 18%, recognizable room objects in middle/back, continuous unobstructed floor across full width in bottom 32%, fighters will stand at 80% image height. Keep scenery behind that fighting lane. Extend sides naturally for horizontal scrolling. No people, fighters, UI, text overlays, borders or watermark. No cartoon, pixel art, dramatic grading, new neon or fantasy. Preserve black monitors on silver arms, rows of black laboratory benches and gray instruments, hanging displays, off-white walls, fluorescent ceiling and square light-gray tiled floor. Move front benches back to leave a clear horizontal foreground fighting lane, with lab benches filling the middle distance. Keep realistic reference equipment, no invented glowing sci-fi machines.

### ece_department.png

Source: KakaoTalk_20261126_233447316_05.jpg

Use case: precise-object-edit. Asset: photorealistic school fighting-game background, landscape 16:9. Use attached photo as edit target and faithfully preserve the actual room identity, colors, material texture, ordinary fluorescent lighting and photographic appearance. Recompose into a level straight-on wide fighting stage: ceiling only upper 18%, recognizable room objects in middle/back, continuous unobstructed floor across full width in bottom 32%, fighters will stand at 80% image height. Keep scenery behind that fighting lane. Extend sides naturally for horizontal scrolling. No people, fighters, UI, text overlays, borders or watermark. No cartoon, pixel art, dramatic grading, new neon or fantasy. Preserve gray wall, four cream office doors, central red illuminated Utah U picture, robot picture to its left and research picture on right, red baseboard, dark burgundy carpet and recessed ceiling lights. Remove foreground sofas and table to reveal clear continuous carpet fighting lane. Preserve natural reference gray/red/cream palette and framed images. Level verticals and widen sides.
