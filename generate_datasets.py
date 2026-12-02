#!/usr/bin/env python3
"""Generate synthetic demo datasets and save them as CSV."""

import numpy as np
from pathlib import Path
from gui.dataset_manager import DatasetManager


def main():
    out_dir = Path("datasets")
    out_dir.mkdir(exist_ok=True)

    datasets = {
        "circle_noise": DatasetManager.circle_noise(),
        "two_clusters": DatasetManager.two_clusters(),
        "two_circles": DatasetManager.two_circles(),
        "random_cloud": DatasetManager.random_cloud(),
    }

    for name, data in datasets.items():
        path = out_dir / f"{name}.csv"
        header = "x,y"
        np.savetxt(str(path), data, delimiter=",", header=header, comments="")
        print(f"Saved {path}  ({len(data)} points)")


if __name__ == "__main__":
    main()
