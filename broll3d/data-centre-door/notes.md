# data-centre-door, look test v2
- **Shot:** 85 mm, f/11, 0.85 m from the lock. Hero: a 26 mm turned bolt in a cast drive housing and front guide on the fixed post, and its
  milled keep on the sliding leaf. Second: the card reader at the left, no keypad, wave mark, worn lower and right rim, amber lamp.
  Behind: dark racks, few irregular lights, no ceiling fixture. The conduit and junction box are gone.
- **The bolt is on the post, the keep on the leaf** (v1 had it the other way round): the leaf leaves this close frame, the bolt must not.
- **Motion (frames):** lamp up 21-29; bolt back 30-50 (38 mm, two turned grooves show the travel); leaf opens 54-150 (0.62 m), slow start;
  stands to 160; closes 160-264, 1.6 mm press into the seal; bolt home 270-287; lamp down 289-297. The leaf is out of frame about 100-205.
- **Light:** one warm raking key; "graze" is linked to the bolt alone so that the round steel has something to mirror; the cool fill
  (bounce and spill) follows the gap.
- **Checks:** 1 vs 301 mean 0.013, max 23 of 255 (640x360, 24 samples); frame 84 alone vs from 82: difference 0.
  Five frames each at 1080p, 64 samples: bolt travelling 38-42, leaf moving 76-80, all closed 8-12, analysed with flick.py (motion taken out per tile):
  glass at most 2.1; post and bolt at most 13.4; leaf edge and keep 11.7 standing. Moving, tiles that hold a sliding edge
  and still background read up to 60 because no one shift fits them; looked at by eye, side by side: clean. Not tested: frames 100-260.
- **v1** (reader as hero, 50 mm): scene_v1.py, out/look_test_v1.jpg, out/strip_v1.jpg.
- **`also`:** "security gate" left out, it is a door.

## Motion test (960x540, 16 samples, 300 frames)
- Change per frame: mean 1.69, largest 6.54 at 94 (the leaf crossing the frame), loop point 0.67. No lone jumps. Blown at most 0.02%, violet 0.
- There-and-back change 0.415 on average, worst tile 1.97, where the leaf's bright edge and the keep pass.
- 9 tile steps, worst 1.71 at 226. Looked at by eye at 89-93, 100-104 and 224-228: each is a rack light coming out from behind the moving leaf.
- Frames 140-144, 176-180 and 240-244 (not tested before) are steady at this size.
