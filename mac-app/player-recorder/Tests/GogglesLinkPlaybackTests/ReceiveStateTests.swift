// Goggles Link for Mac (AGPL-3.0-or-later), built on Shramko Goggles Link.
import Foundation
import XCTest
import GogglesLinkPlayback

final class ReceiveStateTests: XCTestCase {
    private typealias Stream = TestStreams

    private var rate: VideoRate { try! VideoRate.parse("30").get() }
    private var config: Data { Stream.sps() + Stream.pps() }
    private var aud: Data { Stream.aud }

    func testOutOfRangeUnsupportedPictureClosesAtSameLimitInFeedAndAtEOF() throws {
        let prefix = config + aud + Stream.idrSlice() + aud + Stream.pSlice(frameNum: 1) + aud
        let limit = try ExactDuration.parse("1/15").get()
        for sliceType in [0, 1] {
            for closeDuringFeed in [false, true] {
                let session = ReceiveSession(rate: rate, limit: limit)
                let boundary = Stream.pSlice(frameNum: 2, sliceType: sliceType)
                let delimiter = closeDuringFeed ? aud + Stream.sei : Data()
                var samples = try session.feed(prefix + boundary + delimiter)
                XCTAssertEqual(session.outcomes.end, closeDuringFeed ? .durationLimitReached : .active)
                samples += try session.finish()
                XCTAssertEqual(samples.map(\.pictureID), [0, 1])
                XCTAssertEqual(session.outcomes.end, .durationLimitReached)
                XCTAssertEqual(session.outcomes.cutoffPicturesExcluded, 1)
                XCTAssertEqual(session.outcomes.unsupportedBOrNonIPPictures, 0)
                assertAccounting(session.outcomes)
            }
        }
    }

    func testSyncWithheldPictureStillClosesAtTheDurationBoundary() throws {
        let limit = try ExactDuration.parse("1/15").get()
        let session = ReceiveSession(rate: rate, limit: limit)
        let stream = config + aud + Stream.idrSlice() + aud
            + Stream.pSlice(frameNum: 4) + aud + Stream.pSlice(frameNum: 5)
        var samples = try session.feed(stream)
        samples += try session.finish()
        XCTAssertEqual(samples.map(\.pictureID), [0])
        XCTAssertEqual(session.outcomes.preSyncPicturesExcluded, 1)
        XCTAssertEqual(session.outcomes.frameNumDiscontinuitiesObserved, 1)
        XCTAssertEqual(session.outcomes.cutoffPicturesExcluded, 1)
        XCTAssertEqual(session.outcomes.end, .durationLimitReached)
        assertAccounting(session.outcomes)
    }

    func testExcludedOriginDoesNotConstructAnOutOfRangeSample() throws {
        let limit = try ExactDuration.parse("1/60").get()
        let session = ReceiveSession(rate: rate, limit: limit)
        // This header reaches eligibility, but CoreMedia rejects the format. A
        // cutoff before slot zero must end before attempting that construction.
        let unavailableFormat = Stream.sps(widthMBs: 16_000) + Stream.pps()
        XCTAssertTrue(try session.feed(unavailableFormat + Stream.idrSlice() + aud + Stream.sei).isEmpty)
        XCTAssertEqual(session.outcomes.end, .durationLimitReached)
        XCTAssertEqual(session.outcomes.cutoffPicturesExcluded, 1)
        XCTAssertEqual(session.outcomes.buildFailures, 0)
        XCTAssertTrue(try session.finish().isEmpty)
        assertAccounting(session.outcomes)
    }

    func testOverflowCannotTurnAnInterruptedIDRIntoSync() throws {
        let configAndIDR = config + Stream.idrSlice()
        let continuation = Stream.idrSlice(firstMB: 1)
        let overlongContinuation = Data(repeating: 0x55, count: 300)
        let dependents = Stream.pSlice(frameNum: 1) + aud + Stream.pSlice(frameNum: 2) + aud
        let recovery = Stream.idrSlice() + aud + Stream.pSlice(frameNum: 1)
        for cap in [128, 512] {
            let session = ReceiveSession(rate: rate, limits: ParserLimits(maxPendingBytes: cap))
            XCTAssertTrue(try session.feed(configAndIDR + continuation).isEmpty)
            var samples = try session.feed(overlongContinuation + dependents)
            if cap == 128 {
                XCTAssertTrue(samples.isEmpty, "no sync from the interrupted IDR")
                XCTAssertTrue(session.outcomes.syncRequired)
                XCTAssertEqual(session.outcomes.parser.overflowDroppedBytes, 263)
                XCTAssertEqual(session.outcomes.parser.abandonedGroups, 1)
                let openGroupPayloadBytes = configAndIDR.count - 12
                XCTAssertEqual(session.outcomes.parser.abandonedAUDiscardedBytes, openGroupPayloadBytes)
            } else {
                XCTAssertEqual(session.outcomes.parser.overflowDroppedBytes, 0)
                XCTAssertTrue(session.outcomes.syncEstablished)
            }
            samples += try session.feed(recovery)
            samples += try session.finish()
            XCTAssertEqual(samples.map(\.pictureID), cap == 128 ? [2, 3] : [0, 1, 2, 3, 4])
            let recoverySamples = Array(samples.suffix(2))
            XCTAssertEqual(recoverySamples.map(\.isSync), [true, false])
            XCTAssertFalse(session.outcomes.syncRequired)
            assertAccounting(session.outcomes)
        }
    }

