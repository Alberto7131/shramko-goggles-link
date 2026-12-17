# Android viewer for the phone — issue #283

The thin client half of "watch the picture on a phone over Wi-Fi", the Android sibling of
`clients/web` (issue #284). The PC receives the Goggles 3 liveview over USB and shares it
on the local network; an Android phone on the same Wi-Fi opens this app, types the PC's
stream address and plays it. The phone never talks to the goggles.

## What this is, and what it is not

- It **is** a viewer for the stream the PC shares on the local network — an MPEG-TS or HLS
  address such as `http://<the-PC>:8080/stream/live.m3u8`, or the `udp://<phone-ip>:5000`
  test stream from the issue. That is all it does.
- It **never** opens a USB connection and never talks to the goggles. The only Android
  permission is `INTERNET`. A change that would talk to the goggles belongs in a separate,
  goggles-safety-reviewed pull request.
- A **direct USB cable from the phone to the goggles is out of scope** (issue #283): that is
  a separate, much harder track.
- It has **not been checked with real goggles yet**, and the phone-model / Android-version /
  measured-delay numbers the issue asks for need a real Android phone on the network, which
  the author of this change did not have at hand — a tester with an Android phone should
  fill those numbers into the pull request. Everything that can be checked without a phone
  is checked here: the JVM unit test and a real `assembleDebug` build.

## How to build and run it (no programming needed)

You need Android Studio (or the Android command-line tools) and a phone or emulator on
Android 7.0 (API 24) or newer.

1. Open the `clients/android` folder in Android Studio and let it sync, or from a terminal
   in this folder run `gradlew.bat assembleDebug` (Windows) / `./gradlew assembleDebug`
   (Linux/macOS). The APK lands in `app/build/outputs/apk/debug/app-debug.apk`.
   The repository keeps no binaries, so `gradle/wrapper/gradle-wrapper.jar` is not committed:
   Android Studio does not need it; for the terminal, run `gradle wrapper --gradle-version 8.7`
   once in this folder (any installed Gradle) to create it, then `gradlew` works as above.
2. Install it on the phone (`adb install app-debug.apk`, or copy the APK across and open it).
3. On the PC, share the stream (see `clients/web/README.md` for the ffmpeg test stream and
   the PC-side server), then in the app type the stream address — e.g.
   `http://<the-PC>:8080/stream/live.m3u8` — and press **Play**.

The app shows "waiting for a key picture…" until the first frame is up, then plays the live
edge. It allows cleartext http because the PC shares the stream over plain http on the
local network.

## What is tested, and how

- `gradlew.bat test` runs the JVM unit test of the pure playback logic — the address
  trimming, the low-latency buffer settings, and the waiting-overlay state machine. It needs
  no device and no goggles.
- The app itself is a thin ExoPlayer front-end; the low-latency tuning is the
  `DefaultLoadControl` buffer settings in `ViewerConfig.LowLatency`, and the waiting overlay
  is the `ViewerPhaseTracker` state machine driven by the player's first-frame signal.

## Safety

This app opens no USB connection and runs no command against the goggles. It is a plain
network video player: it hands the address you typed to ExoPlayer and shows the picture.