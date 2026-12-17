package org.shramko.goggleslink.viewer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The unit test issue #283 asks for ("with at least one unit test"). It runs on the JVM
 * with no device and no goggles: it exercises the pure playback logic of the viewer — the
 * address handling, the low-latency buffer settings, and the waiting-overlay state machine.
 * Run with `gradlew test` (or `gradlew.bat test` on Windows).
 */
class ViewerConfigTest {

    @Test
    fun aTypedAddressIsTrimmedAndAnEmptyOneIsRefused() {
        assertEquals(
            "http://192.168.1.20:8080/stream/live.m3u8",
            ViewerConfig.normalizeStreamUrl("  http://192.168.1.20:8080/stream/live.m3u8  ")
        )
        // The scheme is left as typed: the PC may share http, udp or rtsp.
        assertEquals("udp://192.168.1.55:5000", ViewerConfig.normalizeStreamUrl("udp://192.168.1.55:5000"))
        assertNull(ViewerConfig.normalizeStreamUrl(""))
        assertNull(ViewerConfig.normalizeStreamUrl("   "))
        assertNull(ViewerConfig.normalizeStreamUrl(null))
    }

    @Test
    fun theBufferSettingsStayInALowLatencyRange() {
        // A live viewer must start fast and not drift far behind the edge; if someone
        // raises these the test says so.
        assertTrue(LowLatency.BUFFER_MIN_MS in 1..200)
        assertTrue(LowLatency.BUFFER_MAX_MS in LowLatency.BUFFER_MIN_MS..1000)
        assertTrue(LowLatency.BUFFER_FOR_PLAYBACK_MS <= LowLatency.BUFFER_MIN_MS)
        assertTrue(LowLatency.BUFFER_FOR_PLAYBACK_AFTER_REBUFFER_MS <= LowLatency.BUFFER_MAX_MS)
    }

    @Test
    fun theOverlayWaitsForTheFirstFrameAndThenComesDown() {
        val tracker = ViewerPhaseTracker()
        assertEquals(ViewerPhase.IDLE, tracker.phase)
        assertEquals(ViewerPhase.WAITING_FOR_KEY_PICTURE, tracker.playRequested(hasUrl = true))
        assertEquals(ViewerPhase.PLAYING, tracker.firstFrameRendered())
        // A first frame that arrives without a play request must not invent a state.
        assertEquals(ViewerPhase.IDLE, ViewerPhaseTracker().firstFrameRendered())
    }

    @Test
    fun aMissingAddressOrAFailedStreamMovesTheOverlayToError() {
        val tracker = ViewerPhaseTracker()
        assertEquals(ViewerPhase.ERROR, tracker.playRequested(hasUrl = false))

        val waiting = ViewerPhaseTracker()
        waiting.playRequested(hasUrl = true)
        assertEquals(ViewerPhase.ERROR, waiting.playbackFailed())
    }
}