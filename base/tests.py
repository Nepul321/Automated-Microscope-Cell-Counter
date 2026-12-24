import tempfile
from unittest.mock import patch

import cv2
import numpy as np
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from base.models import CellImage, CellImageCollection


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
        self.assertIn(
            f"/api/cell-images/{response.data['id']}/media/processed/",
            response.data['processed_image'],
        )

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

    def test_media_route_requires_owner_for_api_users(self):
        upload_response = self.upload()
        image_id = upload_response.data['id']
        media_url = reverse(
            'base_api:cell_image_media',
            kwargs={'pk': image_id, 'field_name': 'processed'},
        )

        response = self.client.get(media_url)
        self.assertEqual(response.status_code, 200)
        b''.join(response.streaming_content)
        response.close()

        other_token = Token.objects.create(user=self.other_user)
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f'Token {other_token.key}',
        )
        self.assertEqual(other_client.get(media_url).status_code, 404)

    def test_api_can_update_title_and_delete_owned_image_and_files(self):
        upload_response = self.upload()
        image_id = upload_response.data['id']
        cell_image = CellImage.objects.get(pk=image_id)
        uploaded_name = cell_image.uploaded_image.name
        preview_name = cell_image.preview_image.name
        processed_name = cell_image.processed_image.name
        storage = cell_image.uploaded_image.storage
        detail_url = reverse(
            'base_api:cell_image_detail',
            kwargs={'pk': image_id},
        )

        updated = self.client.patch(
            detail_url,
            {'title': 'Seed sample'},
            format='json',
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['title'], 'Seed sample')
        self.assertTrue(updated.data['preview_image'].endswith(
            f'/api/cell-images/{image_id}/media/preview/'
        ))

        rejected_replacement = self.client.patch(
            detail_url,
            {'uploaded_image': 'replacement.png'},
            format='json',
        )
        self.assertEqual(rejected_replacement.status_code, 400)

        deleted = self.client.delete(detail_url)
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(CellImage.objects.filter(pk=image_id).exists())
        self.assertFalse(any(
            storage.exists(name)
            for name in (uploaded_name, preview_name, processed_name)
        ))

    def test_api_collection_crud_scopes_collections_and_images_to_owner(self):
        own_image_response = self.upload()
        other_token = Token.objects.create(user=self.other_user)
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f'Token {other_token.key}',
        )
        other_image_response = other_client.post(
            self.list_url,
            {
                'uploaded_image': SimpleUploadedFile(
                    'other-cells.png',
                    self.image_bytes,
                    content_type='image/png',
                ),
            },
            format='multipart',
        )
        self.assertEqual(other_image_response.status_code, 201)

        collections_url = reverse('base_api:collection_list')
        rejected = self.client.post(
            collections_url,
            {
                'title': 'Private selection',
                'images': [other_image_response.data['id']],
            },
            format='json',
        )
        self.assertEqual(rejected.status_code, 400)

        created = self.client.post(
            collections_url,
            {
                'title': 'Control group',
                'images': [own_image_response.data['id']],
            },
            format='json',
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['images'], [own_image_response.data['id']])
        collection_id = created.data['id']
        detail_url = reverse(
            'base_api:collection_detail',
            kwargs={'pk': collection_id},
        )
        self.assertEqual(other_client.get(detail_url).status_code, 404)

        updated = self.client.patch(
            detail_url,
            {'title': 'Treatment group', 'images': []},
            format='json',
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['title'], 'Treatment group')
        self.assertEqual(updated.data['images'], [])
        self.assertEqual(len(self.client.get(collections_url).data), 1)

        deleted = self.client.delete(detail_url)
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(collections_url).data, [])
        self.assertTrue(CellImage.objects.filter(
            pk=own_image_response.data['id'],
        ).exists())


class CellImagePagesTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.media_settings = override_settings(MEDIA_ROOT=self.temp_dir.name)
        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)

        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username='pageuser',
            password='Unique-Test-Passphrase-984!',
        )
        self.other_user = user_model.objects.create_user(
            username='otherpageuser',
            password='Unique-Test-Passphrase-984!',
        )

    def create_image(self, user, *, with_results=False):
        with patch('base.services.image_processing.process_cell_image'):
            cell_image = CellImage.objects.create(
                user=user,
                uploaded_image=SimpleUploadedFile(
                    'cells.png',
                    b'uploaded image bytes',
                    content_type='image/png',
                ),
            )
        if with_results:
            cell_image.preview_image.save(
                'preview.png',
                ContentFile(b'PNG preview bytes'),
                save=False,
            )
            cell_image.processed_image.save(
                'processed.png',
                ContentFile(b'processed image bytes'),
                save=False,
            )
            cell_image.cell_count = 1
            cell_image.average_area_px2 = 42.5
            cell_image.processing_time_ms = 3.2
            cell_image.measurements = [{
                'cell_id': 1,
                'area_px2': 42.5,
                'perimeter_px': 24.0,
                'centroid_x': 12.0,
                'centroid_y': 8.0,
                'circularity': 0.92,
                'equivalent_diameter_px': 7.36,
            }]
            cell_image.save(update_fields=[
                'preview_image',
                'processed_image',
                'cell_count',
                'average_area_px2',
                'processing_time_ms',
                'measurements',
            ])
        return cell_image

    def test_dashboard_requires_login_and_lists_only_current_users_images(self):
        own_image = self.create_image(self.user, with_results=True)
        other_image = self.create_image(self.other_user)
        dashboard_url = reverse('dashboard')

        anonymous_response = self.client.get(dashboard_url)
        self.assertRedirects(
            anonymous_response,
            f"{reverse('account:login')}?next={dashboard_url}",
        )

        self.client.force_login(self.user)
        response = self.client.get(dashboard_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context['cell_images']),
            [own_image],
        )
        self.assertContains(response, f'Image #{own_image.pk}')
        self.assertNotContains(response, f'Image #{other_image.pk}')
        self.assertContains(
            response,
            reverse('secure_media', kwargs={'field_name': 'preview', 'pk': own_image.pk}),
        )
        self.assertNotContains(
            response,
            own_image.uploaded_image.url,
        )

    def test_detail_shows_analysis_and_other_users_cannot_access_it(self):
        own_image = self.create_image(self.user, with_results=True)
        detail_url = reverse(
            'cell_image_detail',
            kwargs={'pk': own_image.pk},
        )
        self.client.force_login(self.user)

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '42.5')
        self.assertNotContains(response, 'Cell measurements')
        self.assertNotContains(response, 'measurements-table')
        self.assertContains(
            response,
            reverse('secure_media', kwargs={'field_name': 'preview', 'pk': own_image.pk}),
        )
        self.assertContains(
            response,
            reverse('secure_media', kwargs={'field_name': 'uploaded', 'pk': own_image.pk}),
        )
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_media_routes_require_login_and_owner(self):
        own_image = self.create_image(self.user, with_results=True)
        media_url = reverse(
            'secure_media',
            kwargs={'field_name': 'preview', 'pk': own_image.pk},
        )

        anonymous_response = self.client.get(media_url)
        self.assertEqual(anonymous_response.status_code, 302)

        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(media_url).status_code, 404)

        self.client.force_login(self.user)
        response = self.client.get(media_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'PNG preview bytes')

    def test_delete_is_post_only_and_removes_owned_record_and_files(self):
        cell_image = self.create_image(self.user, with_results=True)
        file_names = (
            cell_image.uploaded_image.name,
            cell_image.preview_image.name,
            cell_image.processed_image.name,
        )
        storage = cell_image.uploaded_image.storage
        delete_url = reverse(
            'cell_image_delete',
            kwargs={'pk': cell_image.pk},
        )
        self.client.force_login(self.user)

        self.assertEqual(self.client.get(delete_url).status_code, 405)
        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse('dashboard'))
        self.assertFalse(CellImage.objects.filter(pk=cell_image.pk).exists())
        self.assertFalse(any(storage.exists(name) for name in file_names))

    def test_user_cannot_delete_another_users_image(self):
        cell_image = self.create_image(self.other_user)
        self.client.force_login(self.user)
        delete_url = reverse(
            'cell_image_delete',
            kwargs={'pk': cell_image.pk},
        )

        response = self.client.post(delete_url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(CellImage.objects.filter(pk=cell_image.pk).exists())

    def test_delete_requires_csrf_token(self):
        cell_image = self.create_image(self.user)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        delete_url = reverse(
            'cell_image_delete',
            kwargs={'pk': cell_image.pk},
        )

        response = csrf_client.post(delete_url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(CellImage.objects.filter(pk=cell_image.pk).exists())

    def test_image_title_can_be_added_and_updated(self):
        cell_image = self.create_image(self.user)
        self.client.force_login(self.user)
        detail_url = reverse(
            'cell_image_detail',
            kwargs={'pk': cell_image.pk},
        )

        response = self.client.post(detail_url, {'title': 'Seed sample'})

        self.assertRedirects(response, detail_url)
        cell_image.refresh_from_db()
        self.assertEqual(cell_image.title, 'Seed sample')


class CellImageCollectionPagesTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.media_settings = override_settings(MEDIA_ROOT=self.temp_dir.name)
        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)

        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username='collectionuser',
            password='Unique-Test-Passphrase-984!',
        )
        self.other_user = user_model.objects.create_user(
            username='othercollectionuser',
            password='Unique-Test-Passphrase-984!',
        )

    def create_image(self, user, title):
        with patch('base.services.image_processing.process_cell_image'):
            return CellImage.objects.create(
                user=user,
                title=title,
                uploaded_image=SimpleUploadedFile(
                    f'{title}.png',
                    b'uploaded image bytes',
                    content_type='image/png',
                ),
            )

    def test_user_can_create_view_update_and_delete_collection(self):
        first_image = self.create_image(self.user, 'first')
        second_image = self.create_image(self.user, 'second')
        self.client.force_login(self.user)
        create_url = reverse('collection_create')

        create_response = self.client.post(create_url, {
            'title': 'Control group',
            'images': [first_image.pk],
        })

        collection = CellImageCollection.objects.get(title='Control group')
        self.assertRedirects(
            create_response,
            reverse('collection_detail', kwargs={'pk': collection.pk}),
        )
        detail_response = self.client.get(
            reverse('collection_detail', kwargs={'pk': collection.pk}),
        )
        self.assertContains(detail_response, 'Control group')
        self.assertContains(detail_response, 'first')
        self.assertNotContains(detail_response, 'second')

        update_response = self.client.post(
            reverse('collection_update', kwargs={'pk': collection.pk}),
            {'title': 'Treatment group', 'images': [second_image.pk]},
        )

        self.assertRedirects(
            update_response,
            reverse('collection_detail', kwargs={'pk': collection.pk}),
        )
        collection.refresh_from_db()
        self.assertEqual(collection.title, 'Treatment group')
        self.assertQuerySetEqual(collection.images.all(), [second_image])

        delete_url = reverse('collection_delete', kwargs={'pk': collection.pk})
        self.assertEqual(self.client.get(delete_url).status_code, 405)
        delete_response = self.client.post(delete_url)

        self.assertRedirects(delete_response, reverse('collection_list'))
        self.assertFalse(
            CellImageCollection.objects.filter(pk=collection.pk).exists(),
        )
        self.assertTrue(CellImage.objects.filter(pk=first_image.pk).exists())

    def test_collections_and_image_choices_are_scoped_to_owner(self):
        other_image = self.create_image(self.other_user, 'private')
        self.client.force_login(self.user)
        response = self.client.post(reverse('collection_create'), {
            'title': 'My collection',
            'images': [other_image.pk],
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            CellImageCollection.objects.filter(user=self.user).exists(),
        )
        self.assertNotContains(response, 'private')

        other_collection = CellImageCollection.objects.create(
            user=self.other_user,
            title='Private collection',
        )
        detail_url = reverse(
            'collection_detail',
            kwargs={'pk': other_collection.pk},
        )
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertEqual(
            self.client.post(
                reverse('collection_delete', kwargs={'pk': other_collection.pk}),
            ).status_code,
            404,
        )