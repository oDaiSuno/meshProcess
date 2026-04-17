# 模型批量降采样说明

这个脚本用于批量处理一个文件夹中的 3D 模型，并自动生成降采样后的新文件。

它适合当前这类分割模型场景：

- `liver`：顶点数尽量降到 `1000` 以内
- 其他模型：顶点数尽量降到 `2000` 以内

处理完成后，原文件不会被覆盖，脚本会在同一目录下生成一个新文件，文件名会自动加上 `simp_` 前缀。

例如：

- `liver.obj` -> `simp_liver.obj`
- `portal.obj` -> `simp_portal.obj`

## 1. 需要准备什么

电脑里需要有 Python 环境，并安装好 `pymeshlab`。

如果还没有安装，可以在终端执行：

```bash
pip install pymeshlab
```

## 2. 如何运行

先进入脚本所在目录，再执行：

```bash
python main.py "模型所在文件夹"
```

例如，你当前这批数据的运行方式是：

```bash
python main.py "8th OBJ文件/Segmentation-models"
```

## 3. 脚本会做什么

脚本会自动扫描该文件夹中的常见模型文件，例如：

- `.obj`
- `.ply`
- `.stl`
- `.off`
- `.dae`
- `.3ds`
- `.x3d`
- `.wrl`

并跳过已经处理过的文件，也就是文件名以 `simp_` 开头的模型。

## 4. 数据文件夹结构示例

假设你的数据目录是这样的：

```text
meshProcess/
├── main.py
├── README.md
└── 8th OBJ文件/
    └── Segmentation-models/
        ├── galbladder.obj
        ├── galbladder.mtl
        ├── liver.obj
        ├── liver.mtl
        ├── portal.obj
        ├── portal.mtl
        ├── sus hepatic.obj
        └── sus hepatic.mtl
```

那么你应该把 `Segmentation-models` 这个文件夹作为输入目录来运行：

```bash
python main.py "8th OBJ文件/Segmentation-models"
```

处理完成后，目录通常会变成这样：

```text
meshProcess/
├── main.py
├── README.md
└── 8th OBJ文件/
    └── Segmentation-models/
        ├── galbladder.obj
        ├── galbladder.mtl
        ├── liver.obj
        ├── liver.mtl
        ├── portal.obj
        ├── portal.mtl
        ├── sus hepatic.obj
        ├── sus hepatic.mtl
        ├── simp_galbladder.obj
        ├── simp_galbladder.obj.mtl
        ├── simp_liver.obj
        ├── simp_portal.obj
        ├── simp_portal.obj.mtl
        ├── simp_sus hepatic.obj
        └── simp_sus hepatic.obj.mtl
```

## 5. 降采样规则

### 普通模型

普通模型默认使用 MeshLab 的：

`Simplification: Edge Collapse for Marching Cube meshes`

如果模型满足这一算法的适用条件，通常会很快降到目标范围内。

### liver 模型

`liver` 会被更严格地处理，目标是顶点数不超过 `1000`。

处理逻辑分两步：

1. 先尝试使用：
   `Simplification: Edge Collapse for Marching Cube meshes`
2. 如果该模型不适合这个算法，或者处理后还没有达到目标，就自动切换到：
   `Simplification: Quadric Edge Collapse Decimation`

这意味着即使 `liver` 不是 Marching Cubes 生成的模型，脚本也会自动改用备用方案继续处理。

## 6. 运行成功时会看到什么

下面是一次实际成功运行的结果：

```text
=== Processing: galbladder.obj (target <= 2000) ===
Loaded: 8th OBJ文件/Segmentation-models/galbladder.obj
Initial vertices: 16108
Marching-cubes iteration 1: 16108 -> 423
Done, saved to: 8th OBJ文件/Segmentation-models/simp_galbladder.obj

=== Processing: liver.obj (target <= 1000) ===
Loaded: 8th OBJ文件/Segmentation-models/liver.obj
Initial vertices: 1004
Marching-cubes filter is not applicable to this mesh.
Switching to quadric fallback.
Quadric fallback iteration 1: faces 2000 -> 1900, vertices 1004 -> 954
Done, saved to: 8th OBJ文件/Segmentation-models/simp_liver.obj

=== Processing: portal.obj (target <= 2000) ===
Loaded: 8th OBJ文件/Segmentation-models/portal.obj
Initial vertices: 39594
Marching-cubes iteration 1: 39594 -> 119
Done, saved to: 8th OBJ文件/Segmentation-models/simp_portal.obj

=== Processing: sus hepatic.obj (target <= 2000) ===
Loaded: 8th OBJ文件/Segmentation-models/sus hepatic.obj
Initial vertices: 70856
Marching-cubes iteration 1: 70856 -> 191
Done, saved to: 8th OBJ文件/Segmentation-models/simp_sus hepatic.obj

Finished. Success: 4, Failure: 0, Total: 4
```

## 7. 如何判断是否处理成功

看到以下内容时，通常说明处理成功：

- 出现 `Done, saved to: ...`
- 最后出现 `Finished. Success: 4, Failure: 0, Total: 4`

如果某个模型处理失败，终端会显示错误信息，并在最后统计到 `Failure` 数量中。

## 8. 输出文件在哪里

输出文件和原模型在同一个目录中。

例如原文件在：

`8th OBJ文件/Segmentation-models/liver.obj`

那么输出文件就在：

`8th OBJ文件/Segmentation-models/simp_liver.obj`

## 9. 注意事项

- 原始模型文件不会被覆盖
- 已经生成过的 `simp_` 文件不会重复处理
- `liver` 的目标比其他模型更严格
- 如果模型本身不适合 Marching Cubes 专用算法，脚本会自动尝试备用算法
