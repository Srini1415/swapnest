# Apple App Store Listing — SwapNest

- **Bundle Identifier:** `com.srini1415.swapnest`
- **Version / Build Number:** `1.0.0` (`ios.buildNumber: "1"`, increment on every TestFlight/App Store upload)
- **Supported Devices:** iPhone (`ios.supportsTablet: false`)
- **Primary Category:** Lifestyle (Secondary: Social Networking)

## Metadata
- **App Name:** SwapNest
- **Subtitle (<=30 chars):** Home Swaps & Neighbor Sharing
- **Promotional Text:** Swap homes with trusted members using credits, or ask for free neighbor help, giveaways, swaps, and borrowing in Charlotte.
- **Description:**
  SwapNest brings home exchange and free local neighbor sharing together in one place.
  - **Home Exchange:** Browse member homes, propose direct or 3-way swap chains, join trusted circles, and manage stays with transparent credits and clear house rules.
  - **Free Community Sharing (Charlotte Pilot):** Ask neighbors for a hand (such as moving a sofa), offer help, give away items, swap household goods, or borrow and lend tools — always free, never touching home-exchange credits.
  - **Built-in Safety & Privacy:** Participant-only private chat, exact addresses hidden from public profiles, EXIF photo metadata stripped on upload, in-app reporting, bidirectional blocking, and instant self-service account deletion.
- **Keywords:** home swap,home exchange,neighbors,community help,borrow tools,giveaway,charlotte,sharing
- **What's New (1.0.0):** Initial beta release featuring home exchanges, 3-way chains, trusted circles, and free Charlotte community sharing.

## Required URLs (replace with your live Render/custom HTTPS domain before submission)
- **Privacy Policy URL:** `https://<YOUR-API-DOMAIN>/public/privacy`
- **Terms of Service URL:** `https://<YOUR-API-DOMAIN>/public/terms`
- **Child Safety Standards URL:** `https://<YOUR-API-DOMAIN>/public/child-safety`
- **Support URL:** `https://<YOUR-API-DOMAIN>/public/support`
- **Account Deletion URL:** `https://<YOUR-API-DOMAIN>/public/account-deletion`
- **Owner Contact / Moderation Lead:** `[OWNER_REQUIRED: confirm real support email & moderator name before App Store submission]`
- **App Store Connect Dashboard:** https://appstoreconnect.apple.com/apps

## App Privacy (Nutrition Labels — synced with `mobile/app.json` `ios.privacyManifests`)
- **Privacy Manifest (`ios.privacyManifests` verified in `mobile/app.json`):**
  - `NSPrivacyTracking`: `false`
  - `NSPrivacyAccessedAPITypes`: `NSPrivacyAccessedAPICategoryUserDefaults` (`CA92.1`)
  - `NSPrivacyCollectedDataTypes` (all linked to user, `AppFunctionality`, `Tracking: false`): `EmailAddress`, `Name`, `CoarseLocation`, `PhotosorVideos`, `UserID`, `EmailsOrTextMessages`, `OtherUserContent`
- **Third-party Tracking / Ad SDKs:** None.
- **Export Compliance:** `ITSAppUsesNonExemptEncryption = false` (standard HTTPS/TLS only).

## Permissions & Purpose Strings (configured in `mobile/app.json`)
- `NSPhotoLibraryUsageDescription`: Attach pictures to home and community listings.
- `NSCameraUsageDescription`: Take photos for home or community listings.
- `NSLocationWhenInUseUsageDescription`: Optional approximate location for nearby community posts.

## Age Rating & UGC Compliance
- **Minimum Age:** 18+ enforced at signup (`is_adult` required).
- **UGC Safeguards (App Review Guideline 1.2):** Terms acceptance required before posting, automated prohibited-content filter, in-app Report button, bidirectional Block Member button, moderator review queue, and reachable support contact.

## App Review Notes (Synthetic Demo Credentials)
- Provide a dedicated staging/production reviewer account created on the live server (do **not** reuse personal data).
- Example flow to test: Sign in -> Browse **Homes** & **Community** tabs -> Open a Community post -> Send a response -> Test Report/Block -> Open **Profile -> Delete account** (on a disposable reviewer account).

## Screenshot Checklist (capture from real iOS builds — never fabricate)
- [ ] iPhone 6.7" / 6.9" (1290x2796 or 1320x2868): 5 screenshots (Homes Explore, Community Feed, Listing Detail & Private Chat, Swaps/Matches, Profile & Credits)
- [ ] iPhone 6.5" (1242x2688): fallback if required by App Store Connect
