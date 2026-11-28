import sys
import datetime
import cv2
import numpy as np


def detect_cameras():
    available = []
    for index in range(5):
        if sys.platform == "win32":
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        else:
            cap = cv2.VideoCapture(index)

        if cap.isOpened():
            ret, _ = cap.read()
            if ret:
                available.append(index)
            cap.release()
    return available


def open_camera(cam_index, width=None, height=None):
    if sys.platform == "win32":
        cap = cv2.VideoCapture(cam_index, cv2.CAP_DSHOW)
    else:
        cap = cv2.VideoCapture(cam_index)

    if width is not None and height is not None:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return cap


def apply_adjustments(frame, brightness, contrast, saturation, filter_name):
    if brightness != 0 or contrast != 1.0:
        frame = cv2.convertScaleAbs(frame, alpha=contrast, beta=brightness)

    if saturation != 1.0:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        s_channel = hsv[:, :, 1].astype(np.float32) * saturation
        hsv[:, :, 1] = np.clip(s_channel, 0, 255).astype(np.uint8)
        frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

    if filter_name == "Czarno-bialy":
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        frame = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    elif filter_name == "Negatyw":
        frame = cv2.bitwise_not(frame)
    elif filter_name == "Sepia":
        sepia_matrix = np.array([
            [0.131, 0.534, 0.272],
            [0.168, 0.686, 0.349],
            [0.189, 0.769, 0.393]
        ])
        frame = cv2.transform(frame, sepia_matrix)

    return frame


