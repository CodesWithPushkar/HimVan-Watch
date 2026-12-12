    """
ISHT live alert: phone camera -> fire/smoke model -> Telegram alert.

Install once:
    pip install ultralytics huggingface_hub requests opencv-python

1) Phone (Android): install "IP Webcam", tap "Start server". It shows an address like http://192.168.1.5:8080
   Your snapshot URL is then:  http://192.168.1.5:8080/shot.jpg
   (iPhone: use any app that gives an http video/snapshot address and pass that URL.)

2) Telegram: message @BotFather -> /newbot -> copy the token.
   Send any message to your new bot, then run:
       python isht_alert.py --token YOUR_TOKEN --get-chat-id

3) Check Telegram works:
       python isht_alert.py --token YOUR_TOKEN --chat YOUR_CHAT_ID --send-test

4) Try the detector on a photo, nothing is sent:
       python isht_alert.py --source some_photo.jpg --dry-run

   Tile scanning: the camera view is cut into 20 tiles (5 x 4). Each tile is zoomed and checked one by one,
   then it starts again from tile 1. Change with --grid 5x4. Use --show to watch it on screen.

5) Go live:
       python isht_alert.py --source http://192.168.1.5:8080/shot.jpg --token YOUR_TOKEN --chat YOUR_CHAT_ID
"""
import argparse
import time
from datetime import datetime

import cv2
import numpy as np
import requests


class Confirmer:
    """Alert only after N detections in a row, then stay quiet for a cooldown."""

    def __init__(self, need=3, cooldown=120):
        self.need, self.cooldown = need, cooldown
        self.hits, self.last_alert = 0, float("-inf")

    def update(self, detected, now=None):
        now = time.time() if now is None else now
        self.hits = self.hits + 1 if detected else 0
        if self.hits >= self.need and now - self.last_alert >= self.cooldown:
            self.last_alert = now
            return True
        return False


def make_tiles(w, h, cols=5, rows=4, overlap=0.10):
    """Cut the frame into cols x rows tiles (left to right, top to bottom), slightly overlapping
    so a fire sitting on a tile edge is not cut in half."""
    tw, th = w / cols, h / rows
    ox, oy = tw * overlap, th * overlap
    tiles = []
    for r in range(rows):
        for c in range(cols):
            tiles.append((int(max(0, c * tw - ox)), int(max(0, r * th - oy)),
                          int(min(w, (c + 1) * tw + ox)), int(min(h, (r + 1) * th + oy))))
    return tiles


def detect_tile(model, frame, tile, conf, zoom_size=640):
    """Crop one tile, let the model look at it zoomed in, return detections in FULL-frame pixels."""
    x0, y0, x1, y1 = tile
    r = model(frame[y0:y1, x0:x1], conf=conf, imgsz=zoom_size, verbose=False)[0]
    out = []
    for b in r.boxes:
        bx0, by0, bx1, by1 = [float(v) for v in b.xyxy[0]]
        out.append((r.names[int(b.cls)], float(b.conf), (int(bx0 + x0), int(by0 + y0), int(bx1 + x0), int(by1 + y0))))
    return out


