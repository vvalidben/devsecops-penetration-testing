"""Produit la démonstration vidéo de 120 secondes à partir du storyboard.

Les durées, les écrans et la narration sont lus dans storyboard_demo_120s.md.
Les écrans sont les rendus des preuves archivées (figures/*.png).
La voix est la synthèse vocale Windows française (Hortense) ; --no-tts produit
une version muette sous-titrée pour enregistrer sa propre narration.

Usage, depuis la racine du dépôt :
    python deliverables/sprint5/video/make_video.py [--no-tts]
Prérequis : Pillow, ffmpeg dans le PATH, Windows pour la voix.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
FIG = PKG / "figures"
STORY = PKG / "storyboard_demo_120s.md"
OUT = HERE / "demo_120s.mp4"
FONTS = Path("C:/Windows/Fonts")
W, H = 1920, 1080
NAVY = (23, 50, 77)
DARK = (14, 22, 33)
TEAL = (15, 118, 110)
WHITE = (250, 250, 250)
SOFT = (190, 205, 220)
RED = (220, 90, 80)

LABELS = [
    "", "Architecture du laboratoire", "Attaque 1 · pipeline empoisonné (CICD-SEC-4)",
    "Constats · secrets et code", "Constats · image et socket Docker", "Remédiation",
    "Validation négative", "Validation positive", "",
]

# Prononciation pour la synthèse vocale uniquement (les sous-titres gardent l'orthographe).
SAY = {
    "CI/CD": "CI CD", "Gitea": "Guitéa", "Gitleaks": "Guitlix", "Semgrep": "Semm-grèppe",
    "Trivy": "Trivi", "Jenkins": "Djènkinss", "Flask": "Flasque", "root": "route",
    "DinD": "Docker in Docker", "digest": "daïdjeste", "release": "rilize", "SQL": "S Q L",
    "commit": "comite", "build": "bilde", "Docker": "Dockeur", "pipeline": "païpelaïne",
}


def font(name: str, size: int):
    return ImageFont.truetype(str(FONTS / name), size)


def parse_story():
    rows = re.findall(r"^\| \*\*(\d+):(\d+)\u2013(\d+):(\d+)\*\* \| (\d+) s \| (.*?) \| « (.*?) » \|$",
                      STORY.read_text(encoding="utf-8"), re.M)
    segs = []
    for m1, s1, m2, s2, dur, screen, text in rows:
        start, end = int(m1) * 60 + int(s1), int(m2) * 60 + int(s2)
        assert end - start == int(dur)
        segs.append({"start": start, "dur": int(dur), "images": re.findall(r"\d\d_[a-z_]+\.png", screen), "text": text})
    assert len(segs) == 9 and segs[-1]["start"] + segs[-1]["dur"] == 120
    return segs


def chrome(img, label, text, progress):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=NAVY)
    d.text((48, 26), label, font=font("segoeuib.ttf", 38), fill=WHITE)
    badge = "Exécutions enregistrées — 18/11/2026"
    bf = font("segoeui.ttf", 26)
    bw = d.textlength(badge, font=bf)
    d.rounded_rectangle([W - bw - 84, 24, W - 40, 72], radius=10, fill=TEAL)
    d.text((W - bw - 62, 30), badge, font=bf, fill=WHITE)
    d.rectangle([0, 930, W, H], fill=DARK)
    sf = font("segoeui.ttf", 36)
    lines = textwrap.wrap(text, 88)[:2]
    for i, line in enumerate(lines):
        lw = d.textlength(line, font=sf)
        d.text(((W - lw) / 2, 950 + i * 50 if len(lines) > 1 else 975), line, font=sf, fill=WHITE)
    d.rectangle([0, H - 8, int(W * progress), H], fill=TEAL)


def evidence_frame(path, label, text, progress):
    img = Image.new("RGB", (W, H), (32, 38, 48))
    shot = Image.open(path).convert("RGB")
    box_w, box_h = W - 120, 930 - 96 - 50
    scale = min(box_w / shot.width, box_h / shot.height)
    shot = shot.resize((int(shot.width * scale), int(shot.height * scale)), Image.LANCZOS)
    img.paste(shot, ((W - shot.width) // 2, 96 + 25 + (box_h - shot.height) // 2))
    chrome(img, label, text, progress)
    return img


def title_frame(text):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)

    def center(t, y, f, fill=WHITE):
        d.text(((W - d.textlength(t, font=f)) / 2, y), t, font=f, fill=fill)

    center("EMSI — Cycle ingénieur 5CIR · Ethical Hacking & Pentesting · Sujet 9", 150, font("segoeui.ttf", 34), SOFT)
    center("DevSecOps Penetration Testing", 250, font("segoeuib.ttf", 92))
    center("Audit avancé d'une infrastructure CI/CD", 370, font("segoeui.ttf", 56))
    boxes = ["Gitea · dépôt", "Jenkins · CI", "Registre · images", "Flask · cible"]
    bf = font("segoeuib.ttf", 32)
    x0, bw, gap = 190, 330, 90
    for i, b in enumerate(boxes):
        x = x0 + i * (bw + gap)
        d.rounded_rectangle([x, 560, x + bw, 660], radius=14, outline=WHITE, width=3, fill=(30, 66, 100))
        d.text((x + (bw - d.textlength(b, font=bf)) / 2, 592), b, font=bf, fill=WHITE)
        if i < 3:
            d.line([x + bw + 10, 610, x + bw + gap - 14, 610], fill=TEAL, width=6)
            d.polygon([(x + bw + gap - 10, 610), (x + bw + gap - 28, 598), (x + bw + gap - 28, 622)], fill=TEAL)
    center("Laboratoire local · données et secrets factices · mesures du 18 novembre 2026", 740, font("segoeui.ttf", 30), SOFT)
    chrome_bottom(img, text, 0.0)
    return img


def end_frame(text):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.text((140, 120), "Chaîne d'attaque coupée", font=font("segoeuib.ttf", 72), fill=WHITE)
    items = [
        ("Branche non revue → secret", "pipeline administré, secret limité à la release"),
        ("Socket Docker hôte", "agent non-root, DinD rootless en TLS"),
        ("Secrets, SQLi, 4 000 vulnérabilités", "Gitleaks, Semgrep, Trivy bloquants"),
        ("Registre anonyme", "TLS authentifié, déploiement par digest"),
    ]
    f1, f2 = font("segoeuib.ttf", 38), font("segoeui.ttf", 38)
    for i, (a, b) in enumerate(items):
        y = 270 + i * 115
        d.text((160, y), a, font=f1, fill=(255, 160, 150))
        d.text((900, y), "→  " + b, font=f2, fill=WHITE)
    d.text((160, 760), "Limite : le conteneur DinD externe reste privilégié.", font=font("segoeuii.ttf", 36), fill=SOFT)
    chrome_bottom(img, text, 1.0)
    return img


def chrome_bottom(img, text, progress):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 930, W, H], fill=DARK)
    sf = font("segoeui.ttf", 36)
    lines = textwrap.wrap(text, 88)[:2]
    for i, line in enumerate(lines):
        d.text(((W - d.textlength(line, font=sf)) / 2, 950 + i * 50 if len(lines) > 1 else 975), line, font=sf, fill=WHITE)
    d.rectangle([0, H - 8, int(W * progress), H], fill=TEAL)


def speak(text, wav, rate):
    for k, v in SAY.items():
        text = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", v, text)
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$v=$s.GetInstalledVoices()|?{$_.VoiceInfo.Culture.Name -eq 'fr-FR'}|select -First 1;"
        "if(-not $v){throw 'Aucune voix fr-FR installée'};"
        "$s.SelectVoice($v.VoiceInfo.Name);"
        f"$s.Rate={rate};"
        "$f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono);"
        f"$s.SetOutputToWaveFile('{wav}',$f);"
        "$s.Speak($env:TTS_TEXT);$s.Dispose()"
    )
    env = dict(__import__("os").environ, TTS_TEXT=text)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, env=env)
    with wave.open(str(wav)) as w:
        return w.getnframes() / w.getframerate()


def build_audio(segs, tmp):
    out = tmp / "narration.wav"
    rate_hz, lead = 22050, 0.35
    frames = bytearray()
    for i, seg in enumerate(segs):
        wav = tmp / f"seg{i}.wav"
        rate = 0
        length = speak(seg["text"], wav, rate)
        while length > seg["dur"] - lead - 0.3 and rate < 6:
            rate += 1
            length = speak(seg["text"], wav, rate)
        print(f"  segment {i + 1}: {length:.1f} s de voix / {seg['dur']} s (vitesse {rate})")
        with wave.open(str(wav)) as w:
            data = w.readframes(w.getnframes())
        total = int(seg["dur"] * rate_hz) * 2
        chunk = bytes(int(lead * rate_hz) * 2) + data
        frames += chunk[:total] + bytes(max(0, total - len(chunk)))
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate_hz)
        w.writeframes(bytes(frames))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-tts", action="store_true", help="vidéo muette avec sous-titres")
    args = ap.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg introuvable dans le PATH")
    segs = parse_story()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        listing = []
        for i, seg in enumerate(segs):
            if i == 0:
                shots = [(title_frame(seg["text"]), seg["dur"])]
            elif i == len(segs) - 1:
                shots = [(end_frame(seg["text"]), seg["dur"])]
            else:
                n = len(seg["images"])
                shots = [(evidence_frame(FIG / im, LABELS[i], seg["text"], (seg["start"] + k * seg["dur"] / n) / 120),
                          seg["dur"] / n) for k, im in enumerate(seg["images"])]
            for k, (img, dur) in enumerate(shots):
                path = tmp / f"f{i:02d}_{k}.png"
                img.save(path)
                listing.append((path, dur))
        concat = tmp / "frames.txt"
        lines = [f"file '{p.as_posix()}'\nduration {d:.3f}" for p, d in listing]
        concat.write_text("\n".join(lines) + f"\nfile '{listing[-1][0].as_posix()}'\n", encoding="utf-8")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat)]
        if not args.no_tts:
            print("Synthèse vocale :")
            cmd += ["-i", str(build_audio(segs, tmp))]
        cmd += ["-vf", "fps=30,format=yuv420p,fade=t=in:st=0:d=0.6,fade=t=out:st=119.3:d=0.7",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-t", "120"]
        if not args.no_tts:
            cmd += ["-c:a", "aac", "-b:a", "128k", "-af", "afade=t=out:st=119.3:d=0.7"]
        cmd += ["-movflags", "+faststart", str(OUT)]
        subprocess.run(cmd, check=True)
    print(OUT)


if __name__ == "__main__":
    main()
