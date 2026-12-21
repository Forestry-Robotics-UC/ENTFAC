# ENTFAC Dataset

**E**xploratory **N**aviga**T**ion in **F**orest for **A**utonomous **C**ontrol

ENTFAC is a multi-sensor dataset for robotic perception in forest environments, recorded in
2024 in Pittsburgh, PA, USA, with a handheld, stabilized sensor payload. Its four benchmark
sequences cover about 3.8 km of loop-closure trajectories, 78 minutes of recording and more
than 600 GB of data, from open parkland to dense woodland with frequent GNSS degradation.
It combines LiDAR, stereo RGB cameras, a multispectral camera, an IMU and RTK GNSS, with
calibration files for all sensors and partial FARO Focus terrestrial laser scans as mapping
ground truth.

Paper: [ENTFAC: A Comprehensive Multi-sensor Dataset for Perception Systems in Forest Environments](https://doi.org/10.1007/978-3-032-15812-3_4)

<p align="center">
  <img src="images/sample_images.png" width="100%" alt="RGB and multispectral sample images from the four sequences">
  <br>
  <em>RGB and multispectral samples, top to bottom: Flagstaff Hill, Gascola, Frick Park Route 1,
  Frick Park Route 2.</em>
</p>

## Sensor Payload

<p align="center">
  <img src="images/sensor_payload.png" width="420" alt="CAD model of the sensor payload and the payload on a handheld stabilizer">
  <br>
  <em>Top: CAD model of the payload. Bottom: the payload on a handheld stabilizer.</em>
</p>

| Sensor | Model | Field of view | Resolution | Rate |
|---|---|---|---|---|
| LiDAR | Velodyne VLP-32C | 360° H, 40° V | 32 channels | 10 Hz |
| RGB cameras (stereo pair) | Allied Vision Technologies 2K | 60° H, 40° V | 2048 x 1088 | 10 Hz |
| Multispectral camera (incl. NIR) | MAPIR Survey3 | 87° H, 40° V | 1280 x 720 | 30 Hz |
| IMU (with magnetometer) | VectorNav VN-200 | – | – | 200 Hz |
| GNSS (RTK via NTRIP) | Emlid Reach M2 | – | – | 1 Hz |
| Terrestrial laser scanner (ground truth) | FARO Focus 3D | 360° H, 300° V | ±2 mm at 25 m | static scans |

- **Synchronization:** hardware triggers from a Teensy microcontroller, combined with GNSS
  pulse-per-second (PPS).
- **Onboard computer:** NVIDIA Jetson Orin Nano with a 2 TB SSD, running ROS 1 Noetic.
- **Multispectral images:** only the manufacturer's radiometric calibration is applied. Raw
  images are included so you can apply your own.

## Sequences

<p align="center">
  <img src="images/routes.png" width="100%" alt="Collection routes at Flagstaff Hill, Gascola and Frick Park">
  <br>
  <em>Collection routes, ordered by terrain complexity and vegetation density. Blue: full
  payload trajectory (loop closure). Red: FARO Focus ground-truth segment. Imagery: Google
  Earth.</em>
</p>

The four benchmark sequences, ordered from easiest to hardest by terrain and vegetation density:

| Sequence | Folder (kDrive link) | Coordinates | Path (km) | Elevation (m) | FARO GT path (m) | Size (GB) | Duration (s) | RTK FIX (%) |
|---|---|---|---|---|---|---|---|---|
| Flagstaff Hill Park | [`site_FlagstaffHill/2024_08_29/collect_01_paper`][seq-flagstaff] | 40.44118° N, 79.94731° W | 0.91 | 25 | 75 | 115 | 891 | 96.7 |
| Gascola | [`site_Gascola/2024_08_23/collect_04_paper`][seq-gascola] | 40.45693° N, 79.79013° W | 0.81 | 2 | 95 | 123 | 951 | 100 |
| Frick Park Route 1 | [`site_FrickPark/path_1/2024_08_27/collect_01_paper`][seq-frick1] | 40.43047° N, 79.90304° W | 1.01 | 30 | 52 | 155 | 1188 | 70.1 |
| Frick Park Route 2 | [`site_FrickPark/path_2/2024_08_27/collect_01_paper`][seq-frick2] | 40.43055° N, 79.90305° W | 1.10 | 50 | 52 | 215 | 1654 | 46.7 |

[seq-flagstaff]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/1296
[seq-gascola]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/801
[seq-frick1]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/947
[seq-frick2]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/1417

The `_paper` suffix marks the collect used in the paper. Size and duration refer to the full
recording. The Gascola sequence is complete in the download; the raw bags of the other three
are still being uploaded (currently 44 of 56 for Flagstaff Hill, 53 of 74 for Frick Park
Route 1 and 25 of 103 for Frick Park Route 2).

- **Flagstaff Hill Park** (in Schenley Park): open lawn, scattered trees, partial canopy.
- **Gascola:** semi-wooded hillside with mixed hardwoods (oak, maple, tulip tree) and little
  canopy interference.
- **Frick Park Route 1:** narrow trail, dense multi-layered canopy, uneven terrain.
- **Frick Park Route 2:** wider path and less canopy, but rough terrain and the weakest GNSS.

**RTK FIX (%)** is the share of `NavSatFix` messages with a standard `FIX`. The remaining
messages are `GBAS_FIX`. No sequence lost GNSS entirely.

<p align="center">
  <img src="images/sensor_view_frick_route2.png" width="100%" alt="LiDAR point cloud with multispectral and stereo RGB images in Frick Park Route 2">
  <br>
  <em>Synchronized LiDAR, multispectral (MAPIR) and stereo RGB (AVT) data in Frick Park Route 2.</em>
</p>

### Additional Recordings

The download also contains sessions recorded with the same payload that the paper does not
describe:

- [Frick Park][site-frick]: 2024-05-14 collect_01 (91 GB) and collect_02 (383 GB)
- [Gascola][site-gascola]: 2024-08-23 collect_02 (128 GB, single bag) and collect_03 (120 GB)
- [CIC][site-cic]: 2024-07-17 collect_01 (21 GB)

[site-frick]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/205
[site-gascola]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/167
[site-cic]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/183

## Data Layout

The [kDrive download](#download) is organized by site and date:

```
data/
├── calibration_files/2024_08/        # sensor calibration (see below)
├── dataset_collection_protocol/
│   ├── gpx_kml_paths/                # GPX and Google Earth KML route files per site
│   ├── rtk_quality/                  # per-sequence GNSS fix and covariance logs (CSV)
│   ├── CADs/                         # payload URDF and meshes
│   └── Dataset collection.ods        # collection log
└── site_<Name>/[path_<N>/]<YYYY_MM_DD>/
    ├── collect_<NN>[_paper]/         # _paper: the collect used in the paper
    │   ├── raw/                      # raw rosbags (orin_data_*.bag, split into ~16 s files)
    │   │                             # and parameters_orin_data.yaml (ROS parameters at record time)
    │   └── processed/                # processed rosbags, where available
    └── Faro/                         # FARO Focus scans, unstitched (Gascola: FARO_gascola/, Farogascola/)
```

Quick links: [calibration files][dl-calib], [route files (GPX/KML)][dl-routes],
[RTK quality logs][dl-rtk], [collection protocol][dl-protocol].

[dl-calib]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/160
[dl-routes]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/976
[dl-rtk]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/899
[dl-protocol]: https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411/files/150

- **Raw** bags keep the unmodified sensor output.
- **Processed** bags add camera post-processing: feature-based digital stabilization,
  histogram equalization and adaptive brightness normalization. Original timestamps and
  calibration are preserved.

## Calibration

`calibration_files/2024_08/` in the download contains:

- **Cameras and camera-IMU:** intrinsics, extrinsics and time offsets from
  [Kalibr](https://github.com/ethz-asl/kalibr), plus the AprilGrid target (`apriltag.yaml`).
- **IMU noise model:** bias instability, velocity random walk and angle random walk from an
  Allan deviation analysis.
- **LiDAR-IMU extrinsics:** from
  [LiDAR_IMU_Init](https://github.com/hku-mars/LiDAR_IMU_Init) and
  [GRIL-Calib](https://github.com/Taeyoung96/GRIL-Calib), both targetless.
- **Stereo calibration:** ROS format (`stereocalibration_cameras.txt`), plus a script to
  compute the stereo baseline (`compute_baseline.py`).

## Ground Truth

- **Mapping:** partial FARO Focus 3D scans over 70-100 m of each sequence (about 15% of the
  route). They are provided as individual, unstitched scans.
- **Global position:** RTK GNSS (`sensor_msgs/NavSatFix` with covariance) for the whole
  sequence.

<p align="center">
  <img src="images/faro_frick_segmented.png" width="100%" alt="Segmented FARO Focus scan of a Frick Park trail">
  <br>
  <em>Segmented scene of Frick Park from the FARO Focus 3D scanner.</em>
</p>

## SLAM Benchmark

Absolute pose error (APE) in meters, computed with [evo](https://github.com/MichaelGrupp/evo):

| Method | Flagstaff Hill Max | Flagstaff Hill RMSE | Flagstaff Hill Std | Frick Park R1 Max | Frick Park R1 RMSE | Frick Park R1 Std |
|---|---|---|---|---|---|---|
| LIO-SAM | 6.08 | **2.21** | 1.26 | 9.32 | 4.24 | 1.65 |
| Point-LIO | 6.63 | 3.43 | 1.24 | 5.34 | **2.52** | 0.98 |
| VINS-Mono | 17.63 | 6.01 | 2.82 | 13.69 | 5.93 | 2.84 |

<p align="center">
  <img src="images/pointlio_flagstaff.png" width="49%" alt="Point-LIO point cloud map of Flagstaff Hill">
  <img src="images/pointlio_frick_route1.png" width="49%" alt="Point-LIO point cloud map of Frick Park Route 1">
  <br>
  <em>Point-LIO maps of Flagstaff Hill (left) and Frick Park Route 1 (right), colored by LiDAR
  intensity. Cyan: estimated payload trajectory.</em>
</p>

The SLAM maps from the paper are not included in the release.

## Download

Download the dataset from
[kDrive](https://kdrive.infomaniak.com/app/share/4167329/9bd21aa8-7f0e-4d90-92c5-021a41edc411).

## License

The ENTFAC dataset is licensed under the
[Creative Commons Attribution-ShareAlike 4.0 International License (CC BY-SA 4.0)](https://creativecommons.org/licenses/by-sa/4.0/).

You may use, share and adapt the data, including for commercial purposes, as long as you:

- **Give credit:** cite the paper (see [Citation](#citation)) and indicate if changes were made.
- **Share alike:** release any adapted or derived version of the dataset under the same
  CC BY-SA 4.0 license.

## Citation

If you use ENTFAC, please cite:

```bibtex
@incollection{andrada2026entfac,
  title     = {{ENTFAC}: A Comprehensive Multi-sensor Dataset for Perception Systems in Forest Environments},
  author    = {Andrada, M. Eduarda and Cristóvão, Mário P. and Yandun, Francisco and Kantor, George and Peixoto, Paulo and Portugal, David},
  booktitle = {Recent Advances in Robotic Perception for Forestry},
  series    = {Studies in Computational Intelligence},
  publisher = {Springer Nature Switzerland},
  address   = {Cham},
  year      = {2026},
  pages     = {93--112},
  doi       = {10.1007/978-3-032-15812-3_4},
  isbn      = {978-3-032-15812-3}
}
```

## Acknowledgements

This work was supported by the Fundação para a Ciência e a Tecnologia (FCT) under the
Affiliated Ph.D. CMU Portugal Programme (PRT/BD/152194/2021, PRT/BD/154878/2023) and the
Scientific Employment Stimulus 5th Edition (2022.05726.CEECIND), by Carnegie Mellon
University, and by the Richard King Mellon Foundation (project "Aerial Mapping of Tree of
Heaven using RGB and Lidar Sensors"). Thanks to Jordan Petzold (CMU) for designing the sensor
payload.

## Contact

Open an issue in this repository or contact M. Eduarda Andrada (duda.andrada@isr.uc.pt).
