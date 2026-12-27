---
type: Reference
title: Creative Commons Content Licenses Reference
description: Lookup table defining user-contributed content licensing rules and dates
  on the Stack Exchange network.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-01T11:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-01T11:05:00Z'
sources:
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-01T11:00:00Z'
tags:
- legal
- license
- meta
resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/content_licenses.md
---

# Creative Commons Content Licenses

Lookup table defining Stack Overflow user content licensing over time based on the `ContentLicense` attribute.

## Content License Lookups

| ContentLicense Value | Date Start | Date End | License Link |
| --- | --- | --- | --- |
| **CC BY-SA 4.0** | 2018-05-02 | *present* | [Creative Commons BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| **CC BY-SA 3.0** | 2011-04-08 | 2018-05-01 | [Creative Commons BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| **CC BY-SA 2.5** | *inception* | 2011-04-07 | [Creative Commons BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/) |

[^meta_schema_doc]: Verified from [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede) on Meta Stack Exchange.
