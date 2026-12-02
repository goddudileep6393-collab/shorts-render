# cut_shorts.py (2 Dec 2026, runs on GitHub): vertical 9:16 Shorts cut from a finished long video in R2.
# job json (R2): {"master": key, "out": prefix, "shorts": [{"name", "start", "end", "title": png_key}], "end_png": key}
# Look: blurred full-bleed background, 16:9 video centred, Telugu title PNG on top, end card the last 4 s, MOVING semi-transparent channel watermark (owner rule 26 Nov).
import json, os, sys, subprocess, boto3
from botocore.config import Config
S = boto3.client("s3", endpoint_url=os.environ["CF_R2_ENDPOINT"], aws_access_key_id=os.environ["CF_R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["CF_R2_SECRET_ACCESS_KEY"],
                 region_name="auto", config=Config(signature_version="s3v4"))
B = "eduorbex-media"; FF = "./ff/ffmpeg"; J = json.loads(S.get_object(Bucket=B, Key=sys.argv[1])["Body"].read())
S.download_file(B, J["master"], "master.mp4"); S.download_file(B, J["end_png"], "end.png")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
for s in J["shorts"]:
    S.download_file(B, s["title"], "title.png"); d = s["end"] - s["start"]
    wm = ("drawtext=fontfile=%s:text='Dileep Explains':fontcolor=white@0.35:fontsize=46:"
          "x='(w-tw)/2+(w/2-tw/2-40)*sin(t/3.1)':y='h*0.30+h*0.40*(0.5+0.5*sin(t/4.7))'" % FONT)
    fc = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=28:3,eq=brightness=-0.18[bg];"
          "[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2[v1];[v1][1:v]overlay=0:150[v2];"
          f"[v2][2:v]overlay=0:1330:enable='gte(t,{d-4:.2f})'[v3];[v3]{wm},fade=t=in:st=0:d=0.3,fade=t=out:st={d-0.4:.2f}:d=0.4[v];"
          f"[0:a]afade=t=in:st=0:d=0.3,afade=t=out:st={d-0.5:.2f}:d=0.5[aud]")
    out = s["name"] + ".mp4"
    r = subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(s["start"]), "-t", f"{d:.2f}", "-i", "master.mp4", "-i", "title.png", "-i", "end.png", "-filter_complex", fc,
                        "-map", "[v]", "-map", "[aud]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", out], capture_output=True, text=True)
    if r.returncode: print("FAILED", s["name"], r.stderr[-800:]); sys.exit(1)
    S.upload_file(out, B, J["out"] + out); print("done", s["name"], f"{d:.1f}s", os.path.getsize(out) // 1024, "KB", flush=True)
