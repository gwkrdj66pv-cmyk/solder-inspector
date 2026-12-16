"""Live comparison with user-labelled examples of three classes; not a trained defect detector."""
from pathlib import Path
import time

BASE = Path(__file__).resolve().parent


CLASSES = (('ideal', 'Ideal'), ('drop', 'Drop'), ('bridge', 'Bridge'))


def find_examples(folder):
    groups = []
    for key, _ in CLASSES:
        paths = sorted(p for p in folder.glob(f'{key}_*')
                       if p.is_file() and p.suffix.lower() in {'.jpg', '.jpeg', '.png', '.bmp'})
        if not paths:
            raise FileNotFoundError(f'Нет примеров класса {key} в {folder}')
        groups.append(paths)
    return groups


def decide(scores):
    best, second = sorted(range(len(CLASSES)), key=scores.__getitem__, reverse=True)[:2]
    if scores[best] - scores[second] < 0.03:
        return 'UNCERTAIN - similar scores'
    return 'More similar: ' + CLASSES[best][1].upper()


def main(camera_index=0):
    import cv2
    import numpy as np
    import torch
    from PIL import Image, ImageOps
    from torchvision.models import mobilenet_v3_small, MobileNet_V3_Small_Weights

    groups = find_examples(BASE/'examples')
    print('Примеры: ' + ', '.join(f'{label}: {len(paths)}' for (_, label), paths in zip(CLASSES, groups)), flush=True)
    print('Загружаем MobileNet. При первом запуске нужен интернет.', flush=True)
    weights = MobileNet_V3_Small_Weights.DEFAULT
    transform = weights.transforms()
    model = mobilenet_v3_small(weights=weights).eval()

    def embed(image):
        x = transform(image).unsqueeze(0)
        with torch.inference_mode():
            out = model.avgpool(model.features(x)).flatten(1)
            return torch.nn.functional.normalize(out, dim=1)

    refs = []
    for paths in groups:
        vectors = []
        for p in paths:
            with Image.open(p) as im:
                vectors.append(embed(ImageOps.exif_transpose(im).convert('RGB')))
        refs.append(torch.cat(vectors))
    print(f'Открываем камеру с номером {camera_index}', flush=True)
    cap = cv2.VideoCapture(camera_index, cv2.CAP_AVFOUNDATION)
    try:
        if not cap.isOpened():
            raise RuntimeError('Камера не открылась. Закрой camera.py и другие приложения с камерой. Проверь разрешение камеры для Терминала в настройках macOS.')
        print('Покажи участок пайки внутри рамки. Анализируется только рамка.', flush=True)
        print('q — выход; + / - — размер рамки. Фото и видео не сохраняются.', flush=True)
        print('Это сходство с образцами, НЕ диагностика и НЕ вероятность дефекта.', flush=True)
        size = 0.70
        label = 'Waiting for first frame'
        scores = None
        last = -float('inf')
        title = 'Solder Inspector LIVE'
        cv2.namedWindow(title, cv2.WINDOW_NORMAL)
        cached = None
        received_at = None
        result_at = None
        print('0 / 1 — переключить камеру. При отсутствии кадров результат НЕ обновляется.', flush=True)
        while True:
            ok, incoming = cap.read()
            fresh = ok and incoming is not None and incoming.size > 0
            now = time.monotonic()
            if fresh:
                cached = incoming.copy()
                received_at = now
            frame = cached.copy() if cached is not None else np.zeros((480, 900, 3), dtype=np.uint8)
            h, w = frame.shape[:2]
            edge = max(1, int(min(h, w) * size))
            x, y = (w-edge)//2, (h-edge)//2
            # Never analyse the cached frame as if it were a new capture.
            if fresh and now - last >= 0.7:
                roi = incoming[y:y+edge, x:x+edge]
                features = embed(Image.fromarray(cv2.cvtColor(roi, cv2.COLOR_BGR2RGB)))
                scores = [(features @ group.T).max().item() for group in refs]
                label = decide(scores)
                result_at = received_at
                last = time.monotonic()
            now = time.monotonic()
            cv2.rectangle(frame, (x,y), (x+edge,y+edge), (255,255,255), 2)
            if received_at is None:
                state = f'Camera {camera_index}: waiting for FIRST frame'
            elif not fresh:
                state = f'NO NEW FRAME: cached image age {now-received_at:.1f}s'
            else:
                state = f'Camera {camera_index}: frame received'
            lines = ['DEMO: similarity, NOT defect detection', state]
            if scores is not None:
                lines += [('PREVIOUS RESULT: ' if not fresh else '') + label,
                          ' | '.join(f'{name} {score:.3f}' for (_, name), score in zip(CLASSES, scores)),
                          f'Result source frame age: {now-result_at:.1f}s']
            else:
                lines.append('No comparison result yet')
            lines += ['0/1: camera | q: quit | +/-: box size']
            for i, line in enumerate(lines):
                pos = (10, 25 + i*24)
                scale = max(0.25, min(0.56, w / 1250))
                cv2.putText(frame, line, pos, cv2.FONT_HERSHEY_SIMPLEX, scale, (0,0,0), 3, cv2.LINE_AA)
                cv2.putText(frame, line, pos, cv2.FONT_HERSHEY_SIMPLEX, scale, (255,255,255), 1, cv2.LINE_AA)
            cv2.imshow(title, frame)
            key = cv2.waitKey(30) & 0xff
            if key in (ord('q'), ord('Q'), 27):
                break
            if key in (ord('0'), ord('1')):
                cap.release()
                camera_index = int(chr(key))
                cap = cv2.VideoCapture(camera_index, cv2.CAP_AVFOUNDATION)
                print(f'Открываем камеру с номером {camera_index}', flush=True)
                cached = None
                received_at = result_at = None
                scores = None
                last = -float('inf')
            if key in (ord('+'), ord('='), ord('-')):
                size = min(1.0, size + 0.1) if key != ord('-') else max(0.2, size - 0.1)
                scores = None
                result_at = None
                last = -float('inf')
            if cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Live solder image similarity demo')
    parser.add_argument('--camera', type=int, default=0, help='Camera index: 0, 1, 2...')
    args = parser.parse_args()
    try:
        main(args.camera)
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        print(f'Ошибка: {exc}', flush=True)
        raise SystemExit(1)
