import cv2

camera = cv2.VideoCapture(0)
try:
    if not camera.isOpened():
        print("Не удалось открыть камеру")
    else:
        print("Для выхода нажми английскую q в окне камеры")
        while True:
            ok, frame = camera.read()
            if not ok:
                print("Не удалось получить изображение")
                break
            cv2.imshow("Camera test", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
finally:
    camera.release()
    cv2.destroyAllWindows()
