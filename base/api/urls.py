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
]