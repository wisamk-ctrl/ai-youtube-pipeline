# Presenter clips on HeyGen plan credits: ask first (founder 2026-12-28)

The Pro plan's credits (1,000 a month, about 1 credit a second of 2K face) can pay for the face clips instead of the prepaid API
wallet. Only the HeyGen connector in a Claude session can spend them. **The founder wants to be asked every time: no scheduled
task, no standing approval, no spend without a yes for that episode and that number.**

1. The founder approves the narration. The `voicelisten` run's log says what is left: `Face clips still to make: 54 s, about 54
   HeyGen plan credits or $7.02 from the prepaid wallet`.
2. Claude asks: how many clips or seconds, how many credits. On a no, nothing is started.
3. On a yes, Claude starts the render with that number: `weekly.yml`, phase `assemble`, input `face_credits`. The render orders the
   clips on the branch `face-orders` and waits (`face_wait_minutes`). If they need more than was approved it stops and says so.
4. In the same session: `python scripts/face_orders.py claim <week> <credits>`, then for each clip printed one
   `create_video_from_image` (image, audioUrl, engine, resolution = size, aspectRatio auto, motionPrompt only if it has a motion)
   and at once `python scripts/face_orders.py made <week> <key> <video_id>`. A refused or unclear call is recorded with `failed`
   and never repeated.
5. The render reads the clips and carries on. If one is missing it stops; it does not fall back to the wallet.

A render without `face_credits` works as before: the prepaid wallet, within `budget.heygen`. Breaking Shorts and `-short-` weeks
always do. Safeguards: only the presenter picture in the settings and audio on this repository's releases; at most 150 s an order;
an order is claimed before anything is paid, so two sessions cannot both make it.
