# ENTFAC v1 Technical Privacy Review

Review date: 2026-08-13

Scope: the 100 automated findings in
`build/release-v1/sensitive-data-findings.csv`, produced from text artifacts
selected by the v1 manifest. This review does not replace the institutional
rights and privacy approval required by `RELEASE_CHECKLIST.md`.

## Disposition

| Finding class | Count | Files | Technical assessment | Required decision |
| --- | ---: | ---: | --- | --- |
| Local filesystem paths | 60 | 20 | Stale ROS configuration references. They expose only the generic device-account names `uav_orin` and `ag-nano-orin`; no human name, credential, secret, or usable public path was found. | Accept as collection provenance, or publish derived/redacted parameter copies without modifying the sources. |
| Camera GUIDs | 40 | 20 | Repetitions of two persistent camera identifiers: `DEV_1AB22C00BFE0` and `DEV_1AB22C012B08`. They are hardware identifiers, not personal identifiers, but may identify institutional equipment. | The data owner must explicitly accept publication or require redacted derived copies. |
| Credential pattern | 0 | 0 | No credential assignment was detected by the configured scanner. | None for these findings. |

The 100 findings are therefore explained, but they are not automatically
approved. Keep `gates.rights_privacy_approved` false until a named authorized
approver records the decision in `RELEASE_CHECKLIST.md`.

## Review limits

- This automated review covers selected text files and ROS bag metadata; it
  does not inspect every camera frame or determine whether people, vehicle
  plates, private property, or other identifying imagery appears in the bags.
- Precise GNSS and route publication requires a separate data-owner review.
- CC BY 4.0 publication authority and any participant/site permissions require
  documentary confirmation by the University of Coimbra / ISR.
- If redaction is required, create release-derived copies outside `data/` and
  update the manifest mapping. Never edit the sole source dataset in place.

