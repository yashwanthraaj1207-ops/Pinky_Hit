import cv2


class ImageProcessor:

    def __init__(self):
        pass

    def resize_image(self, frame, width, height):

        resized_frame = cv2.resize(
            frame,
            (width, height),
            interpolation=cv2.INTER_AREA
        )

        return resized_frame

    def convert_to_rgb(self, frame):

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        return rgb_frame

    def convert_to_grayscale(self, frame):

        gray_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2GRAY
        )

        return gray_frame

    def apply_blur(self, frame, kernel_size=(5, 5)):

        blurred_frame = cv2.GaussianBlur(
            frame,
            kernel_size,
            0
        )

        return blurred_frame

    def flip_image(self, frame):

        flipped_frame = cv2.flip(frame, 1)

        return flipped_frame

    def process_frame(self, frame):

        if frame is None:
            raise ValueError("Input frame cannot be None.")

        processed_frame = self.convert_to_rgb(frame)

        return processed_frame