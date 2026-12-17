package org.shramko.goggleslink.viewer

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.annotation.OptIn
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.VideoSize
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.DefaultLoadControl
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView

/**
 * The whole Android half of issue #283: a thin viewer for the stream the PC shares on the
 * local network. The user types the stream address and presses Play; ExoPlayer plays it
 * with the low-latency buffer settings from ViewerConfig. This activity never opens a USB
 * connection and never talks to the goggles (issue #283 "Safety") — the only thing it does
 * is hand a URI to the player and show the waiting overlay until the first frame is up.
 */
@OptIn(UnstableApi::class)
class MainActivity : Activity() {

    private val phaseTracker = ViewerPhaseTracker()
    private var player: ExoPlayer? = null
    private lateinit var waitingOverlay: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        waitingOverlay = findViewById(R.id.waiting_overlay)

        val playerView: PlayerView = findViewById(R.id.player_view)
        val exoPlayer = ExoPlayer.Builder(this)
            .setLoadControl(
                DefaultLoadControl.Builder()
                    .setBufferDurationsMs(
                        LowLatency.BUFFER_MIN_MS,
                        LowLatency.BUFFER_MAX_MS,
                        LowLatency.BUFFER_FOR_PLAYBACK_MS,
                        LowLatency.BUFFER_FOR_PLAYBACK_AFTER_REBUFFER_MS
                    )
                    .build()
            )
            .build()
        player = exoPlayer
        playerView.setPlayer(exoPlayer)

        exoPlayer.addListener(object : Player.Listener {
            // The first frame is decoded (SPS + IDR): the picture is genuinely up, so the
            // "waiting for a key picture" overlay comes down. This is the issue's
            // "show waiting until the first SPS + IDR arrives".
            override fun onVideoSizeChanged(videoSize: VideoSize) {
                if (videoSize.width > 0 && videoSize.height > 0) {
                    runOnUiThread { showPhase(phaseTracker.firstFrameRendered()) }
                }
            }

            // A bad address or a PC that is not sharing: stop waiting and say so.
            override fun onPlayerErrorChanged(error: PlaybackException?) {
                if (error != null) {
                    runOnUiThread { showPhase(phaseTracker.playbackFailed()) }
                }
            }
        })

        findViewById<Button>(R.id.play_button).setOnClickListener {
            val field: EditText = findViewById(R.id.url_input)
            val url = ViewerConfig.normalizeStreamUrl(field.text.toString())
            if (url == null) {
                Toast.makeText(this, R.string.no_url, Toast.LENGTH_SHORT).show()
                showPhase(phaseTracker.playRequested(hasUrl = false))
            } else {
                exoPlayer.setMediaItem(MediaItem.fromUri(url))
                exoPlayer.prepare()
                exoPlayer.playWhenReady = true
                showPhase(phaseTracker.playRequested(hasUrl = true))
            }
        }
    }

    private fun showPhase(phase: ViewerPhase) {
        when (phase) {
            ViewerPhase.IDLE, ViewerPhase.PLAYING -> waitingOverlay.visibility = View.GONE
            ViewerPhase.WAITING_FOR_KEY_PICTURE -> {
                waitingOverlay.setText(R.string.waiting_for_key_picture)
                waitingOverlay.visibility = View.VISIBLE
            }
            ViewerPhase.ERROR -> {
                waitingOverlay.setText(R.string.stream_error)
                waitingOverlay.visibility = View.VISIBLE
            }
        }
    }

    override fun onDestroy() {
        player?.release()
        super.onDestroy()
    }
}