#!/usr/bin/env python3
"""Minimal external RGB camera check (Orbbec Gemini 2 via pyorbbecsdk, read-only)."""

from __future__ import annotations

import json


def main() -> int:
    try:
        import pyorbbecsdk as ob  # type: ignore
    except ImportError as exc:
        print(json.dumps({"ok": False, "reason": f"pyorbbecsdk not installed: {exc}"}))
        return 1

    ctx = ob.Context()
    devs = ctx.query_devices()
    count = devs.get_count()
    if count <= 0:
        print(json.dumps({"ok": False, "device_count": 0}))
        return 1

    pipeline = ob.Pipeline()
    cfg = ob.Config()
    profiles = pipeline.get_stream_profile_list(ob.OBSensorType.COLOR_SENSOR)
    profile = profiles.get_default_video_stream_profile()
    cfg.enable_stream(profile)
    pipeline.start(cfg)
    try:
        for _ in range(30):
            frames = pipeline.wait_for_frames(1000)
            if frames and frames.get_color_frame():
                cf = frames.get_color_frame()
                print(
                    json.dumps(
                        {
                            "ok": True,
                            "device_count": count,
                            "width": cf.get_width(),
                            "height": cf.get_height(),
                            "format": str(cf.get_format()),
                        }
                    )
                )
                return 0
    finally:
        pipeline.stop()
    print(json.dumps({"ok": False, "reason": "no color frame received"}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
