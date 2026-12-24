from django.urls import path
from .views import (
    HomeView,
    cell_image_detail,
    dashboard,
    delete_cell_image,
    collection_list,
    collection_detail,
    collection_create,
    collection_update,
    collection_delete,
    secure_media,
)

urlpatterns = [
    path('', HomeView, name="home"),
    path(
        'media/<str:field_name>/<int:pk>/',
        secure_media,
        name='secure_media',
    ),
    path('uploads/', dashboard, name='dashboard'),
    path('uploads/<int:pk>/', cell_image_detail, name='cell_image_detail'),
    path(
        'uploads/<int:pk>/delete/',
        delete_cell_image,
        name='cell_image_delete',
    ),
    path('collections/', collection_list, name='collection_list'),
    path('collections/create/', collection_create, name='collection_create'),
    path(
        'collections/<int:pk>/',
        collection_detail,
        name='collection_detail',
    ),
    path(
        'collections/<int:pk>/edit/',
        collection_update,
        name='collection_update',
    ),
    path(
        'collections/<int:pk>/delete/',
        collection_delete,
        name='collection_delete',
    ),
]