    func testTrailingOverflowIsVisibleWithoutAnotherAccessUnit() throws {
        let session = ReceiveSession(rate: rate, limits: ParserLimits(maxPendingBytes: 128))
        let filler = Stream.nal(12, refIDC: 0, [0x80])
        let start = config + Stream.idrSlice() + aud + filler + aud
        XCTAssertEqual(try session.feed(start).map(\.pictureID), [0])
        XCTAssertFalse(session.outcomes.syncRequired)
        XCTAssertTrue(try session.feed(Data(repeating: 0x55, count: 300)).isEmpty)
        XCTAssertEqual(session.outcomes.parser.overflowDroppedBytes, 238)
        XCTAssertTrue(session.outcomes.syncRequired)
        XCTAssertTrue(try session.finish().isEmpty)
        XCTAssertTrue(session.outcomes.syncRequired)
        XCTAssertTrue(session.outcomes.end.isTruncated)
        XCTAssertFalse(session.outcomes.end.isComplete)
        XCTAssertEqual(session.outcomes.picturesSeen, 1)
        XCTAssertTrue(try session.finish().isEmpty)
        assertAccounting(session.outcomes)
    }

    func testShedSPSChangePrecedesOnlyThePicturesAfterIt() throws {
        let prefix = config + aud + Stream.idrSlice() + aud
        let sei = Stream.nal(6, refIDC: 0, [UInt8](repeating: 0x88, count: 63))
        let dependents = Stream.pSlice(frameNum: 1) + aud + Stream.pSlice(frameNum: 2)
        for cap in [64, 128] {
            for changed in [false, true] {
                let update = changed ? Stream.sps(widthMBs: 12) : Stream.sps()
                let suffix = update + sei + dependents
                for chunks in [[prefix + suffix], [prefix, suffix], Stream.chunks(prefix + suffix, size: 1)] {
                    let session = ReceiveSession(rate: rate, limits: ParserLimits(maxLeadInBytes: cap))
                    var samples: [ReceiveSample] = []
                    for chunk in chunks { samples += try session.feed(chunk) }
                    samples += try session.finish()
                    XCTAssertEqual(samples.map(\.pictureID), changed ? [0] : [0, 1, 2])
                    XCTAssertEqual(session.outcomes.parser.parameterSetChangesObserved, changed ? 1 : 0)
                    XCTAssertEqual(session.outcomes.unsupportedParameterSetChangePictures, changed ? 2 : 0)
                    XCTAssertEqual(session.outcomes.parser.leadInShedBytes, cap == 64 ? update.count - 4 : 0)
                    assertAccounting(session.outcomes)
                }
            }
        }
    }

    func testRefusedPPSReplacementCannotLeaveTheOldBindingUsable() throws {
        let budget = config.count - 8
        let session = ReceiveSession(rate: rate, limits: ParserLimits(maxParameterSetBytes: budget))
        // The existing PPS fits exactly. The same ID with one added payload byte does not.
        let oversizedReplacement = Stream.pps() + Data([0x88])
        let stream = config + aud + Stream.idrSlice() + aud
            + oversizedReplacement + Stream.pSlice(frameNum: 1)
        var samples = try session.feed(stream)
        samples += try session.finish()
        XCTAssertEqual(samples.map(\.pictureID), [0])
        XCTAssertEqual(session.outcomes.parser.parameterSetStoredBytes, budget)
        XCTAssertEqual(session.outcomes.parser.parameterSetStoreRefusals, 1)
        XCTAssertEqual(session.outcomes.parser.parameterSetChangesObserved, 1)
        XCTAssertEqual(session.outcomes.unsupportedParameterSetChangePictures, 1)
        assertAccounting(session.outcomes)
    }

    func testLeadInEvictionKeepsTheInitialParameterBindingAvailable() throws {
        let session = ReceiveSession(rate: rate, limits: ParserLimits(maxLeadInBytes: 64))
        let sei = Stream.nal(6, refIDC: 0, [UInt8](repeating: 0x88, count: 63))
        let stream = config + sei + Stream.idrSlice() + aud + Stream.pSlice(frameNum: 1)
        var samples = try session.feed(stream)
        samples += try session.finish()
        XCTAssertEqual(samples.map(\.pictureID), [0, 1])
        XCTAssertEqual(session.outcomes.parser.leadInShedBytes, config.count - 8)
        XCTAssertEqual(session.outcomes.parser.parameterSetChangesObserved, 0)
        XCTAssertTrue(session.outcomes.syncEstablished)
        assertAccounting(session.outcomes)
    }

    func testUnusedLeadInAtEOFIsCountedOnceAsBytes() throws {
        let session = ReceiveSession(rate: rate)
        XCTAssertTrue(try session.feed(config + aud).isEmpty)
        XCTAssertTrue(try session.finish().isEmpty)
        XCTAssertEqual(session.outcomes.discardedBytes, config.count - 8)
        XCTAssertEqual(session.outcomes.picturesSeen, 0)
        XCTAssertEqual(session.outcomes.end, .endOfStream)
        let outcomes = session.outcomes
        XCTAssertTrue(try session.finish().isEmpty)
        XCTAssertEqual(session.outcomes, outcomes)
        assertAccounting(session.outcomes)
    }
}
