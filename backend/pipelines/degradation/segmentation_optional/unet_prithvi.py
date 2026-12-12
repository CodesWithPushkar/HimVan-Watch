"""Optional Phase 6 Stage 1b Deep Segmentation (PyTorch UNet + Prithvi-EO-2.0 config).

Note: Ships to production ONLY if geographic-tile holdout precision@K beats Stage 1 rules (§13, §21).
Never runs on the offline demo path.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class SegmentationConfig:
    architecture: str = "unet_resnet34"  # or "prithvi_eo_2_300m" via TerraTorch
    patch_size: int = 256
    in_channels: int = 8  # S2 pre/post NBR diff + S1 VH diff + slope + 6 bands
    dice_weight: float = 0.5
    focal_weight: float = 0.5
    split_by: str = "geographic_tile"


def evaluate_stage1b_vs_stage1(stage1_precision_at_k: float, stage1b_precision_at_k: float) -> dict[str, Any]:
    """Promotion gate: ship Stage 1b only if it beats Stage 1 on precision@K."""
    should_ship = stage1b_precision_at_k > stage1_precision_at_k
    return {
        "stage1_precision_at_k": round(stage1_precision_at_k, 4),
        "stage1b_precision_at_k": round(stage1b_precision_at_k, 4),
        "should_ship": should_ship,
        "decision": "SHIP" if should_ship else "HOLD_DOCUMENT_NOT_WORTH_SHIPPING",
    }


def compute_dice_focal_loss_np(pred_prob: np.ndarray, target: np.ndarray, gamma: float = 2.0) -> float:
    """Reference Dice + Focal loss evaluation metric for segmentation validation."""
    p = np.clip(pred_prob.astype(np.float64), 1e-6, 1.0 - 1e-6)
    y = target.astype(np.float64)
    inter = (p * y).sum()
    dice = 1.0 - (2.0 * inter + 1.0) / (p.sum() + y.sum() + 1.0)
    pt = np.where(y > 0.5, p, 1.0 - p)
    focal = float((-((1.0 - pt) ** gamma) * np.log(pt)).mean())
    return round(0.5 * dice + 0.5 * focal, 5)
