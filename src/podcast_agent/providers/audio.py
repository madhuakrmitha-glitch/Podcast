import asyncio
import json
from pathlib import Path


class FFmpegAudioProvider:
    def __init__(self, binary: str = "ffmpeg"):
        self.binary = binary

    async def _run(self, *args: str) -> bytes:
        proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, stderr = await proc.communicate()
        if proc.returncode:
            raise RuntimeError(stderr.decode(errors="replace"))
        return stdout

    async def duration(self, path: Path) -> float:
        probe = "ffprobe" if self.binary == "ffmpeg" else str(Path(self.binary).with_name("ffprobe"))
        raw = await self._run(probe, "-v", "quiet", "-show_entries", "format=duration", "-of", "json", str(path))
        return float(json.loads(raw)["format"]["duration"])

    async def render(self, segments: list[Path], output: Path, pause_ms: int) -> Path:
        if not segments:
            raise ValueError("at least one audio segment is required")
        output.parent.mkdir(parents=True, exist_ok=True)
        inputs: list[str] = []
        labels: list[str] = []
        input_index = 0
        for i, path in enumerate(segments):
            inputs += ["-i", str(path)]
            labels.append(f"[{input_index}:a]")
            input_index += 1
            if i < len(segments) - 1 and pause_ms:
                inputs += ["-f", "lavfi", "-t", str(pause_ms / 1000), "-i", "anullsrc=r=24000:cl=mono"]
                labels.append(f"[{input_index}:a]")
                input_index += 1
        chain = "".join(labels) + f"concat=n={len(labels)}:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
        await self._run(self.binary, "-y", *inputs, "-filter_complex", chain, "-map", "[out]", "-codec:a", "libmp3lame", "-b:a", "192k", str(output))
        return output
