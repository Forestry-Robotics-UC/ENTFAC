# ENTFAC v1 Known Issues

- Many recordings collected on 2024-05-03 and 2024-05-14 contain
  `1969-12-31` in their original filenames because the recorder clock was not
  initialized when naming files. Use `collection_date` and the normalized S3
  prefix; consult `original_name` only for provenance.
- The Gascola 2024-08-23 collection 02 recording is approximately 119 GiB and
  is intentionally preserved as one object. Consumers must download the whole
  bag.
- The only CMU Campus raw bag is unindexed and cannot pass `rosbag info`
  without an in-place repair. It is excluded from v1 because the source is the
  only copy and is never modified by this workflow.
- Three calibration input bags are also unindexed and are excluded from v1:
  the 2024-08-11 camera bag, the 2024-08-14 IMU-camera bag, and the processed
  IMU calibration bag. Their surrounding successful result artifacts remain
  included. The source bags are preserved unchanged; creating repaired
  derivatives can be considered in a future immutable release after a second
  copy and explicit approval are available.
- Some source collection directories contain only parameter YAML and no
  materialized ROS bag. Empty collections are omitted from v1.
- Temporary partial files, DVC pointers, processed outputs, FARO products,
  failed calibration runs, backups, and duplicate unversioned calibration
  copies are excluded from v1.
- Device identifiers and workstation paths in recorder parameter YAML are
  review candidates. Their publication requires explicit approval in the
  rights/privacy checklist.
- The object filename is not a reliable timestamp. Use ROS message/header time
  and the collection metadata appropriate to the analysis.
