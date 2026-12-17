# Prime Video and Disney+ in the January 2024 release

The project selected two functionally similar streaming services for an illustrative comparison. Both are Entertainment exclusive with respect to the four selected genres. The evidence supports a comparison of their app declarations and contextual notice language, and the selection has no statistical claim about Entertainment apps as a population.

| Observation | Prime Video | Disney+ |
|---|---|---|
| Store / internal ID | 545519333 / 130813836 | 1446075923 / 130901045 |
| App version and source timestamp | 10.12, 2024-01-12 06:08:23 | 2.26.0, 2024-01-12 09:53:35 |
| Membership codes | 6016 and 6012, the latter outside study scope | 6016 |
| State and rows | Analyzable, 42 all linked | Analyzable, 27: 24 linked, 2 not linked and 1 tracking |
| Tracking | No tracking entry in the observed label | Usage Data |
| Distinct linked types | 10 | 6 |
| Not linked | No entries | Diagnostics, in two rows |
| Explicit Data Not Collected | No | No |
| URL linkage | Prime Video international legal hub, index 332845 | Walt Disney Company Privacy Center notice URL, index 101168 |
| Document obtained by original authors | Legal hub with an entry identifying the U.S. service provider and routes to legal notices | Controls extract discussing advertising, Disney+, Hulu and Nielsen |
| Historical contextual document | Amazon.com Privacy Notice, alternative URL, captured 2024-01-13 18:47:55 UTC, reported update 2023-08-11 | Disney Privacy Policy at the linked URL, captured 2024-01-13 02:24:01 UTC, reported modification 2023-12-22 |

Timestamps for app records are shown as stored in the dataset. Archive captures are separately documented in UTC. Neither authors’ extract provides a per-file acquisition time. The stored copies establish the reported update date and the text observed in the archived version. They leave the exact version present on the app observation day unconfirmed.

Prime Video’s linked types are Identifiers, Diagnostics, Usage Data, Contact Info, Location, User Content, Purchases, Financial Info, Other and Search History. Its linked purposes include App Functionality, Analytics, Product Personalization, Third-Party Advertising, Developer’s Advertising or Marketing and Other. Disney+ has Identifiers, Usage Data, Contact Info, Location, Purchases and Search History linked. Its linked purposes include all of those Prime Video purposes except Other. Its nonlinked Diagnostics rows specify App Functionality and Analytics, while its tracking row has no positive purpose flag in the release. Usage Data appears in two sections for Disney+, so it is counted once among the linked types and separately appears under tracking.

## Amazon notice

The dataset text is the legal hub, with a marketplace entry for the United States and other countries not listed above naming Amazon.com Services LLC. The archived Amazon.com notice covers multiple services. Its automatic information examples include location, device identifiers, use, playback and service metrics. Its advertising discussion describes interest-based ads and related controls. These themes can be related to categories in the Prime Video label. The scope and terminology do not establish whether the U.S. iOS app meets Apple’s tracking criteria. A January 8 capture at another notice URL and a January 21 capture of the U.S. link identified from the hub corroborate the stated update date. They do not supply a capture of the hub itself on the label observation date. [January 8 notice](https://web.archive.org/web/20240108065449/https://www.amazon.com/gp/help/customer/display.html?nodeId=GX7NJQ4ZB8MHFRNJ) · [January 13 notice](https://web.archive.org/web/20240113184755/https://www.amazon.com/gp/help/customer/display.html?nodeId=468496) · [January 21 notice](https://web.archive.org/web/20240121093238/https://www.amazon.com/gp/help/customer/display.html?nodeId=201909010&pop-up=1)

## Disney notice

The Disney family notice discusses location, devices and activity, including a named example of profiles under Disney+ or Hulu. Its Controls and Choices section gives a Disney+-specific Nielsen option subject to market and device qualifications. The extract from the original dataset contains such choice language. The broader statements apply to a family of companies, sites, applications and products, subject to scope. The measurement choice adds context for reading the sources but does not identify a vendor or prove a mechanism for the January iOS tracking row. [January 13 Disney capture](https://web.archive.org/web/20240113022401/https://privacy.thewaltdisneycompany.com/en/current-privacy-policy/)

Ten and six count **distinct types in the Linked section**. Tracking is a different disclosure dimension, so the two counts can move independently of the tracking flag. These observations do not support a ranking by risk, invasiveness, data volume, collection frequency or compliance. [Case export](../results/phase2/streaming_comparison.csv) · [Field dictionary](streaming_results_dictionary.md)
