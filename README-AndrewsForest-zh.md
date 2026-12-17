# Andrews Forest 实验运行说明

## 1. 克隆代码

```bash
git clone --branch revise-fxy --single-branch https://github.com/lreis2415/SEIMS.git SEIMS_andrews
cd SEIMS_andrews
```

后续命令均在 `SEIMS_andrews` 仓库根目录执行。

## 2. 输入数据

数据位于 `data/AndrewsForest/data_prepare/`：

- `spatial/`：DEM、土地利用、土壤类型、出口和站点分区。
- `climate/`：气象和降水站点及 CSV 数据。
- `observed/`：1994、2007 年流量观测及站点信息。
- `lookup/`：土壤和土地利用参数表。

## 3. 创建 Python 环境

确认终端可以使用 `conda`，在仓库根目录运行：

```bash
conda env create -f seims/pyseims_env.yml
conda activate pyseims
python -c "import numpy, osgeo, pymongo, pygeoc, pandas, scipy, matplotlib, shapely, networkx; print('基本依赖导入成功')"
python -m pip check
```

如果环境名已存在，可以更换名称。`pip check` 如果报告冲突，需先解决依赖问题。

## 4. 编译程序

安装好编译依赖后，在仓库根目录执行：

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build build --parallel 4
cmake --install build
```

安装后的程序位于 `build/bin/`，应包括 `seims_omp`、`grid_layering`、`mask_rasterio`、`iuh` 和 TauDEM 程序。如果 CMake 找不到依赖，或 macOS 默认编译器不支持 OpenMP，需要根据本机安装位置指定编译器和依赖路径。上述命令尚未在所有平台验证。

## 5. 启动 MongoDB 并运行预处理

启动本机 MongoDB 服务，确认可以连接 `127.0.0.1:27017`。本机已有 MongoDB 时无需重复安装。请使用空的 `andrews_model` 和 `andrews_climate` 数据库；若修改端口，需要同步修改预处理、运行和后处理 INI。

配置文件为 `data/AndrewsForest/model_configs/preprocess.ini`，河道划分阈值 `AccThreshold` 为 `150`。运行：

```bash
python seims/preprocess/main.py -ini data/AndrewsForest/model_configs/preprocess.ini
```

程序调用 TauDEM、grid_layering 等工具，将空间和模型数据保存到 MongoDB 的 `andrews_model`，将气象及观测数据保存到 `andrews_climate`。中间文件位于 `data/AndrewsForest/workspace_preprocess/`。完成时会显示 `SEIMS preprocess done`，仍需检查运行日志。

## 6. 运行模型

模型配置位于 `data/AndrewsForest/andrews_model/`。例如 `P_D8_1994/` 中包含 `file.in`（模拟时段）、`file.out`（输出项）、`param.cali`（参数）和 `config.fig`（绘图配置）。

运行 D8、1994 年组合：

```bash
python seims/run_seims.py -ini data/AndrewsForest/model_configs/run/P_D8_D8_1994.ini
```

运行其他组合时替换配置文件名，例如：

```bash
python seims/run_seims.py -ini data/AndrewsForest/model_configs/run/P_DINF_DINF_1994.ini
python seims/run_seims.py -ini data/AndrewsForest/model_configs/run/P_MFDMD_MFDMD_2007.ini
```

文件名格式为 `参数组_流向算法_年份.ini`。参数组包括 `P_D8`、`P_DINF`、`P_MFDMD`；流向算法包括 `D8`、`DINF`、`MFDMD`；年份为 `1994` 或 `2007`。仓库提供 18 个组合的配置。

输出位于 `data/AndrewsForest/andrews_model/参数组_年份/OUTPUT_算法_UPDOWN-任务名--/`。其中 `Q.txt` 是模拟流量，日志也在该目录。例如：

```text
data/AndrewsForest/andrews_model/P_D8_1994/OUTPUT_D8_UPDOWN-P_D8_D8_1994--/
```

## 7. 后处理

运行与模拟对应的后处理配置，例如：

```bash
python seims/postprocess/main.py -ini data/AndrewsForest/model_configs/postprocess/P_D8_D8_1994.ini
```

其他组合替换为对应的 INI 文件名。图和 `Q_statistics.json` 等结果保存在对应的 `OUTPUT_...` 文件夹中。

目前已使用本机已有环境和编译程序，从空数据库完成预处理，并验证 D8、1994 年模拟及后处理。其他电脑从头安装和全部组合仍需验证。预处理日志可能提示找不到 `storm/param.cali`，请结合后续运行结果检查。
