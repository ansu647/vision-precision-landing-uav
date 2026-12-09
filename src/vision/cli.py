"""Command-line interface for offline ArUco detection, pose estimation, video, and evaluation."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import cv2

from src.vision.calibration import SUPPORTED_DICTIONARIES, load_calibration_json
from src.vision.evaluate import run_evaluation
from src.vision.pipeline import analyze_image_file
from src.vision.synthetic_generator import generate_marker_image, generate_sample_suite
from src.vision.video_processor import process_video_file
from src.vision.visualizer import create_side_by_side


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.vision.cli",
        description=(
            "Vision-Based Precision Landing System for Quadrotor UAVs (Offline ArUco Prototype)"
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # analyze-image
    p_img = sub.add_parser("analyze-image", help="Analyze a single still image.")
    p_img.add_argument("--image", type=Path, required=True, help="Path to input image.")
    p_img.add_argument(
        "--dict",
        dest="dictionary_name",
        default="DICT_4X4_50",
        choices=sorted(SUPPORTED_DICTIONARIES),
    )
    p_img.add_argument(
        "--id", dest="target_id", type=int, default=0, help="Target marker ID (-1 for any)."
    )
    p_img.add_argument(
        "--calibration", type=Path, default=None, help="Path to camera calibration JSON."
    )
    p_img.add_argument(
        "--marker-size", type=float, default=None, help="Physical marker side length (m)."
    )
    p_img.add_argument(
        "--out", type=Path, default=None, help="Optional path to save side-by-side image."
    )
    p_img.add_argument(
        "--json-out", type=Path, default=None, help="Optional path to save JSON result."
    )

    # process-video
    p_vid = sub.add_parser(
        "process-video", help="Process an offline recorded video and save CSV/JSON."
    )
    p_vid.add_argument("--video", type=Path, required=True, help="Path to recorded video file.")
    p_vid.add_argument(
        "--out-dir", type=Path, default=Path("outputs/video"), help="Output directory."
    )
    p_vid.add_argument(
        "--dict",
        dest="dictionary_name",
        default="DICT_4X4_50",
        choices=sorted(SUPPORTED_DICTIONARIES),
    )
    p_vid.add_argument(
        "--id", dest="target_id", type=int, default=0, help="Target marker ID (-1 for any)."
    )
    p_vid.add_argument(
        "--calibration", type=Path, default=None, help="Path to camera calibration JSON."
    )
    p_vid.add_argument(
        "--marker-size", type=float, default=None, help="Physical marker side length (m)."
    )
    p_vid.add_argument("--stride", type=int, default=1, help="Process every Nth frame.")
    p_vid.add_argument("--no-video", action="store_true", help="Skip writing annotated MP4 video.")

    # generate-marker
    p_gen = sub.add_parser("generate-marker", help="Generate a printable ArUco marker image.")
    p_gen.add_argument(
        "--dict",
        dest="dictionary_name",
        default="DICT_4X4_50",
        choices=sorted(SUPPORTED_DICTIONARIES),
    )
    p_gen.add_argument("--id", dest="marker_id", type=int, default=0)
    p_gen.add_argument("--size-px", type=int, default=400)
    p_gen.add_argument("--out", type=Path, default=Path("outputs/marker.png"))

    # generate-samples
    p_samp = sub.add_parser(
        "generate-samples", help="Generate synthetic test images and approach video."
    )
    p_samp.add_argument("--out-dir", type=Path, default=Path("data/samples"))

    # evaluate
    p_eval = sub.add_parser(
        "evaluate", help="Run repeatable evaluation against synthetic test set."
    )
    p_eval.add_argument("--samples-dir", type=Path, default=Path("data/samples"))
    p_eval.add_argument("--report-out", type=Path, default=Path("outputs/eval_report.json"))

    return parser


def _load_calibration_or_exit(path: Path | None) -> Any:
    if path is None:
        return None
    if not path.exists():
        print(f"Error: Calibration file not found: {path}", file=sys.stderr)
        raise SystemExit(2)
    try:
        return load_calibration_json(path)
    except Exception as exc:
        print(f"Error: Invalid calibration JSON '{path}': {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "analyze-image":
        cal = _load_calibration_or_exit(args.calibration)
        target_id = None if args.target_id < 0 else args.target_id
        result, orig, annotated = analyze_image_file(
            args.image,
            dictionary_name=args.dictionary_name,
            target_marker_id=target_id,
            calibration=cal,
            marker_size_m=args.marker_size,
        )
        if args.out and orig is not None and annotated is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(args.out), create_side_by_side(orig, annotated)):
                print(f"Error: Failed to write output image: {args.out}", file=sys.stderr)
                return 1
        if args.json_out:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(result.model_dump_json(indent=2))
        return 0

    if args.command == "process-video":
        cal = _load_calibration_or_exit(args.calibration)
        target_id = None if args.target_id < 0 else args.target_id
        try:
            summary = process_video_file(
                video_path=args.video,
                output_dir=args.out_dir,
                dictionary_name=args.dictionary_name,
                target_marker_id=target_id,
                calibration=cal,
                marker_size_m=args.marker_size,
                frame_stride=args.stride,
                save_annotated_video=not args.no_video,
            )
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        compact = summary.model_dump(exclude={"frames"})
        print(json.dumps(compact, indent=2))
        return 0

    if args.command == "generate-marker":
        if args.marker_id < 0 or args.size_px < 20:
            print("Error: marker_id must be >= 0 and size_px >= 20.", file=sys.stderr)
            return 2
        img = generate_marker_image(args.dictionary_name, args.marker_id, args.size_px)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(args.out), img):
            print(f"Error: Failed to write marker image: {args.out}", file=sys.stderr)
            return 1
        print(f"Saved marker image to {args.out}")
        return 0

    if args.command == "generate-samples":
        manifest = generate_sample_suite(args.out_dir)
        print(f"Generated {len(manifest['samples'])} synthetic samples + video in {args.out_dir}")
        return 0

    if args.command == "evaluate":
        report = run_evaluation(args.samples_dir, args.report_out)
        print(json.dumps(report, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
