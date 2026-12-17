package org.shramko.goggleslink.viewer

/**
 * The pure playback configuration of the viewer — no Android imports on purpose, so the
 * JVM unit test (ViewerConfigTest) can exercise it without a device. This is the part of
 * issue #283 that is testable on a PC: the address handling, the low-latency buffer
 * settings, and the waiting-overlay state machine. The activity only wires these to the
 * player; nothing here touches the goggles.
 */

/**
 * Buffer durations (ms) handed to ExoPlayer's DefaultLoadControl for a low-latency live
 * view. A live stream is only as fresh as the edge the playhead sits at, so the buffers
 * are kept small: start playing almost immediately and do not let the playhead drift far
 * behind the live edge. The exact numbers are asserted to stay in a low-latency range by
 * the unit test.
 */
object LowLatency {
    const val BUFFER_MIN_MS = 50
    const val BUFFER_MAX_MS = 500
    const val BUFFER_FOR_PLAYBACK_MS = 25
    const val BUFFER_FOR_PLAYBACK_AFTER_REBUFFER_MS = 50
}

object ViewerConfig {
    /**
     * Trims the address the user typed and returns null when there is nothing to play.
     * The scheme is left exactly as typed: ExoPlayer plays http(s), udp and rtsp URIs
     * itself, and the PC may share the stream as any of those (issue #283).
     */
    fun normalizeStreamUrl(raw: String?): String? {
        val trimmed = raw?.trim().orEmpty()
        return trimmed.ifEmpty { null }
    }
}

/** What the "waiting for a key picture" overlay is doing, and why. */
enum class ViewerPhase { IDLE, WAITING_FOR_KEY_PICTURE, PLAYING, ERROR }

/**
 * The overlay state machine. The issue asks for "waiting for a key picture" to be shown
 * until the first SPS + IDR arrives, i.e. until the picture is genuinely up; that is the
 * WAITING_FOR_KEY_PICTURE -> PLAYING transition, driven by the player's first-frame
 * signal in MainActivity. Kept separate from the activity so the transitions are unit
 * testable without a device.
 */
class ViewerPhaseTracker {
    var phase: ViewerPhase = ViewerPhase.IDLE
        private set

    /** The user pressed Play. With no address there is nothing to wait for: show the error. */
    fun playRequested(hasUrl: Boolean): ViewerPhase {
        phase = if (hasUrl) ViewerPhase.WAITING_FOR_KEY_PICTURE else ViewerPhase.ERROR
        return phase
    }

    /** The first frame is decoded (SPS + IDR): the picture is up, the overlay comes down. */
    fun firstFrameRendered(): ViewerPhase {
        if (phase == ViewerPhase.WAITING_FOR_KEY_PICTURE) phase = ViewerPhase.PLAYING
        return phase
    }

    /** The stream failed (bad address, PC not sharing): tell the user, do not wait forever. */
    fun playbackFailed(): ViewerPhase {
        phase = ViewerPhase.ERROR
        return phase
    }
}