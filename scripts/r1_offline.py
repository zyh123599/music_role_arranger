"""Utilities for running R1 without network access."""

from __future__ import annotations


def patch_mert_from_pretrained() -> None:
    """Patch R1's MERT loader to avoid Hugging Face downloads.

    R1 checkpoints contain the full MERT state_dict. The upstream model
    constructor calls `MERTModel.from_pretrained(model_config.mert_url)` before
    Lightning loads checkpoint weights. On an offline machine this fails while
    trying to fetch `m-a-p/MERT-v1-95M/config.json`.

    This patch creates a MERT model from the local config only. Lightning then
    loads the actual trained MERT weights from the R1 checkpoint.
    """

    from mert.configuration_MERT import MERTConfig
    from mert.modeling_MERT import MERTModel

    def _offline_from_pretrained(cls, pretrained_model_name_or_path=None, *args, **kwargs):
        config = kwargs.pop("config", None)
        if config is None:
            config = MERTConfig()
        return cls(config)

    MERTModel.from_pretrained = classmethod(_offline_from_pretrained)

