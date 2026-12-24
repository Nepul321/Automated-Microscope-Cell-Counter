
# Automated Microscope Cell Counter 🔬

A biomedical image analysis application that uses computer vision to automatically detect, count, and analyze cells in microscopy images.

Built with **Django, Django REST Framework, OpenCV, and scikit-image**, this project explores image processing and cell segmentation techniques for biomedical research applications.

## Features

- Upload and process microscopy images
- Browse a private dashboard of uploaded images and analysis results
- View per-image measurements and delete uploads
- Detect and count cells using computer vision
- Apply image preprocessing and segmentation techniques
- Measure cell properties such as area and position
- Generate annotated images highlighting detected cells
- Access analysis results through a REST API

## Tech Stack

- **Backend:** Python, Django, Django REST Framework
- **Image Processing:** OpenCV, scikit-image, NumPy
- **Image Handling:** Pillow
- **AI Assistance:** GitHub Copilot

## Getting Started

```bash
git clone https://github.com/Nepul321/Automated-Microscope-Cell-Counter.git
cd Automated-Microscope-Cell-Counter

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Media uploads

Uploaded files are stored under the project-level `media/` directory. Direct
filesystem serving is disabled; authenticated owner-only routes serve preview,
processed, and uploaded files. The directory is excluded from version control.
For an upload model, use a Django `FileField` or `ImageField` with an `upload_to`
path; HTML upload forms must use `enctype="multipart/form-data"` and views must
read files from `request.FILES`.

Each microscopy upload is analyzed from its original file. A separate, first-frame
PNG preview (scaled for browser display) is generated for the dashboard and
detail page; the original upload remains available for download.

The development server's media serving is not suitable for production. Configure
production storage and web-server or object-storage delivery before accepting
uploads in a deployed environment.

## Authentication

The website's custom session-authentication pages are under `/accounts/`:

- `/accounts/sign-up/`, `/accounts/login/`, and `/accounts/logout/`
- `/accounts/account/` and `/accounts/change-password/` (authenticated)
- `/accounts/forgot-password/` and the password-reset confirmation link

The authentication API is under `/api/auth/`. Same-origin API requests may
authenticate with a website session or a DRF token. Cross-origin API requests
cannot authenticate with a session and must use `Authorization: Token <key>`.
Obtain a token with
`POST /api/auth/login/` (the legacy `/api/auth/token/` endpoint remains
available). Create an account with `POST /api/auth/register/`, providing
`username`, `email`, `password`, and `password_confirm`. Revoke the active token
or end the current session with authenticated `POST /api/auth/logout/`.
Delete an account with authenticated `DELETE /api/auth/account/`, providing the
current `password` for confirmation. The account information page at
`/accounts/account/` links to a deletion form that asks for the current password
and confirmation checkbox. Account deletion removes associated uploaded and
processed images.
The authenticated `/api/auth/account/` endpoint supports `GET`, `PATCH`, and
`PUT` for account information and `DELETE` for account deletion. Deletion
requires the current password. `/api/auth/change-password/` changes the
password after checking the current password and Django's password validators.
Request a password-reset email with public `POST /api/auth/forgot-password/`;
complete it with public `POST /api/auth/reset-password/`, sending `uidb64`,
`token`, `new_password`, and `password_confirm` from the reset link. Reset links
are single-use and validated with the same expiration and password checks as
the website. To permit a browser frontend on another origin, set
`CORS_ALLOWED_ORIGINS` to a comma-separated list of trusted origins; cross-origin
requests do not receive credentialed session access.

Authenticated users can upload a microscopy image with multipart `POST
/api/cell-images/`, using the `uploaded_image` field. The response includes the
cell count, measurements, processing time, and URLs of the uploaded, preview,
and processed images. `GET /api/cell-images/` lists the current user's
analyses, and `GET /api/cell-images/<id>/` retrieves one of their results. Use
`PATCH` on that resource to update its title and `DELETE` to delete the analysis
and its uploaded, preview, and processed files. Image replacement is not
supported; each media URL requires authentication and ownership.

Collections are available at `/api/collections/`: `GET` lists only the current
user's collections and `POST` creates one with a `title` and optional list of
owned image IDs. `GET`, `PUT`, or `PATCH` on `/api/collections/<id>/` retrieves
or updates a collection, including its image membership; `DELETE` removes the
collection without deleting its images. Collection and image IDs belonging to
another user are not accessible or assignable.

On the website, authenticated users can browse their uploads at `/uploads/`,
open an analysis at `/uploads/<id>/`, and delete it from its detail page.
Dashboard, detail, and delete views are restricted to the signed-in owner;
deletion requires a CSRF-protected POST and removes both the database record
and its uploaded and processed image files.

Password reset messages use Django's console email backend in this development
setup, so the reset URL is printed in the server console rather than delivered.
Reset tokens are stored hashed, expire according to Django's
`PASSWORD_RESET_TIMEOUT`, and can be used only once. Apply migrations after
updating the application before requesting a new reset link.

## Roadmap

- [ ] Develop cell detection and counting algorithms
- [ ] Generate annotated microscopy images
- [ ] Evaluate detection accuracy using public datasets
- [ ] Build an interactive frontend

## Disclaimer

This project is intended for educational and research purposes only and is not designed for clinical diagnosis or medical decision-making.
