# USB Camera Controller & HDR Capture

A lightweight Python application built with OpenCV that allows you to connect to USB cameras, adjust image parameters in real-time, apply filters, record video, and capture High Dynamic Range (HDR) photos.

## Features

- **Device Detection:** Automatically scans and lists available USB cameras.
- **Real-Time Adjustments:** Modify brightness, contrast, and saturation on the fly.
- **Live Filters:** Apply Black & White, Sepia, or Negative filters to your video feed.
- **Resolution Control:** Cycle through standard camera resolutions dynamically.
- **Media Capture:**
  - Save standard photos (`.jpg`).
  - Capture **HDR photos** by automatically bracketing exposures (or using software-based HDR if hardware exposure control isn't supported).
  - Record video (`.avi` format using the XVID codec).

## Prerequisites

To run this script, you need Python 3.x installed along with the following libraries:

```bash
pip install opencv-python numpy
```

## How to Run

1. Clone or download this repository.
2. Run the script from your terminal:

```bash
python main.py
```
*(Note: Replace `main.py` with the actual name of your Python file).*

3. The script will scan for available cameras. Enter the index of the camera you want to use when prompted in the console.

## Keyboard Controls

Once the camera feed opens, use the following keys to control the application:

### Capture & Record
* `Z` - Save a standard photo (`.jpg`)
* `H` - Save an HDR photo (`.jpg`) *(Keep the camera steady!)*
* `N` - Start / Stop video recording (`.avi`)

### Image Adjustments
* `W` / `S` - Increase / Decrease Brightness
* `D` / `A` - Increase / Decrease Contrast
* `E` / `C` - Increase / Decrease Saturation

### Settings & Navigation
* `L` / `J` - Increase / Decrease Resolution
* `F` - Cycle through image filters (None, Black & White, Sepia, Negative)
* `R` - Reset all image parameters and resolution to default
* `Q` or `ESC` - Quit the application

## Notes on HDR Capture
When you press `H`, the script temporarily takes over the camera's exposure settings to capture a bracketed sequence of frames. 
* If your camera supports manual exposure control, it will take frames at different exposure levels and merge them using the Mertens algorithm.
* If your camera does not support manual exposure, the script will fall back to a software-based HDR simulation by applying gamma corrections to a single frame.

## OS Compatibility
The script includes platform-specific optimizations for Windows (using `cv2.CAP_DSHOW` for faster camera initialization and hardware exposure handling) but is fully compatible with Linux and macOS environments.
