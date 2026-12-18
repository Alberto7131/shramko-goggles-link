"""H.264 Annex-B helpers for the Goggles -> PC receiver: NAL units, pictures, the picture size in an SPS.

Part of Shramko Goggles Link (AGPL-3.0-or-later).
"""

#: NAL unit types used here.
NAL_SLICE, NAL_IDR, NAL_SPS = 1, 5, 7

_HIGH_PROFILES = (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135)


def nal_units(data):
    """Each NAL unit in Annex-B bytes, from its header byte on (start codes left out)."""
    at = data.find(b'\x00\x00\x01')
    while at >= 0:
        start = at + 3
        nxt = data.find(b'\x00\x00\x01', start)
        end = len(data) if nxt < 0 else nxt
        if nxt >= 0 and end > start and data[end - 1] == 0:
            end -= 1                        # the 4-byte start code's leading zero belongs to the next unit
        if end > start:
            yield data[start:end]
        at = nxt


def pictures(unit):
    """How many H.264 pictures start in these bytes (slices that begin at macroblock 0)."""
    count, at = 0, unit.find(b'\x00\x00\x01')
    while at >= 0:
        if at + 4 < len(unit) and unit[at + 3] & 0x1f in (NAL_SLICE, NAL_IDR) and unit[at + 4] & 0x80:
            count += 1
        at = unit.find(b'\x00\x00\x01', at + 3)
    return count


def has_sps(unit):
    """True when these bytes carry a sequence parameter set (a point where a decoder or a file can start)."""
    return any(nal[0] & 0x1f == NAL_SPS for nal in nal_units(unit))


class _Bits:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def u(self, n):
        v = 0
        for _ in range(n):
            byte = self.data[self.pos >> 3]          # IndexError past the end: the caller's "not an SPS"
            v = (v << 1) | ((byte >> (7 - (self.pos & 7))) & 1)
            self.pos += 1
        return v

    def ue(self):
        zeros = 0
        while self.u(1) == 0:
            zeros += 1
            if zeros > 31:
                raise ValueError('exp-Golomb code too long')
        return (1 << zeros) - 1 + self.u(zeros)

    def se(self):
        k = self.ue()
        return (k + 1) // 2 if k & 1 else -(k // 2)


def _rbsp(payload):
    """The payload with the emulation-prevention bytes (00 00 03) taken out."""
    out, zeros = bytearray(), 0
    for b in payload:
        if zeros >= 2 and b == 3:
            zeros = 0
            continue
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def sps_size(nal):
    """(width, height) in pixels of an SPS NAL unit (header byte first), cropping applied; None if unreadable."""
    if not nal or nal[0] & 0x1f != NAL_SPS:
        return None
    try:
        b = _Bits(_rbsp(nal[1:]))
        profile = b.u(8)
        b.u(16)                             # constraint flags, level
        b.ue()                              # seq_parameter_set_id
        chroma, separate = 1, 0
        if profile in _HIGH_PROFILES:
            chroma = b.ue()
            if chroma == 3:
                separate = b.u(1)
            b.ue()                          # bit_depth_luma_minus8
            b.ue()                          # bit_depth_chroma_minus8
            b.u(1)                          # qpprime_y_zero_transform_bypass_flag
            if b.u(1):                      # seq_scaling_matrix_present_flag
                for i in range(8 if chroma != 3 else 12):
                    if b.u(1):
                        last = nxt = 8
                        for _ in range(16 if i < 6 else 64):
                            if nxt:
                                nxt = (last + b.se() + 256) % 256
                            last = nxt or last
        b.ue()                              # log2_max_frame_num_minus4
        poc = b.ue()
        if poc == 0:
            b.ue()
        elif poc == 1:
            b.u(1)
            b.se()
            b.se()
            for _ in range(b.ue()):
                b.se()
        b.ue()                              # max_num_ref_frames
        b.u(1)                              # gaps_in_frame_num_value_allowed_flag
        width = (b.ue() + 1) * 16
        map_units = b.ue() + 1
        frame_only = b.u(1)
        if not frame_only:
            b.u(1)                          # mb_adaptive_frame_field_flag
        b.u(1)                              # direct_8x8_inference_flag
        height = (2 - frame_only) * map_units * 16
        if b.u(1):                          # frame_cropping_flag
            left, right, top, bottom = b.ue(), b.ue(), b.ue(), b.ue()
            if chroma == 0 or separate:
                cx, cy = 1, 2 - frame_only
            else:
                cx = 2 if chroma in (1, 2) else 1
                cy = (2 if chroma == 1 else 1) * (2 - frame_only)
            width -= (left + right) * cx
            height -= (top + bottom) * cy
    except (IndexError, ValueError):
        return None
    if width <= 0 or height <= 0:
        return None
    return width, height


def unit_size(unit):
    """(width, height) from the first readable SPS in these Annex-B bytes, or None."""
    for nal in nal_units(unit):
        if nal[0] & 0x1f == NAL_SPS:
            size = sps_size(nal)
            if size:
                return size
    return None
