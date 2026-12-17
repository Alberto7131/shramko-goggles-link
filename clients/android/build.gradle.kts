// The Android viewer of issue #283. The plugin versions are pinned so the build is
// reproducible; nothing here talks to the goggles.
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
}