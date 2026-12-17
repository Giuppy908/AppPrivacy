# Apple privacy labels and App Tracking Transparency

## Scope and sources

App Store privacy details are developer disclosures displayed on an app’s product page. Apple asks developers to describe their own data practices and those of third-party code and partners integrated into the app. Developers are responsible for keeping these answers accurate and up to date. The pinned release records disclosure fields from the U.S. iOS App Store in January 2024. The present-day Apple documentation describes current rules, which may have changed since that release. Apple’s WWDC20 explanation documents the original labeling and tracking concepts, and its April 2021 announcement dates ATT enforcement to April 26, 2021. Together these establish historical context. The exact wording of the complete January 2024 questionnaire was not independently recovered. [Current App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/) · [WWDC20](https://developer.apple.com/videos/play/wwdc2020/10676/) · [April 2021 announcement](https://developer.apple.com/news/?id=ecvrtzt2)

## Disclosure dimensions

| Disclosure | Meaning in the project |
|---|---|
| Data Used to Track You | The declared type is used for tracking under Apple’s platform definition |
| Data Linked to You | The collected type is linked to an identity, for example through an account, device or details |
| Data Not Linked to You | The developer declares that the collected type is not linked to an identity. Apple explains the protections, including steps before collection and restrictions on re-linking |
| Data Not Collected | Explicit declaration of no collection as defined for the label. The analysis treats it as an interpretable state if it is the only valid declared type |
| Unobserved | No label row is available for that app in the pinned release. This is a dataset state |
| Ambiguous | An observed label is unsuitable for the implemented comparison, for example because a valid no-collection row conflicts with another type or the row flags are unrecognized |

A **data type** answers what is declared, a **purpose** answers why, a linkage declaration answers whether the data are tied to an identity, and a tracking declaration concerns a particular use under Apple’s definition. For example, an app can declare Usage Data linked to an account for analytics and also declare Usage Data used for tracking. The original rows are separate declarations and the two occurrences carry different meanings. The release includes the six purpose fields App Functionality, Analytics, Product Personalization, Third-Party Advertising, Developer’s Advertising or Marketing, and Other. Fourteen broad types appear in the pinned header, including Usage Data, Location and Identifiers, and they should be interpreted using that header rather than assuming it contains every current Apple category. For counting linked types, read the category flag in a valid linked row, then deduplicate by app and type. [Field taxonomy and case results](streaming_results_dictionary.md) · [Apple purpose and type definitions](https://developer.apple.com/app-store/app-privacy-details/)

## Tracking and ATT

Apple describes two principal tracking paths. The first is linking app-collected user or device data with third-party data for targeted advertising or advertising measurement. Third-party data may come from apps, websites or offline properties of other companies. The second is sharing such app-collected data with a data broker. Apple documents exceptions for linking solely on-device without sending that linkage off-device in a way that identifies the user or device, a broker using shared data solely for fraud detection, prevention or security, and narrow credit-reporting or credit-determination cases involving a consumer reporting agency. These are platform rules. [Apple tracking definition and exceptions](https://developer.apple.com/support/user-privacy-and-data-use/)

ATT is the platform framework that requests authorization to track. Apple also requires permission for access to the Identifier for Advertisers (IDFA), and its launch announcement states that IDFA is returned as all zeros without permission. Tracking can involve other identifiers, and access to an advertising identifier and the ability to access browser content are different issues. A privacy label is app-level, while permission is a device/user-level state. The release contains only a structured developer disclosure. It records no runtime request, authorization decision, IDFA read, Safari history access or network observation. The illustrative prompt in slide 2 communicates this distinction, without claiming which screen either case displayed. [Apple’s 2021 rollout](https://developer.apple.com/news/?id=ecvrtzt2) · [Apple ATT documentation](https://developer.apple.com/documentation/apptrackingtransparency)

Apple’s program definitions and regulatory concepts have distinct scopes. These data describe disclosed practices. An assessment of actual collection or legal compliance requires other evidence.
