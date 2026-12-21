# ENTFAC AWS Open Data v1 Release Checklist

No public upload is authorized until every required item is checked and the
three matching values in `release-v1.yaml` are set to `true`.

## AWS account

- [ ] AWS confirmed the dedicated account is linked to program billing.
- [ ] The AWS-provided CloudFormation stack is deployed in `us-west-2`.
- [ ] Stack termination protection is enabled.
- [ ] The final bucket name is recorded in `release-v1.yaml`.

## Rights, privacy, and license

- [ ] The organization confirms it owns or controls the rights needed to
      publish every selected object under CC BY 4.0.
- [ ] Camera imagery has been reviewed and approved for public release.
- [ ] Precise GNSS/route information has been reviewed and approved.
- [ ] Collection notes and manifests contain no restricted personal data.
- [ ] Sensitive-data findings were resolved or explicitly accepted.
- [ ] Approver name, role, date, and evidence location are recorded below.

Approver:
Role:
Approval date:
Evidence/reference:

## Technical release

- [x] `inventory` completed with the expected collection/object counts.
- [x] `validate --bag-mode full` passed for every included ROS bag.
- [x] `topics.csv` was reviewed for unexpected topics.
- [x] `package-metadata --checksum` completed for every payload object.
- [x] Source sizes and SHA-256 values were independently spot-checked.
- [x] The tutorial notebook has no saved outputs.
- [x] Registry YAML validates against the current upstream schema.
- [ ] A dry-run upload command list was reviewed.

Technical approver:
Approval date:
Manifest SHA-256: `4315a7f92ee4dcfe3409057b8addb5fc598c4256a3224d2ede539ccc599fef9f`

Machine-verifiable evidence generated 2026-08-14:

- 806 unique payload objects total 1,670,218,127,717 bytes.
- All 704 included ROS bags passed full read-only ROS 1 inspection; `topics.csv`
  contains 12,396 rows and covers every included bag.
- All 806 manifest hashes are lowercase SHA-256 values and match the 806
  entries in `SHA256SUMS`; independent GNU `sha256sum` spot checks matched.
- Every manifest source still exists at its recorded size. The complete source
  tree remains at its baseline of 1,800 files and 2,062,468,114,845 bytes.
- The tutorial has five code cells, all with empty outputs and null execution
  counts. Nine release-utility tests and Python compilation passed.
- The draft Registry entry passed AWS's official schema and extension rules at
  upstream commit
  `3b9c2be8f750e765ce6fc20ce82de287cc72c492`.
- Upload-command review remains open until AWS supplies the final bucket name.

These checks do not constitute the named technical approval above and do not
set `gates.inventory_validated` to true.