def capture_hdr(cap):
    old_auto_exp = cap.get(cv2.CAP_PROP_AUTO_EXPOSURE)
    old_exp = cap.get(cv2.CAP_PROP_EXPOSURE)
    frames = []

    try:
        if sys.platform == "win32":
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            base_exp = int(round(old_exp)) if -12 <= old_exp <= -2 else -6
            exposures = [base_exp - 2, base_exp - 1, base_exp, base_exp + 1, base_exp + 2]
            exposures = sorted(set(max(-12, min(-1, e)) for e in exposures))
        else:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
            base_exp = old_exp if old_exp > 0 else 150
            exposures = [max(1, base_exp * k) for k in (0.25, 0.5, 1.0, 2.0, 4.0)]

        for exp in exposures:
            cap.set(cv2.CAP_PROP_EXPOSURE, exp)
            # Odrzucenie starych klatek z bufora kamery USB
            for _ in range(8):
                cap.read()
            ret, frame = cap.read()
            if ret:
                frames.append(frame)
    finally:
        # Przywrócenie automatycznej ekspozycji kamery
        if sys.platform == "win32":
            restore_ae = old_auto_exp if old_auto_exp > 0.25 else 0.75
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, restore_ae)
        else:
            restore_ae = old_auto_exp if old_auto_exp in (1, 3) else 3
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, restore_ae)
        for _ in range(5):
            cap.read()

    if not frames:
        return None

    lumas = [np.mean(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)) for f in frames]
    if max(lumas) - min(lumas) < 15:
        print("[HDR] Kamera nie wspiera ręcznej ekspozycji - tworzę HDR programowo.")
        base = frames[len(frames) // 2].astype(np.float32) / 255.0
        frames = [
            np.clip((base ** g) * 255, 0, 255).astype(np.uint8)
            for g in [2.0, 1.4, 1.0, 0.65, 0.45]
        ]
    else:
        align_mtb = cv2.createAlignMTB()
        align_mtb.process(frames, frames)

    merge_mertens = cv2.createMergeMertens(1.0, 1.0, 1.0)
    hdr = merge_mertens.process(frames)

    p_low, p_high = np.percentile(hdr, (0.5, 99.5))
    if p_high > p_low:
        hdr = (hdr - p_low) / (p_high - p_low)

    hdr_8bit = np.clip(hdr * 255, 0, 255).astype(np.uint8)
    return hdr_8bit


def main():
    print("Skanowanie dostępnych kamer USB")
    cameras = detect_cameras()

    if not cameras:
        print("Nie wykryto żadnej kamery USB.")
        return

    print("Wykryte kamery:", cameras)
    while True:
        try:
            cam_index = int(input("Podaj indeks kamery do połączenia: "))
            if cam_index in cameras:
                break
            print("Nieprawidłowy indeks wybierz z listy:", cameras)
        except ValueError:
            print("Wpisz liczbę całkowitą.")

    cap = open_camera(cam_index)
    if not cap.isOpened():
        print("Błąd polaczenia z kamerą.")
        return

    resolutions = [(320, 240), (640, 480), (800, 600), (1280, 720), (1920, 1080)]

    default_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    default_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    res_idx = 1
    for idx, (w, h) in enumerate(resolutions):
        if w == default_width and h == default_height:
            res_idx = idx
            break

    brightness = 0
    contrast = 1.0
    saturation = 1.0
    filters = ["Brak", "Czarno-bialy", "Sepia", "Negatyw"]
    filter_idx = 0

    is_recording = False
    video_writer = None

    print(f"\nDomyślna rozdzielczość: {default_width}x{default_height}")
    print("STEROWANIE:")
    print("[Z] - Zapisz zdjęcie .jpg")
    print("[H] - Zapisz zdjęcie HDR .jpg")
    print("[N] - Rozpocznij / Zatrzymaj nagrywanie .avi")
    print("[W] / [S] - Jasność")
    print("[D] / [A] - Kontrast")
    print("[E] / [C] - Nasycenie")
    print("[J] / [L] - Zmiana rozdzielczości (- / +)")
    print("[F] - Zmień filtr obrazu")
    print("[R] - Resetuj parametry obrazu")
    print("[Q] lub [ESC] - wyjdz\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Utracono sygnał z kamery.")
            break

        processed_frame = apply_adjustments(
            frame, brightness, contrast, saturation, filters[filter_idx]
        )

        if is_recording and video_writer is not None:
            video_writer.write(processed_frame)

        cv2.imshow("Kamera USB Podglad", processed_frame)
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q") or key == 27:
            break

        elif key == ord("z"):
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"zdjecie_{timestamp}.jpg"
            cv2.imwrite(filename, processed_frame)
            print(f"[FOTO] Zapisano: {filename}")

        elif key == ord("h"):
            if is_recording:
                print("Zatrzymaj nagrywanie przed zrobieniem zdjęcia HDR.")
            else:
                print("[HDR] Robienie serii zdjęć (nie ruszaj kamerą)...")
                hdr_frame = capture_hdr(cap)
                if hdr_frame is not None:
                    hdr_frame = apply_adjustments(
                        hdr_frame, brightness, contrast, saturation, filters[filter_idx]
                    )
                    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"hdr_{timestamp}.jpg"
                    cv2.imwrite(filename, hdr_frame)
                    print(f"[HDR] Zapisano: {filename}")
                    cv2.imshow("Zdjecie HDR", hdr_frame)
                else:
                    print("[HDR] Nie udało się wykonać zdjęcia HDR.")

        elif key == ord("n"):
            if not is_recording:
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"nagranie_{timestamp}.avi"
                h, w = processed_frame.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*"XVID")
                video_writer = cv2.VideoWriter(filename, fourcc, 20.0, (w, h))
                is_recording = True
                print(f"Rozpoczęto nagrywanie -> {filename}")
            else:
                is_recording = False
                video_writer.release()
                video_writer = None
                print("Zatrzymano i zapisano nagranie.")

        elif key == ord("w"):
            brightness = min(100, brightness + 10)
            print(f"Jasność: {brightness}")
        elif key == ord("s"):
            brightness = max(-100, brightness - 10)
            print(f"Jasność: {brightness}")

        elif key == ord("d"):
            contrast = round(min(2.0, contrast + 0.1), 1)
            print(f"Kontrast: {int(contrast * 100)}%")
        elif key == ord("a"):
            contrast = round(max(0.5, contrast - 0.1), 1)
            print(f"Kontrast: {int(contrast * 100)}%")

        elif key == ord("e"):
            saturation = round(min(2.0, saturation + 0.1), 1)
            print(f"Nasycenie: {int(saturation * 100)}%")
        elif key == ord("c"):
            saturation = round(max(0.0, saturation - 0.1), 1)
            print(f"Nasycenie: {int(saturation * 100)}%")

        elif key in (ord("l"), ord("j")):
            if is_recording:
                print("Zatrzymaj nagrywanie przed zmianą rozdzielczości.")
            else:
                if key == ord("l"):
                    res_idx = min(len(resolutions) - 1, res_idx + 1)
                elif key == ord("j"):
                    res_idx = max(0, res_idx - 1)

                target_w, target_h = resolutions[res_idx]
                cap.release()
                cap = open_camera(cam_index, target_w, target_h)
                real_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                real_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                print(f"Rozdzielczość: {real_w}x{real_h}")

        elif key == ord("f"):
            filter_idx = (filter_idx + 1) % len(filters)
            print(f"Filtr: {filters[filter_idx]}")

        elif key == ord("r"):
            brightness = 0
            contrast = 1.0
            saturation = 1.0
            filter_idx = 0
            if not is_recording:
                for idx, (w, h) in enumerate(resolutions):
                    if w == default_width and h == default_height:
                        res_idx = idx
                        break
                cap.release()
                cap = open_camera(cam_index, default_width, default_height)
            print(f"Zresetowano parametry obrazu ({default_width}x{default_height}).")

    if is_recording and video_writer is not None:
        video_writer.release()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
