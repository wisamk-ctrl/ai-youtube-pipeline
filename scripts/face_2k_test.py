"""Branch only: rehearses the order and the pick-up with a clip that already exists. Spends nothing."""
import logging, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import requests
from pipeline.video import face_orders as fo
logging.basicConfig(level=logging.INFO, format="REHEARSAL %(message)s")
B = f"https://github.com/{fo.repo()}/releases/download/voice-shared/voice-333c1c500a8407bd8fb5.wav"
I = f"https://raw.githubusercontent.com/{fo.repo()}/main/assets/brand/presenter/look_d_navy_blazer_rest_v4.png"
def keep(k, url):
    n = requests.get(url, timeout=300).content
    open("face_2k.mp4", "wb").write(n); print("REHEARSAL kept", k, len(n), "bytes")
print("REHEARSAL got", fo.fetch("rehearsal", [{"key": "rehearsal1", "chunk": "01-face", "image": I, "audio": B, "engine": "heygen-avatar-6", "size": "2k", "seconds": 5.5}], os.environ["HEYGEN_API_KEY"], keep, wait_min=8))
