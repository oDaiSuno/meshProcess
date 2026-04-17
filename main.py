import argparse
import sys
from pathlib import Path
from typing import Optional

import pymeshlab

SUPPORTED_SUFFIXES = {".ply", ".obj", ".stl", ".off", ".dae", ".3ds", ".x3d", ".wrl"}
MARCHING_CUBES_FILTER = "meshing_decimation_edge_collapse_for_marching_cube_meshes"
QUADRIC_FILTER = "meshing_decimation_quadric_edge_collapse"


def pick_input_file() -> Optional[Path]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception:
        return None

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    file_path = filedialog.askopenfilename(
        title="Select a mesh file",
        filetypes=[
            ("Mesh files", "*.ply *.obj *.stl *.off *.dae *.3ds *.x3d *.wrl"),
            ("All files", "*.*"),
        ],
    )
    root.destroy()

    return Path(file_path) if file_path else None


def build_output_path(input_path: Path) -> Path:
    return input_path.with_name(f"simp_{input_path.name}")


def iter_mesh_files(folder_path: Path) -> list[Path]:
    return sorted(
        path
        for path in folder_path.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        and not path.name.startswith("simp_")
    )


def target_vertices_for_file(
    input_path: Path,
    default_target_vertices: int,
    liver_target_vertices: int,
) -> int:
    if "liver" in input_path.stem.lower():
        return liver_target_vertices
    return default_target_vertices


def uses_target_as_stop_only(input_path: Path) -> bool:
    return "liver" in input_path.stem.lower()


def uses_quadric_fallback(input_path: Path) -> bool:
    return "liver" in input_path.stem.lower()


def is_not_marching_cubes_mesh_error(exc: pymeshlab.PyMeshLabException) -> bool:
    return "not a Marching Cube -generated mesh" in str(exc)


def apply_marching_cubes_simplification(
    ms: pymeshlab.MeshSet,
    target_vertices: int,
    max_iters: Optional[int],
) -> bool:
    prev_vertices = ms.current_mesh().vertex_number()
    if prev_vertices <= target_vertices:
        return True

    iteration = 0
    while True:
        iteration += 1
        if max_iters is not None and iteration > max_iters:
            return False

        try:
            ms.apply_filter(MARCHING_CUBES_FILTER)
        except pymeshlab.PyMeshLabException as exc:
            if is_not_marching_cubes_mesh_error(exc):
                print("Marching-cubes filter is not applicable to this mesh.")
                return False
            raise
        current_vertices = ms.current_mesh().vertex_number()
        print(f"Marching-cubes iteration {iteration}: {prev_vertices} -> {current_vertices}")

        if current_vertices <= target_vertices:
            return True

        if current_vertices >= prev_vertices:
            return False

        prev_vertices = current_vertices