def draw(frame, tile, found, tile_no, total):
    img = frame.copy()
    x0, y0, x1, y1 = tile
    cv2.rectangle(img, (x0, y0), (x1, y1), (255, 200, 0), 1)
    cv2.putText(img, f"tile {tile_no}/{total}", (x0 + 4, y0 + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 200, 0), 1)
    for name, c, (bx0, by0, bx1, by1) in found:
        col = (0, 90, 255) if name == "fire" else (0, 200, 255)
        cv2.rectangle(img, (bx0, by0), (bx1, by1), col, 2)
        cv2.putText(img, f"{name} {c:.0%}", (bx0, max(14, by0 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    return img


def read_frame(source):
    """Return a BGR frame from a snapshot URL, a video URL, a webcam index, or an image file."""
    if isinstance(source, str) and source.startswith("http") and source.lower().split("?")[0].endswith((".jpg", ".jpeg")):
        data = requests.get(source, timeout=8).content
        return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if isinstance(source, str) and source.lower().endswith((".jpg", ".jpeg", ".png")):
        return cv2.imread(source)
    cap = cv2.VideoCapture(int(source) if str(source).isdigit() else source)
    ok, frame = cap.read()
    cap.release()
    return frame if ok else None


def telegram_photo(token, chat, frame, caption):
    ok, buf = cv2.imencode(".jpg", frame)
    r = requests.post(
        f"https://api.telegram.org/bot{token}/sendPhoto",
        data={"chat_id": chat, "caption": caption},
        files={"photo": ("alert.jpg", buf.tobytes())},
        timeout=20,
    )
    r.raise_for_status()


def get_chat_id(token):
    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15).json()
    chats = {u["message"]["chat"]["id"] for u in r.get("result", []) if "message" in u}
    print("Chat id(s):", chats or "none yet. Send your bot a message first, then run this again.")


def load_model(path):
    from ultralytics import YOLO
    if path:
        return YOLO(path)
    from huggingface_hub import hf_hub_download
    return YOLO(hf_hub_download(repo_id="rabahdev/fire-smoke-yolov8n", filename="best.pt"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", help="snapshot URL, video URL, image file, or 0 for webcam")
    p.add_argument("--token"), p.add_argument("--chat")
    p.add_argument("--model", help="your own best.pt (default: the pretrained D-Fire model)")
    p.add_argument("--conf", type=float, default=0.40, help="min confidence per detection")
    p.add_argument("--confirm", type=int, default=3, help="detections in a row before alerting")
    p.add_argument("--cooldown", type=int, default=120, help="seconds between alerts")
    p.add_argument("--interval", type=float, default=0.7, help="seconds between tiles")
    p.add_argument("--grid", default="5x4", help="tiles across x down, 5x4 = 20 tiles")
    p.add_argument("--show", action="store_true", help="show a live window with the scan")
    p.add_argument("--camera-name", default="Valley camera 1")
    p.add_argument("--dry-run", action="store_true", help="print alerts instead of sending")
    p.add_argument("--get-chat-id", action="store_true")
    p.add_argument("--send-test", action="store_true")
    a = p.parse_args()

    if a.get_chat_id:
        return get_chat_id(a.token)
    if a.send_test:
        blank = np.full((240, 640, 3), 30, np.uint8)
        cv2.putText(blank, "ISHT test alert", (150, 135), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        telegram_photo(a.token, a.chat, blank, "ISHT: Telegram connection works.")
        return print("Test message sent.")
    if not a.source:
        return p.error("--source is required")

    model = load_model(a.model)
    cols, rows = [int(v) for v in a.grid.lower().split("x")]
    conf = Confirmer(1, a.cooldown)          # only used for the pause between alerts
    single = a.source.lower().endswith((".jpg", ".jpeg", ".png")) and not a.source.startswith("http")
    idx = 0
    print(f"ISHT scanning {a.source} in {cols * rows} tiles ({a.grid}). Alert after {a.confirm} confirmations on the same tile.")

    while True:
        try:
            frame = read_frame(a.source)
            if frame is None:
                print("No frame. Check the phone address and Wi-Fi."); time.sleep(3); continue
            h, w = frame.shape[:2]
            tiles = make_tiles(w, h, cols, rows)
            idx %= len(tiles)
            tile = tiles[idx]
            found = detect_tile(model, frame, tile, a.conf)
            stamp = datetime.now().strftime("%H:%M:%S")
            print(f"{stamp}  tile {idx + 1:>2}/{len(tiles)}  " + (f"DETECTED {[(n, round(c, 2)) for n, c, _ in found]}" if found else "clear"))

            if found:
                # lock on this tile and re-check fresh frames before raising an alarm
                hits, last_found, last_frame = 1, found, frame
                while hits < a.confirm and not single:
                    time.sleep(0.5)
                    f2 = read_frame(a.source)
                    if f2 is None:
                        break
                    again = detect_tile(model, f2, tile, a.conf)
                    if not again:
                        break
                    hits, last_found, last_frame = hits + 1, again, f2
                    print(f"{datetime.now():%H:%M:%S}  tile {idx + 1:>2}  confirm {hits}/{a.confirm}")
                if hits >= a.confirm or single:
                    if conf.update(True):
                        best = max(c for _, c, _ in last_found)
                        kinds = ", ".join(sorted({n for n, _, _ in last_found}))
                        text = (f"ISHT ALERT: {kinds} detected\n{a.camera_name} · tile {idx + 1}/{len(tiles)} · {stamp}\n"
                                f"Confidence {best:.0%}\nNeeds verification: check the photo, then send a drone.")
                        img = draw(last_frame, tile, last_found, idx + 1, len(tiles))
                        if a.dry_run:
                            print("--- ALERT (dry run) ---\n" + text)
                        else:
                            telegram_photo(a.token, a.chat, img, text)
                            print("Alert sent to Telegram.")
                else:
                    print("Not confirmed, moving on.")

            if a.show:
                cv2.imshow("ISHT scan", draw(frame, tile, found, idx + 1, len(tiles)))
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    return
        except requests.RequestException as e:
            print("Network problem:", e); time.sleep(3); continue

        idx += 1
        if single:
            if idx >= cols * rows:
                return
            continue
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
