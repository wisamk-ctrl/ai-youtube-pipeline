# Presenter clips on HeyGen plan credits (founder 2026-12-28)

The Pro plan's credits (1,000 a month, about 1 credit a second of 2K face) sat unused while the face clips were paid from the
prepaid API wallet. Only the HeyGen connector in a Claude session can spend plan credits, so:

1. A full-episode render that is missing face clips writes an order on the branch `face-orders` and waits (`face_wait_minutes`).
   Renders with face clips start only after the founder approved the narration, so the order is the go-ahead.
2. The scheduled Claude task "AI This Week: face clips on HeyGen plan credits" takes the order (`scripts/face_orders.py claim`),
   makes each clip, and records its video id (`made`). It runs hourly on Friday and Saturday, 09:07 to 23:07 Gulf.
3. The render reads the clips with the API key and keeps them on the week's release as before.
4. Anything not delivered in time is bought from the wallet; if the wallet is short the render stops and says so.

**Starting a full-episode render from a Claude session on another day or hour:** run that scheduled task right after the
dispatch, so the render does not wait for nothing.

Breaking Shorts and `-short-` weeks never order: they cannot wait, and stay on the wallet. `face_pay: wallet` turns it all off.
Safeguards: only the presenter picture in the settings and audio on this repository's releases; at most 150 s an order; an order
is claimed before anything is paid, so two runs cannot both make it; a claimed clip is never made again by the task.
