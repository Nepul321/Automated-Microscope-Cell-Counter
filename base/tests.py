import tempfile

import cv2
import numpy as np
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from base.models import CellImage


class CellImageApiTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.media_settings = override_settings(MEDIA_ROOT=self.temp_dir.name)
        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)

        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username='apiuser',
            password='Unique-Test-Passphrase-984!',
        )
        self.other_user = user_model.objects.create_user(
            username='otherapiuser',
            password='Unique-Test-Passphrase-984!',
        )
        token = Token.objects.create(user=self.user)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.list_url = reverse('base_api:cell_image_list')
        self.image_bytes = self.make_test_image()

    @staticmethod
    def make_test_image():
        image = np.zeros((256, 256), dtype=np.uint8)
        for center in ((50, 50), (120, 120), (200, 200)):
            cv2.circle(image, center, 15, 255, -1)
        success, encoded = cv2.imencode('.png', image)
        if not success:
            raise AssertionError('Could not encode the synthetic test image.')
        return encoded.tobytes()

    def upload(self):
        return self.client.post(
            self.list_url,
            {
                'uploaded_image': SimpleUploadedFile(
                    'cells.png',
                    self.image_bytes,
                    content_type='image/png',
                ),
            },
            format='multipart',
        )

    def test_upload_returns_cell_count_and_analysis_results(self):
        response = self.upload()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['cell_count'], 3)
        self.assertEqual(len(response.data['measurements']), 3)
        self.assertGreater(response.data['average_area_px2'], 0)
        self.assertGreaterEqual(response.data['processing_time_ms'], 0)
        self.assertTrue(response.data['processed_image'].endswith('.png'))

        cell_image = CellImage.objects.get(pk=response.data['id'])
        self.assertEqual(cell_image.user, self.user)

    def test_api_requires_authentication_for_uploads(self):
        self.client.credentials()

        response = self.upload()

        self.assertEqual(response.status_code, 401)
        self.assertEqual(CellImage.objects.count(), 0)

    def test_api_rejects_invalid_image_upload(self):
        response = self.client.post(
            self.list_url,
            {
                'uploaded_image': SimpleUploadedFile(
                    'invalid.png',
                    b'not an image',
                    content_type='image/png',
                ),
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(CellImage.objects.count(), 0)

    def test_list_and_detail_only_expose_the_current_users_images(self):
        upload_response = self.upload()
        image_id = upload_response.data['id']
        detail_url = reverse(
            'base_api:cell_image_detail',
            kwargs={'pk': image_id},
        )

        list_response = self.client.get(self.list_url)
        detail_response = self.client.get(detail_url)

        self.assertEqual(list_response.status_code, 200)
        self.assertEqual([result['id'] for result in list_response.data], [image_id])
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data['cell_count'], 3)

        other_token = Token.objects.create(user=self.other_user)
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f'Token {other_token.key}',
        )
        self.assertEqual(other_client.get(self.list_url).data, [])
        self.assertEqual(other_client.get(detail_url).status_code, 404)