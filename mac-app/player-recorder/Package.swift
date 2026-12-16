// swift-tools-version:5.10
// Goggles Link for Mac (AGPL-3.0-or-later), built on Shramko Goggles Link.
//
// Issue #264 (work order MAC264-A): the receive direction of the H.264 byte
// stream as a standalone library. A caller feeds arbitrary Annex-B chunks and an
// explicit rational rate; the library returns supported compressed CoreMedia
// samples in stream order plus precise input, selection and discontinuity
// outcomes. There is no player, writer, decoder or transport here on purpose:
// parsing, sample ownership and the explicit clock together are the bounded
// deliverable of MAC264-A.
//
// A separate package on purpose, like the R7 reference it is adapted from: the
// main app package (mac-app/app) declares swift-tools-version 6.0, and this
// machine only has the Command Line Tools (Swift 5.10). The manifest keeps
// tools 5.10 and macOS 14, and enables strict concurrency diagnostics on every
// target so a build without them would be the exception, not the default.
import PackageDescription

let package = Package(
    name: "GogglesLinkPlayback",
    platforms: [.macOS(.v14)],
    products: [
        // The importable library products and the gl-record executable.
        .library(name: "GogglesLinkPlayback", targets: ["GogglesLinkPlayback"]),
        .library(name: "GogglesLinkRecorder", targets: ["GogglesLinkRecorder"]),
        .executable(name: "gl-record", targets: ["gl-record"]),
    ],
    targets: [
        .target(
            name: "GogglesLinkPlayback",
            swiftSettings: [.unsafeFlags(["-strict-concurrency=complete"])]),
        .testTarget(
            name: "GogglesLinkPlaybackTests",
            dependencies: ["GogglesLinkPlayback"],
            // The seven supplied encoder-output vectors are tracked in
            // Tests/GogglesLinkPlaybackTests/Fixtures and bundled byte-for-byte
            // with `.copy` (no processing), so the fixture tests always run and
            // never skip: they load through Bundle.module in TestSupport.swift.
            resources: [.copy("Fixtures")],
            swiftSettings: [.unsafeFlags(["-strict-concurrency=complete"])]),
        .target(name: "GogglesLinkRecorder", dependencies: ["GogglesLinkPlayback"], swiftSettings: [.unsafeFlags(["-strict-concurrency=complete"])]),
        .executableTarget(name: "gl-record", dependencies: ["GogglesLinkPlayback", "GogglesLinkRecorder"], swiftSettings: [.unsafeFlags(["-strict-concurrency=complete"])]),
        .testTarget(name: "RecorderTests", dependencies: ["GogglesLinkPlayback", "GogglesLinkRecorder"], swiftSettings: [.unsafeFlags(["-strict-concurrency=complete"])]),
    ]
)
