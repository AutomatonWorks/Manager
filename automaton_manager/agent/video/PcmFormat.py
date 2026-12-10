"""What the PC's speakers play, as the loopback capture reads it: Windows' shared-mode mix format, usually 32-bit
float stereo at 48 kHz but whatever the output device is set to. Free of av and ctypes, so the Linux tests read it."""

from __future__ import annotations

from dataclasses import dataclass

WAVE_FORMAT_PCM = 1
WAVE_FORMAT_IEEE_FLOAT = 3
WAVE_FORMAT_EXTENSIBLE = 0xFFFE
# av's channel layout by the number of channels Windows mixes to
LAYOUTS = {1: "mono", 2: "stereo", 3: "2.1", 4: "quad", 5: "5.0", 6: "5.1", 7: "6.1", 8: "7.1"}


class UnsupportedFormat(ValueError):
    pass


@dataclass(frozen=True)
class PcmFormat:
    rate: int
    channels: int
    # av's packed sample format: flt, s16 or s32
    sampleFormat: str

    @property
    def blockAlign(self) -> int:
        """Bytes per sample frame, every channel included."""
        return self.channels * (2 if (self.sampleFormat == "s16") else 4)

    @property
    def layout(self) -> str:
        return LAYOUTS[self.channels]


def FromWaveFormat(tag: int, channels: int, rate: int, bits: int, subTag: int) -> PcmFormat:
    """A WAVEFORMATEX(TENSIBLE): `subTag` is the first field of an extensible format's SubFormat GUID, which holds
    the plain format tag (KSDATAFORMAT_SUBTYPE_PCM / _IEEE_FLOAT)."""
    if channels not in LAYOUTS:
        raise UnsupportedFormat(f"the speakers' {channels} channels are not supported")
    kind = subTag if (tag == WAVE_FORMAT_EXTENSIBLE) else tag
    if (kind == WAVE_FORMAT_IEEE_FLOAT) and (bits == 32):
        return PcmFormat(rate, channels, "flt")
    if (kind == WAVE_FORMAT_PCM) and (bits in (16, 32)):
        return PcmFormat(rate, channels, f"s{bits}")
    raise UnsupportedFormat(f"the speakers' format is not supported (tag {kind}, {bits} bits)")
