"""Free AI professional photo of you, made from your one photo with free Hugging Face Spaces.

Tries PuLID-FLUX first (best quality), then InstantID, then PhotoMaker-V2. Free Spaces can be busy or
down; if all fail, the caller falls back to the designed card with your real photo.
An optional free HF_TOKEN secret (huggingface.co → Settings → Access Tokens) gives more free GPU time.
"""
import os
import random
import shutil
from pathlib import Path

NEG = ("text, letters, watermark, logo, signature, lowres, blurry, deformed face, extra fingers, bad hands, "
       "cartoon, illustration, 3d render, ugly, distorted")


def _prompt(scene):
    return ("professional corporate photograph of an Indian tech executive, CEO style portrait, " + scene +
            ", premium business attire, confident warm expression, sharp focus, natural soft lighting, "
            "shallow depth of field, magazine quality, photorealistic, 85mm")


def _path_of(result):
    """Gradio returns a path, a dict with 'path', or a gallery list; get the first image file."""
    if isinstance(result, (list, tuple)):
        for r in result:
            p = _path_of(r)
            if p:
                return p
        return None
    if isinstance(result, dict):
        return _path_of(result.get("path") or result.get("image") or result.get("url"))
    if isinstance(result, str) and Path(result).exists():
        return result
    return None


def _pulid_flux(client, face, scene, handle_file):
    return client.predict(prompt=_prompt(scene), id_image=handle_file(str(face)), start_step=0, guidance=4,
                          seed=str(random.randint(1, 2**31 - 1)), true_cfg=1, width=896, height=1120,
                          num_steps=20, id_weight=1, neg_prompt=NEG, timestep_to_start_cfg=1,
                          max_sequence_length=128, api_name="/generate_image")


def _instantid(client, face, scene, handle_file):
    return client.predict(face_image_path=handle_file(str(face)), pose_image_path=None, prompt=_prompt(scene),
                          negative_prompt=NEG, style_name="(No style)", num_steps=30,
                          identitynet_strength_ratio=0.8, adapter_strength_ratio=0.8, canny_strength=0.4,
                          depth_strength=0.4, controlnet_selection=["depth"], guidance_scale=5,
                          seed=random.randint(1, 2**31 - 1), scheduler="EulerDiscreteScheduler",
                          enable_lcm=False, enhance_face_region=True, api_name="/generate_image")


def _photomaker(client, face, scene, handle_file):
    return client.predict(upload_images=[handle_file(str(face))],
                          prompt="a photo of a man img, " + _prompt(scene), negative_prompt=NEG,
                          aspect_ratio_name=None, style_name="Photographic (Default)",
                          num_steps=40, style_strength_ratio=20, num_outputs=1, guidance_scale=5,
                          seed=random.randint(1, 2**31 - 1), use_doodle=False, sketch_image=None,
                          adapter_conditioning_scale=0.7, adapter_conditioning_factor=0.8,
                          api_name="/generate_image")


SPACES = [("yanze/PuLID-FLUX", _pulid_flux), ("InstantX/InstantID", _instantid),
          ("TencentARC/PhotoMaker-V2", _photomaker)]


def make_ai_photo(face_path, scene, out_path, log=print):
    from gradio_client import Client, handle_file
    token = os.environ.get("HF_TOKEN", "").strip() or None
    errors = []
    for space, fn in SPACES:
        try:
            client = Client(space, token=token, verbose=False) if token else Client(space, verbose=False)
            p = _path_of(fn(client, face_path, scene, handle_file))
            if not p:
                raise RuntimeError("no image returned")
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            from PIL import Image
            Image.open(p).convert("RGB").save(out_path, quality=95)
            log(f"AI photo made with {space}")
            return out_path
        except Exception as e:
            errors.append(f"{space}: {str(e)[:150]}")
            log(f"{space} failed: {e}")
    raise RuntimeError("free AI photo services busy: " + " | ".join(errors))
