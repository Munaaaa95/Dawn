"""Turn photos into numbers with a pretrained image model.

python src/classifier/embed.py dinov3_s [--roles core extra_photo ...]
Saves data/emb/<model>.npz as it goes, so it can be stopped and restarted.
"""
import argparse
from functools import lru_cache

import numpy as np
from PIL import Image

from data import DATA, choose

TIMM = {
    "resnet50": "resnet50",
    "dinov3_s": "vit_small_patch16_dinov3.lvd1689m",
    "dinov3_b": "vit_base_patch16_dinov3.lvd1689m",
    "siglip2_b": "vit_base_patch16_siglip_224.v2_webli",
}


@lru_cache(maxsize=1)
def load(name):
    """Return a function that takes a list of PIL images and gives one row of numbers for each.

    With patches=True it also gives the numbers for each small square of each image. The DINOv3 row is
    exactly the average of its squares, which is what lets classifier.py say how much each one counted.
    """
    import torch
    import timm
    net = timm.create_model(TIMM[name], pretrained=True, num_classes=0).eval()
    transform = timm.data.create_transform(**timm.data.resolve_data_config({}, model=net))

    def run(images, patches=False):
        with torch.inference_mode():
            x = torch.stack([transform(i) for i in images])
            if not patches:
                return net(x).numpy()
            tokens = net.forward_features(x)
            return net.forward_head(tokens).numpy(), tokens[:, net.num_prefix_tokens:].numpy()
    return run


def saved(name):
    path = DATA / "emb" / f"{name}.npz"
    if not path.exists():
        return {}
    with np.load(path) as f:
        return dict(zip(f["photo"].tolist(), f["x"]))


def save(name, done):
    path = DATA / "emb" / f"{name}.npz"
    path.parent.mkdir(exist_ok=True)
    part = path.with_name(f"{name}.part.npz")
    np.savez(part, photo=np.array(list(done)), x=np.stack(list(done.values())))
    part.replace(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+")
    ap.add_argument("--roles", nargs="+", default=["core"])
    a = ap.parse_args()
    d = choose()
    files = {f.stem: f for f in (DATA / "scin_images").iterdir() if f.suffix in (".png", ".jpg", ".jpeg")}
    for name in a.models:
        done = saved(name)
        todo = []
        for role in a.roles:
            for photo in d.loc[d["role"] == role, "photo"]:
                file = files.get(photo)
                if file and photo not in done:
                    todo.append((photo, file))
        print(name, "to do:", len(todo), flush=True)
        for i in range(0, len(todo), 16):
            batch = todo[i:i + 16]
            x = load(name)([Image.open(f).convert("RGB") for _, f in batch])
            done.update(zip([p for p, _ in batch], x.astype(np.float32)))
            if i // 16 % 5 == 4 or i + 16 >= len(todo):
                save(name, done)
                print(name, min(i + 16, len(todo)), "of", len(todo), flush=True)


if __name__ == "__main__":
    main()
