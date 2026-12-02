# cut_shorts_v.py (2 Dec 2026, runs on GitHub): vertical Shorts built from REAL 9:16 clips (owner: "Shorts need vertical clips").
# job json (R2): {"master": key, "out": prefix, "end_png": key,
#   "shorts": [{"name", "start", "end", "title": png_key, "timeline": [{"t": rel_start, "L": len, "key": r2_key, "at": in_point, "vert": bool}]}]}
# vert clips fill 1080x1920; anything else (cards, maps, clips without a vertical version) = centred 16:9 over its own blurred copy.
# Audio = the long video's final mix for that time range (voice + music + clip sound). Title PNG on top, end card last 4 s, moving watermark.
import json, os, sys, subprocess, boto3
from botocore.config import Config
S = boto3.client("s3", endpoint_url=os.environ["CF_R2_ENDPOINT"], aws_access_key_id=os.environ["CF_R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["CF_R2_SECRET_ACCESS_KEY"],
                 region_name="auto", config=Config(signature_version="s3v4"))
B = "eduorbex-media"; FF = "./ff/ffmpeg"; J = json.loads(S.get_object(Bucket=B, Key=sys.argv[1])["Body"].read())
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
S.download_file(B, J["master"], "master.mp4"); S.download_file(B, J["end_png"], "end.png"); os.makedirs("in", exist_ok=True)
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print("FAILED", " ".join(cmd)[:200], r.stderr[-700:]); sys.exit(1)
for s in J["shorts"]:
    d = s["end"] - s["start"]; S.download_file(B, s["title"], "title.png"); parts = []
    for i, it in enumerate(s["timeline"]):
        ext = os.path.splitext(it["key"])[1]; f = f"in/{abs(hash(it['key']))}{ext}"
        if not os.path.exists(f): S.download_file(B, it["key"], f)
        o = f"part_{i:03d}.mp4"; L = max(0.2, it["L"])
        src = (["-loop", "1", "-t", f"{L:.3f}", "-i", f] if ext in (".png", ".jpg") else ["-stream_loop", "-1", "-ss", f"{it.get('at', 0):.3f}", "-t", f"{L:.3f}", "-i", f])
        vf = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30" if it.get("vert") else
              "split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=28:3,eq=brightness=-0.18[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2,setsar=1,fps=30")
        run([FF, "-y", "-loglevel", "error"] + src + ["-filter_complex", "[0:v]" + vf + "[v]", "-map", "[v]", "-t", f"{L:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", o])
        parts.append(o)
    open("list.txt", "w").write("".join(f"file '{p}'\n" for p in parts))
    run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "body.mp4"])
    wm = ("drawtext=fontfile=%s:text='Dileep Explains':fontcolor=white@0.35:fontsize=46:"
          "x='(w-tw)/2+(w/2-tw/2-40)*sin(t/3.1)':y='h*0.30+h*0.40*(0.5+0.5*sin(t/4.7))'" % FONT)
    fc = (f"[0:v][1:v]overlay=0:150[v2];[v2][2:v]overlay=0:1330:enable='gte(t,{d-4:.2f})'[v3];[v3]{wm},fade=t=in:st=0:d=0.3,fade=t=out:st={d-0.4:.2f}:d=0.4[v];"
          f"[3:a]afade=t=in:st=0:d=0.3,afade=t=out:st={d-0.5:.2f}:d=0.5[aud]")
    out = s["name"] + ".mp4"
    run([FF, "-y", "-loglevel", "error", "-i", "body.mp4", "-i", "title.png", "-i", "end.png", "-ss", f"{s['start']:.3f}", "-t", f"{d:.3f}", "-i", "master.mp4",
         "-filter_complex", fc, "-map", "[v]", "-map", "[aud]", "-t", f"{d:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    S.upload_file(out, B, J["out"] + out); print("done", s["name"], f"{d:.1f}s", sum(1 for x in s["timeline"] if x.get("vert")), "vertical of", len(s["timeline"]), flush=True)
    for p in parts: os.remove(p)
