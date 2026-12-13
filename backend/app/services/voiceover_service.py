import os
import subprocess
from pathlib import Path

def health_check() -> dict:
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices().VoiceInfo.Name"], capture_output=True, text=True, timeout=30)
        voices = [v.strip() for v in r.stdout.splitlines() if v.strip()]
        return {"available": True, "provider": "windows_sapi", "voices": voices[:20]}
    except Exception as e:
        return {"available": False, "error": str(e)}


def generate(text: str, output_path: str, voice: str = None, rate: int = 0) -> str:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    ps = f'''
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
{f'$s.SelectVoice("{voice}")' if voice else ''}
$s.Rate = {rate}
$s.SetOutputToWaveFile("{str(out)}")
$s.Speak(@'
{text}
'@)
$s.Dispose()
'''
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(f"tts failed: {r.stderr[:500]}")
    return str(out)
