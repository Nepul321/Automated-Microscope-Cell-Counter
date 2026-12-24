from django.urls import path

from . import views


app_name = 'base_api'

urlpatterns = [
    path('cell-images/', views.cell_image_list, name='cell_image_list'),
    path(
        'cell-images/<int:pk>/',
        views.cell_image_detail,
        name='cell_image_detail',
    ),
    path('collections/', views.collection_list, name='collection_list'),
    path(
        'collections/<int:pk>/',
        views.collection_detail,
        name='collection_detail',
    ),
    path(
        'cell-images/<int:pk>/media/<str:field_name>/',
        views.cell_image_media,
        name='cell_image_media',
    ),
]