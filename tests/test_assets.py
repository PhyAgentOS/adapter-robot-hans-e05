"""Asset integrity, URDF/MJCF/GLB structure, and MuJoCo load tests."""

from __future__ import annotations

import hashlib
import struct
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = REPO_ROOT / "assets"


class TestRobotAssets(unittest.TestCase):
    def test_sha256sums_manifest(self) -> None:
        manifest = ASSETS_DIR / "SHA256SUMS"
        self.assertTrue(manifest.is_file(), "assets/SHA256SUMS must exist")
        entries = 0
        for raw in manifest.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            expected_sha, rel_path = line.split(None, 1)
            target = ASSETS_DIR / rel_path
            self.assertTrue(target.is_file(), f"Missing asset listed in SHA256SUMS: {rel_path}")
            actual_sha = hashlib.sha256(target.read_bytes()).hexdigest()
            self.assertEqual(actual_sha, expected_sha, f"SHA-256 mismatch for {rel_path}")
            entries += 1
        self.assertGreaterEqual(entries, 12)

    def test_urdf_structure_and_meshes(self) -> None:
        urdf_path = ASSETS_DIR / "urdf" / "elfin5_l.urdf"
        self.assertTrue(urdf_path.is_file())
        root = ET.parse(urdf_path).getroot()
        revolute = [j.attrib["name"] for j in root.findall("joint") if j.attrib.get("type") == "revolute"]
        self.assertEqual(
            revolute,
            ["elfin_joint1", "elfin_joint2", "elfin_joint3", "elfin_joint4", "elfin_joint5", "elfin_joint6"],
        )
        meshes = root.findall(".//mesh")
        self.assertGreaterEqual(len(meshes), 7)
        for mesh in meshes:
            fname = mesh.attrib["filename"]
            resolved = (urdf_path.parent / fname).resolve()
            self.assertTrue(resolved.is_file(), f"URDF mesh missing: {fname}")

    def test_mjcf_structure_and_meshes(self) -> None:
        for xml_name in ("hans_e05_lpro.xml", "scene.xml"):
            xml_path = ASSETS_DIR / "mjcf" / xml_name
            self.assertTrue(xml_path.is_file())
            root = ET.parse(xml_path).getroot()
            joints = [j.attrib["name"] for j in root.findall(".//joint")]
            self.assertEqual(joints, ["joint1", "joint2", "joint3", "joint4", "joint5", "joint6"])
            actuators = root.findall(".//actuator/position")
            self.assertEqual(len(actuators), 6)
            for mesh in root.findall(".//asset/mesh"):
                rel = mesh.attrib["file"]
                self.assertTrue((xml_path.parent / rel).resolve().is_file(), f"MJCF mesh missing: {rel}")

    def test_glb_header_valid(self) -> None:
        glb_path = ASSETS_DIR / "glb" / "hans_e05_lpro.glb"
        self.assertTrue(glb_path.is_file())
        raw = glb_path.read_bytes()
        self.assertGreater(len(raw), 20)
        magic, version, total_len = struct.unpack("<4sII", raw[:12])
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(total_len, len(raw))

    def test_mujoco_load_and_step(self) -> None:
        try:
            import mujoco
        except ImportError:
            self.skipTest("mujoco optional extra not installed in this environment")
        for xml_name in ("hans_e05_lpro.xml", "scene.xml"):
            model = mujoco.MjModel.from_xml_path(str(ASSETS_DIR / "mjcf" / xml_name))
            self.assertEqual(model.nq, 6)
            self.assertEqual(model.nu, 6)
            data = mujoco.MjData(model)
            for _ in range(100):
                mujoco.mj_step(model, data)
            self.assertTrue(all(abs(float(v)) < 1e3 for v in data.qpos))


if __name__ == "__main__":
    unittest.main()
