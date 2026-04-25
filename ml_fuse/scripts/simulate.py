import time
import random

FILES = [
    "index.html", "data.csv", "main.py",
    "user_data.db", "config.ini",
    "temp.tmp", "logs.txt", "image.png",
    "video.mp4", "backup.zip", "script.sh"
]

def simulate(fs, steps=1000):
    print("Starting simulation...")

    current = random.choice(FILES)

    for i in range(steps):
        # biased pattern (IMPORTANT FIX)
        if random.random() < 0.8:
            target = current   # repeat same file (pattern)
        else:
            target = random.choice(FILES)

        if random.random() < 0.7:
            fs.read(target)
        else:
            data = b"x" * random.randint(100, 2000)
            fs.write(target, data)

        current = target

        time.sleep(0.01)

        if i % 50 == 0:
            print(f"Step {i}...")