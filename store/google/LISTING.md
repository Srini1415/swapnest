# Google Play Store Listing — SwapNest

- **Application ID / Package Name:** `com.srini1415.swapnest`
- **Version Name / Version Code:** `1.0.0` (`android.versionCode: 1`, increment on every Play upload)
- **Target Android SDK:** API 36 (Android 16, configured by Expo SDK 58 `ExpoModulesCorePlugin.gradle`; meets and exceeds Google Play's API 35+ target SDK requirement)
- **Blocked Unused Permissions (`mobile/app.json`):** `RECORD_AUDIO`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`
- **Play Artifact:** Signed Android App Bundle (`.aab`) via `eas build --platform android --profile production`
- **Direct Beta Artifact:** Installable `.apk` via `eas build --platform android --profile preview`
- **Google Play Console Dashboard:** https://play.google.com/console

## Store Listing Copy
- **App Name (<=30 chars):** SwapNest
- **Short Description (<=80 chars):** Home exchanges with credits plus free local neighbor help, swaps & borrowing.
- **Full Description:**
  SwapNest combines trusted home exchanges with free neighborhood sharing.
  - **Home Exchange:** Search flexible dates, discover 3-way swap chains, join trusted circles, and track credits transparently.
  - **Free Community Sharing (Charlotte Pilot):** Request or offer help (e.g., moving a sofa), give away household items, swap goods, or borrow and lend tools — completely free with zero impact on home-exchange credits.
  - **Privacy & Safety First:** Private participant-only chat, coarse neighborhood location only, EXIF stripped from uploaded photos, in-app reporting, member blocking, and instant in-app + web account deletion.

## Required URLs (replace with your live Render/custom HTTPS domain before submission)
- **Privacy Policy URL:** `https://<YOUR-API-DOMAIN>/public/privacy`
- **Web Account Deletion URL (mandatory for Play):** `https://<YOUR-API-DOMAIN>/public/account-deletion`
- **Published Child Safety Standards / CSAE URL (mandatory for Social/UGC apps):** `https://<YOUR-API-DOMAIN>/public/child-safety`
- **Support Email & Designated CSAE Point of Contact:** `[OWNER_REQUIRED: confirm monitored support & safety inbox before Play submission]`

## Google Play Data Safety Form (audited from code & SDKs)
- **Data Collected (Encrypted in transit via HTTPS; users can request deletion in-app and via web):**
  - Personal info: Name, Email address, User ID
  - Location: Approximate location (City, ZIP, Neighborhood)
  - Messages: In-app messages (swap & community participant chat)
  - Photos and videos: User-uploaded listing/avatar photos (EXIF stripped)
  - App activity: User-generated listings, offers, reviews, reports
- **Data Shared with Third Parties:** None (hosted on owner-controlled Render + Supabase infrastructure).
- **Ads / Tracking:** No ads, no ad SDKs, no cross-app tracking.

## Content Rating, UGC & Child Safety
- **Target Audience:** Adults 18+ only (enforced on signup).
- **UGC Policy:** Terms acceptance required prior to posting, prohibited-content filter, in-app report + block, moderator queue, and owner-operated support contact.
- **Child Safety Standards:** Prohibited unsupervised services for minors; zero tolerance for CSAM/exploitation; reporting and account suspension tools built in.

## Play Reviewer Access Notes
- Supply a dedicated synthetic reviewer email/password in Play Console **App access** settings (never real user credentials).
- Explain both **Homes** (credit-based home exchange) and **Community** (free neighbor sharing, 0 credits).

## Graphics & Screenshot Checklist (capture from real Android builds — never fabricate)
- [ ] App Icon: 512x512 PNG (32-bit, no alpha)
- [ ] Feature Graphic: 1024x500 PNG/JPG
- [ ] Phone Screenshots (minimum 2, recommended 5, 16:9 or 9:16): Homes, Community, Detail/Chat, Swaps, Profile
