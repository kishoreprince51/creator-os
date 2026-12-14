import os
import subprocess
import tempfile
from pathlib import Path

def health_check() -> dict:
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices().VoiceInfo.Name"], capture_output=True, text=True, timeout=30)
        voices = [v.strip() for v in r.stdout.splitlines() if v.strip()]
        return {"available": True, "provider": "windows_sapi", "voices": voices[:20]}
    except Exception as e:
        return {"available": False, "error": str(e)}


def generate(text: str, output_path: str, voice: str = None, rate: int = 0) -> str:
    """Speak text to a WAV file with Windows SAPI.

    The text is written to a UTF-8 file and read by PowerShell. It is never
    interpolated into the script, so quotes or here-string markers in the
    narration cannot change the command.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, text_path = tempfile.mkstemp(suffix=".txt", prefix="creatoros_tts_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        ps = f'''
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
{f'$s.SelectVoice("{voice}")' if voice else ''}
$s.Rate = {int(rate)}
$s.SetOutputToWaveFile("{str(out)}")
$s.Speak([System.IO.File]::ReadAllText("{text_path}", [System.Text.Encoding]::UTF8))
$s.Dispose()
'''
        r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"tts failed: {r.stderr[:500]}")
        return str(out)
    finally:
        try:
            os.remove(text_path)
        except OSError:
            pass
