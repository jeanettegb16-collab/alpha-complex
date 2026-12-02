"""
dataset_manager.py
==================
Dataset generators and CSV loader.
"""

import numpy as np
from pathlib import Path


class DatasetManager:
    """
    Generates synthetic datasets (deterministic seeds) and loads CSV files.
    All datasets are returned as (N, 2) numpy arrays of floats.
    """

    @staticmethod
    def circle_noise(n_circle=120, n_bg=15, seed=42):
        rng = np.random.default_rng(seed)
        theta = rng.uniform(0, 2 * np.pi, n_circle)
        circle = np.column_stack((np.cos(theta), np.sin(theta)))
        noise = rng.normal(scale=0.05, size=(n_circle, 2))
        bg = rng.uniform(-1.5, 1.5, (n_bg, 2))
        return np.vstack((circle + noise, bg))

    @staticmethod
    def two_clusters(n=60, separation=2.5, seed=43):
        rng = np.random.default_rng(seed)
        c1 = rng.normal(loc=[-separation / 2, 0], scale=0.3, size=(n, 2))
        c2 = rng.normal(loc=[separation / 2, 0], scale=0.3, size=(n, 2))
        return np.vstack((c1, c2))

    @staticmethod
    def two_circles(n_per=80, seed=44):
        rng = np.random.default_rng(seed)
        # circle 1 centered at (-1.2, 0), radius 0.8
        theta = rng.uniform(0, 2 * np.pi, n_per)
        c1 = np.column_stack((np.cos(theta), np.sin(theta))) * 0.8
        c1 += np.array([-1.2, 0])
        # circle 2 centered at (1.2, 0), radius 0.8
        c2 = np.column_stack((np.cos(theta), np.sin(theta))) * 0.8
        c2 += np.array([1.2, 0])
        noise1 = rng.normal(scale=0.04, size=(n_per, 2))
        noise2 = rng.normal(scale=0.04, size=(n_per, 2))
        return np.vstack((c1 + noise1, c2 + noise2))

    @staticmethod
    def random_cloud(n=200, seed=45):
        rng = np.random.default_rng(seed)
        return rng.uniform(-2.0, 2.0, (n, 2))

    @staticmethod
    def load_csv(path: str):
        """
        Load a CSV of shape (N, 2) or (N, >=2). Returns first two columns.
        Raises ValueError if format is bad.
        """
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"File not found: {path}")
        data = np.loadtxt(str(p), delimiter=",", skiprows=1)
        if data.ndim == 1:
            data = data.reshape(1, -1)
        if data.shape[1] < 2:
            raise ValueError("CSV must have at least 2 columns (x, y)")
        return data[:, :2].astype(float)

    @staticmethod
    def names():
        return ["circle_noise", "two_clusters", "two_circles", "random_cloud"]

    @classmethod
    def get(cls, name: str):
        """Return a dataset by its internal name."""
        if name == "circle_noise":
            return cls.circle_noise()
        elif name == "two_clusters":
            return cls.two_clusters()
        elif name == "two_circles":
            return cls.two_circles()
        elif name == "random_cloud":
            return cls.random_cloud()
        else:
            raise KeyError(f"Unknown dataset: {name}")