def next_quadric_target_faces(
    current_faces: int,
    current_vertices: int,
    target_vertices: int,
) -> int:
    estimated_target_faces = int(current_faces * target_vertices / current_vertices)
    stepped_target_faces = current_faces - max(1, current_faces // 20)
    target_faces = min(estimated_target_faces, stepped_target_faces, current_faces - 1)
    return max(4, target_faces)


def apply_quadric_simplification_until_target(
    ms: pymeshlab.MeshSet,
    target_vertices: int,
) -> bool:
    prev_vertices = ms.current_mesh().vertex_number()
    if prev_vertices <= target_vertices:
        return True

    iteration = 0
    while True:
        current_faces = ms.current_mesh().face_number()
        target_faces = next_quadric_target_faces(
            current_faces=current_faces,
            current_vertices=prev_vertices,
            target_vertices=target_vertices,
        )
        if target_faces >= current_faces:
            return False

        iteration += 1
        ms.apply_filter(
            QUADRIC_FILTER,
            targetfacenum=target_faces,
            preservenormal=True,
            autoclean=True,
        )
        current_mesh = ms.current_mesh()
        current_vertices = current_mesh.vertex_number()
        current_faces_after = current_mesh.face_number()
        print(
            "Quadric fallback iteration "
            f"{iteration}: faces {current_faces} -> {current_faces_after}, "
            f"vertices {prev_vertices} -> {current_vertices}"
        )

        if current_vertices <= target_vertices:
            return True

        if current_vertices >= prev_vertices:
            return False

        prev_vertices = current_vertices


def simplify_until_target(
    input_path: Path,
    output_path: Path,
    target_vertices: int = 1000,
    max_iters: Optional[int] = 50,
    enable_quadric_fallback: bool = False,
) -> None:
    ms = pymeshlab.MeshSet()
    ms.load_new_mesh(str(input_path))

    prev_vertices = ms.current_mesh().vertex_number()
    print(f"Loaded: {input_path}")
    print(f"Initial vertices: {prev_vertices}")

    if prev_vertices <= target_vertices:
        ms.save_current_mesh(str(output_path))
        print(f"Already <= {target_vertices}, saved to: {output_path}")
        return

    reached_target = apply_marching_cubes_simplification(
        ms=ms,
        target_vertices=target_vertices,
        max_iters=max_iters,
    )
    if not reached_target and enable_quadric_fallback:
        print("Switching to quadric fallback.")
        reached_target = apply_quadric_simplification_until_target(
            ms=ms,
            target_vertices=target_vertices,
        )

    if not reached_target:
        raise RuntimeError(
            f"Failed to reduce mesh to <= {target_vertices} vertices with the configured filters."
        )

    ms.save_current_mesh(str(output_path))
    print(f"Done, saved to: {output_path}")


def process_folder(
    folder_path: Path,
    default_target_vertices: int,
    liver_target_vertices: int,
    max_iters: int,
) -> int:
    mesh_files = iter_mesh_files(folder_path)
    if not mesh_files:
        print(f"No supported mesh files found in: {folder_path}", file=sys.stderr)
        return 1

    success_count = 0
    failure_count = 0

    for input_path in mesh_files:
        output_path = build_output_path(input_path)
        target_vertices = target_vertices_for_file(
            input_path=input_path,
            default_target_vertices=default_target_vertices,
            liver_target_vertices=liver_target_vertices,
        )
        max_iters_for_file = None if uses_target_as_stop_only(input_path) else max_iters
        quadric_fallback_for_file = uses_quadric_fallback(input_path)
        print(f"\n=== Processing: {input_path.name} (target <= {target_vertices}) ===")
        try:
            simplify_until_target(
                input_path=input_path,
                output_path=output_path,
                target_vertices=target_vertices,
                max_iters=max_iters_for_file,
                enable_quadric_fallback=quadric_fallback_for_file,
            )
            success_count += 1
        except pymeshlab.PyMeshLabException as exc:
            failure_count += 1
            print(f"PyMeshLab error: {input_path.name}: {exc}", file=sys.stderr)
        except Exception as exc:
            failure_count += 1
            print(f"Error: {input_path.name}: {exc}", file=sys.stderr)

    print(
        f"\nFinished. Success: {success_count}, Failure: {failure_count}, Total: {len(mesh_files)}"
    )
    return 0 if failure_count == 0 else 4


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Simplify one mesh or all meshes in a folder with MeshLab's marching-cubes edge-collapse filter."
    )
    parser.add_argument("input", nargs="?", type=Path, help="Input mesh or folder path")
    parser.add_argument("-o", "--output", type=Path, help="Output mesh path")
    parser.add_argument(
        "-t",
        "--target-vertices",
        type=int,
        default=2000,
        help="Target max vertex count for single-file mode and non-liver files in folder mode",
    )
    parser.add_argument(
        "--liver-target-vertices",
        type=int,
        default=1000,
        help="Target max vertex count for files whose name contains 'liver' in folder mode",
    )
    parser.add_argument(
        "--max-iters", type=int, default=50, help="Maximum number of filter iterations"
    )
    args = parser.parse_args()

    input_path = args.input or pick_input_file()
    if input_path is None:
        print("No input mesh selected.", file=sys.stderr)
        return 1

    if not input_path.exists():
        print(f"Input path not found: {input_path}", file=sys.stderr)
        return 1

    if input_path.is_dir():
        if args.output is not None:
            print("--output is only supported when input is a file.", file=sys.stderr)
            return 1
        return process_folder(
            folder_path=input_path,
            default_target_vertices=args.target_vertices,
            liver_target_vertices=args.liver_target_vertices,
            max_iters=args.max_iters,
        )

    output_path = args.output or build_output_path(input_path)

    try:
        simplify_until_target(
            input_path=input_path,
            output_path=output_path,
            target_vertices=args.target_vertices,
            max_iters=args.max_iters,
            enable_quadric_fallback=uses_quadric_fallback(input_path),
        )
    except pymeshlab.PyMeshLabException as exc:
        print(f"PyMeshLab error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
