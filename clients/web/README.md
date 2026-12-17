# Network viewer for the phone — issue #284

The thin client half of "watch the picture on a phone over Wi-Fi". The PC receives the
Goggles 3 liveview over USB and shares it on the local network as an HLS stream; a phone
on the same Wi-Fi opens this page in Safari and plays that one stream. The phone never
talks to the goggles.

## What this is, and what it is not

- It **is** a viewer for the stream the PC shares on the local network. That is all it does.
- A **direct USB cable from the phone to the goggles is out of scope**: Apple's accessory
  protocol is closed to us, and an iPhone Cannot act as a USB device for the goggles. The
  phone only ever talks to the PC over Wi-Fi.
- It has **not been checked with real goggles yet**. The PC-side share (#280) and the
  receiver's first run on real Goggles 3 are both still ahead, so until then the viewer is
  exercised against a plain ffmpeg test stream, not against the goggles' picture.

## How to run it (no programming needed)

You need `ffmpeg` on the PC's PATH and the PC and the phone on the same Wi-Fi.

1. On the PC, in the repository folder, make a few seconds of test video and keep it
   streaming (leave this window open):

   ```
   mkdir hls-test
   ffmpeg -re -f lavfi -i testsrc2=size=1920x1080:rate=30 -c:v libx264 -bf 0 -g 30 -pix_fmt yuv420p -f hls -hls_time 1 -hls_list_size 5 -hls_flags delete_segments hls-test/live.m3u8
   ```

2. In a second window, still in the repository folder, serve the viewer and that stream:

   ```
   python clients\web\serve.py --stream hls-test
   ```

   It prints the address it is listening on. The PC's Wi-Fi address is the `IPv4 Address`
   line of `ipconfig` (something like `192.168.1.20`).

3. On the phone, open `http://<that-IPv4-address>:8080/` in **Safari**.

The page shows "waiting for a key picture…" until the first frame is up, then plays the
live edge. To play a different playlist, add it to the address, e.g.
`http://<that-IPv4-address>:8080/?src=stream/other.m3u8`.

## What is still missing (it needs a real phone)

The issue asks the pull request to name the phone model, the iOS version and the measured
delay, with no estimates. That run needs a real iPhone on the network, which the author of
this change did not have at hand — a tester with an iPhone should fill those numbers into
the pull request. Everything that can be checked without a phone is checked: the server
tests (`python -X utf8 -m pytest clients\web\test_viewer.py`) and a real ffmpeg stream
served through it.

## Safety

This client opens no USB connection and runs no command against the goggles. It is a plain
HTTP server plus a video page; a change that would make it talk to the goggles belongs in
a separate, goggles-safety-reviewed pull request.