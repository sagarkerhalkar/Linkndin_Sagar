"""Temporary: check which free Hugging Face face-photo Spaces are up and what their API looks like."""
import requests
from gradio_client import Client

SPACES = ["InstantX/InstantID", "yanze/PuLID-FLUX", "yanze/PuLID", "TencentARC/PhotoMaker-V2",
          "TencentARC/PhotoMaker", "ByteDance/InfiniteYou-FLUX", "multimodalart/Ip-Adapter-FaceID",
          "fffiloni/InstantIR", "ByteDance/UNO-FLUX", "ByteDance/USO", "Qwen/Qwen-Image-Edit",
          "black-forest-labs/FLUX.1-Kontext-Dev", "multimodalart/Qwen-Image-Edit-Fast"]
for s in SPACES:
    try:
        info = requests.get(f"https://huggingface.co/api/spaces/{s}", timeout=20).json()
        stage = info.get("runtime", {}).get("stage")
        hw = info.get("runtime", {}).get("hardware", {}).get("current")
        print(f"\n===== {s}: stage={stage} hw={hw} likes={info.get('likes')}")
        if stage != "RUNNING":
            continue
        c = Client(s, verbose=False)
        print(c.view_api(return_format="str", print_info=False)[:2500])
    except Exception as e:
        print(f"!! {s}: {type(e).__name__}: {str(e)[:200]}")
