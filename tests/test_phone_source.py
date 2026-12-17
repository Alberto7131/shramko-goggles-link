"""#287 phone receiver: the encoder-requirement check on a phone's H.264 stream, no goggles.

The checker is what decides whether the phone's stream goes to the goggles as is or is
refused. These tests feed it synthetic Annex-B access units (the same NAL constants
test_annexb.py uses) and run PhoneReceiver over a synthetic stream. The negative controls
are the point: a stream that looks plausible but breaks an encoder requirement must be
refused, never passed through.
"""
import pytest

from phone_source import PhoneReceiver, PhoneStreamError, check_access_unit

SC = b'\x00\x00\x00\x01'
AUD = SC + b'\x09\xf0'                 # NAL 9, access unit delimiter
SPS = SC + b'\x67\x42\x00\x1f'         # NAL 7
PPS = SC + b'\x68\xce\x38\x80'         # NAL 8
IDR = SC + b'\x65\x88\x84\x00\x10'     # NAL 5, IDR slice
NON_IDR = SC + b'\x41\x88\x84\x00\x10'  # NAL 1, non-IDR slice


# --- the checker: good pictures pass ---

def test_keyframe_with_sps_passes():
    ok, reason = check_access_unit(AUD + SPS + PPS + IDR)
    assert ok, reason


def test_plain_frame_passes():
    ok, reason = check_access_unit(AUD + NON_IDR)
    assert ok, reason


# --- the checker: negative controls, plausible-looking but refused ---

def test_missing_aud_is_refused():
    ok, reason = check_access_unit(SPS + PPS + IDR)   # a keyframe with no leading AUD
    assert not ok and 'AUD' in reason


def test_two_slices_in_one_frame_is_refused():
    ok, reason = check_access_unit(AUD + NON_IDR + NON_IDR)
    assert not ok and 'slice' in reason


def test_keyframe_without_sps_is_refused():
    ok, reason = check_access_unit(AUD + IDR)         # an IDR that does not carry its SPS
    assert not ok and 'SPS' in reason


def test_empty_access_unit_is_refused():
    ok, reason = check_access_unit(b'')
    assert not ok


# --- pairing ---

def test_pairing_code_is_required():
    r = PhoneReceiver('CODE')
    r.pair(b'CODE\n')
    assert r.paired
    bad = PhoneReceiver('CODE')
    with pytest.raises(PhoneStreamError):
        bad.pair(b'WRONG\n')


def test_stream_before_pairing_is_refused():
    r = PhoneReceiver('CODE')
    with pytest.raises(PhoneStreamError):
        r.feed(AUD + NON_IDR)


# --- the receiver over a synthetic stream ---

def test_receiver_passes_a_good_stream():
    r = PhoneReceiver('CODE')
    r.pair(b'CODE')
    aus = r.feed(AUD + SPS + PPS + IDR + AUD + NON_IDR)
    aus += r.flush()
    assert len(aus) == 2


def test_receiver_refuses_a_stream_with_a_bad_picture():
    r = PhoneReceiver('CODE')
    r.pair(b'CODE')
    # first picture fine, second holds two slices: the trailing AUD cuts it out and the
    # receiver must stop on it rather than pass the stream on.
    with pytest.raises(PhoneStreamError):
        r.feed(AUD + SPS + PPS + IDR + AUD + NON_IDR + NON_IDR + AUD)