"""The two ways a game window is captured, both FFmpeg devices opened in this process through PyAV and both handing
out NV12 frames already scaled to the stream's size:

- Desktop Duplication (the lavfi filter ddagrab): keeps up at any frame rate, but Windows allows only 4 sessions at
  once, shared with other apps (Sunshine, Discord, the NVIDIA overlay).
- GDI (the gdigrab device): always there, much slower on big windows.

A source is opened, read and closed on the capture thread only. Its container is closed on every way out.
"""

from __future__ import annotations

import av

from automaton_manager.agent.video.CaptureTargets import Region


class CaptureEnded(Exception):
    """The device stopped handing out frames."""


class _ContainerSource:
    def __init__(self, container: av.container.InputContainer) -> None:
        self._container = container
        self._frames = container.decode(video=0)

    def NextFrame(self) -> av.VideoFrame:
        """Blocks until the device's next frame, about 1/fps."""
        frame = next(self._frames, None)
        if frame is None:
            raise CaptureEnded("the capture device stopped")
        return self._Converted(frame)

    def _Converted(self, frame: av.VideoFrame) -> av.VideoFrame:
        return frame

    def Close(self) -> None:
        self._container.close()


class DesktopDuplication(_ContainerSource):
    """`region` is (left, top, width, height) on monitor `output` (Dxgi.Outputs' index)."""

    def __init__(self, output: int, region: Region, fps: int, size: tuple[int, int]) -> None:
        left, top, width, height = region
        graph = (f"ddagrab=output_idx={output}:framerate={fps}:draw_mouse=0"
                 f":offset_x={left}:offset_y={top}:video_size={width}x{height},"
                 f"hwdownload,format=bgra,scale={size[0]}:{size[1]},format=nv12")
        super().__init__(av.open(graph, format="lavfi"))


class GdiCapture(_ContainerSource):
    """`region` is (left, top, width, height) in desktop coordinates."""

    def __init__(self, region: Region, fps: int, size: tuple[int, int]) -> None:
        left, top, width, height = region
        options = {"framerate": str(fps), "offset_x": str(left), "offset_y": str(top),
                   "video_size": f"{width}x{height}", "draw_mouse": "0"}
        self._size = size
        super().__init__(av.open("desktop", format="gdigrab", options=options))

    def _Converted(self, frame: av.VideoFrame) -> av.VideoFrame:
        return frame.reformat(width=self._size[0], height=self._size[1], format="nv12")
