#!/usr/bin/env python3
"""Offline MuJoCo all-6-joint min -> max -> zero sweep with optional H.264 MP4 rendering."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path

import mujoco
import numpy as np

DEFAULT_SCENE = Path(__file__).resolve().parents[3] / "assets" / "mjcf" / "scene.xml"
JOINT_NAMES = ["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"]


def _overlay_text(frame_rgb: np.ndarray, title: str, subtitle: str, q_rad: np.ndarray) -> np.ndarray:
    q_deg = [round(math.degrees(float(x)), 1) for x in q_rad]
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore

        img = Image.fromarray(frame_rgb).convert("RGBA")
        w, _ = img.size
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.rectangle([(0, 0), (w, 84)], fill=(18, 22, 30, 200))
        font_lg = font_sm = None
        for cand in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ):
            if Path(cand).is_file():
                font_lg = ImageFont.truetype(cand, 22)
                font_sm = ImageFont.truetype(cand, 17)
                break
        if font_lg is None:
            font_lg = font_sm = ImageFont.load_default()
        draw.text((16, 12), title, fill=(90, 235, 165, 255), font=font_lg)
        draw.text((16, 48), f"{subtitle}  |  q_deg={q_deg}", fill=(235, 240, 245, 255), font=font_sm)
        return np.asarray(Image.alpha_composite(img, overlay).convert("RGB"))
    except Exception:
        return frame_rgb


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    parser.add_argument("--mode", choices=["safe", "full"], default="full")
    parser.add_argument("--output-jsonl", type=Path, default=None)
    parser.add_argument("--video", type=Path, default=None)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()

    model = mujoco.MjModel.from_xml_path(str(args.scene))
    data = mujoco.MjData(model)
    assert model.nq == 6 and model.nu == 6

    scale = 0.25 if args.mode == "safe" else 0.95
    segments: list[tuple[int, str, np.ndarray]] = []
    for idx in range(6):
        lo = float(model.jnt_range[idx, 0]) * scale
        hi = float(model.jnt_range[idx, 1]) * scale
        q_min = np.zeros(6)
        q_min[idx] = lo
        q_max = np.zeros(6)
        q_max[idx] = hi
        segments.extend([
            (idx + 1, "min", q_min),
            (idx + 1, "max", q_max),
            (idx + 1, "zero", np.zeros(6)),
        ])

    renderer = None
    ff = None
    if args.video is not None:
        args.video.parent.mkdir(parents=True, exist_ok=True)
        model.vis.global_.offwidth = max(int(model.vis.global_.offwidth), args.width)
        model.vis.global_.offheight = max(int(model.vis.global_.offheight), args.height)
        renderer = mujoco.Renderer(model, height=args.height, width=args.width)
        ff = subprocess.Popen(
            [
                "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
                "-pix_fmt", "rgb24", "-s", f"{args.width}x{args.height}",
                "-r", str(args.fps), "-i", "-",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
                "-movflags", "+faststart", str(args.video),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    records: list[dict] = []
    cur_ctrl = np.zeros(6)
    steps_per_frame = max(1, int(round(1.0 / (args.fps * model.opt.timestep))))
    ramp_frames = 24
    hold_frames = 6  # ~1.0s per segment -> 18 segments = 18.0s total
    total_frames = 0

    try:
        for seg_idx, (joint_num, phase, target) in enumerate(segments, start=1):
            start_ctrl = cur_ctrl.copy()
            for f in range(ramp_frames + hold_frames):
                if f < ramp_frames:
                    alpha = (f + 1) / ramp_frames
                    s = 0.5 * (1.0 - math.cos(math.pi * alpha))
                    cur_ctrl = start_ctrl + s * (target - start_ctrl)
                else:
                    cur_ctrl = target.copy()
                data.ctrl[:] = cur_ctrl
                for _ in range(steps_per_frame):
                    mujoco.mj_step(model, data)
                if renderer is not None and ff is not None and ff.stdin is not None:
                    renderer.update_scene(data, camera="overview")
                    rgb = renderer.render()
                    rgb = _overlay_text(
                        rgb,
                        f"Han's Robot E05-L Pro | MuJoCo {mujoco.__version__} ({args.mode} all-joint sweep)",
                        f"Step {seg_idx:02d}/18: {JOINT_NAMES[joint_num - 1]} -> {phase}",
                        data.qpos[:6],
                    )
                    ff.stdin.write(rgb.tobytes())
                    total_frames += 1

            qpos = [float(x) for x in data.qpos[:6]]
            assert all(math.isfinite(x) for x in qpos), "NaN/Inf in qpos"
            err_rad = abs(qpos[joint_num - 1] - float(target[joint_num - 1]))
            records.append(
                {
                    "step": seg_idx,
                    "joint": JOINT_NAMES[joint_num - 1],
                    "phase": phase,
                    "target_rad": round(float(target[joint_num - 1]), 4),
                    "achieved_rad": round(qpos[joint_num - 1], 4),
                    "abs_err_rad": round(err_rad, 4),
                    "qpos_rad": [round(x, 4) for x in qpos],
                }
            )
    finally:
        if renderer is not None:
            renderer.close()
        if ff is not None:
            if ff.stdin is not None:
                ff.stdin.close()
            err_txt = ff.stderr.read().decode("utf-8", errors="replace") if ff.stderr else ""
            rc = ff.wait()
            if rc != 0:
                raise RuntimeError(f"ffmpeg failed rc={rc}: {err_txt[-400:]}")

    if args.output_jsonl is not None:
        args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
        args.output_jsonl.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
            encoding="utf-8",
        )

    print(
        json.dumps(
            {
                "ok": True,
                "mode": args.mode,
                "mujoco_version": mujoco.__version__,
                "segments_completed": len(records),
                "total_frames": total_frames,
                "video": str(args.video) if args.video else None,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
