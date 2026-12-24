from django.shortcuts import get_object_or_404
from django.http import FileResponse, Http404
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from base.models import CellImage, CellImageCollection
from base.services.storage import delete_cell_image_with_files
from .serializers import CellImageCollectionSerializer, CellImageSerializer


@api_view(['GET', 'POST'])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([IsAuthenticated])
def cell_image_list(request):
    if request.method == 'POST':
        serializer = CellImageSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=201)

    cell_images = CellImage.objects.filter(user=request.user).order_by('-pk')
    serializer = CellImageSerializer(
        cell_images,
        many=True,
        context={'request': request},
    )
    return Response(serializer.data)


@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def cell_image_detail(request, pk):
    cell_image = get_object_or_404(
        CellImage,
        pk=pk,
        user=request.user,
    )
    if request.method == 'DELETE':
        delete_cell_image_with_files(cell_image)
        return Response(status=204)

    if request.method == 'PATCH':
        serializer = CellImageSerializer(
            cell_image,
            data=request.data,
            partial=True,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    serializer = CellImageSerializer(
        cell_image,
        context={'request': request},
    )
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def collection_list(request):
    if request.method == 'POST':
        serializer = CellImageCollectionSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(serializer.data, status=201)

    collections = CellImageCollection.objects.filter(
        user=request.user,
    ).order_by('-pk')
    serializer = CellImageCollectionSerializer(
        collections,
        many=True,
        context={'request': request},
    )
    return Response(serializer.data)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def collection_detail(request, pk):
    collection = get_object_or_404(
        CellImageCollection,
        pk=pk,
        user=request.user,
    )
    if request.method == 'DELETE':
        collection.delete()
        return Response(status=204)

    if request.method in {'PUT', 'PATCH'}:
        serializer = CellImageCollectionSerializer(
            collection,
            data=request.data,
            partial=request.method == 'PATCH',
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
    else:
        serializer = CellImageCollectionSerializer(
            collection,
            context={'request': request},
        )
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def cell_image_media(request, pk, field_name):
    if field_name not in {'uploaded', 'preview', 'processed'}:
        raise Http404

    field_map = {
        'uploaded': 'uploaded_image',
        'preview': 'preview_image',
        'processed': 'processed_image',
    }
    cell_image = get_object_or_404(
        CellImage,
        pk=pk,
        user=request.user,
    )
    field_file = getattr(cell_image, field_map[field_name])
    if not field_file:
        raise Http404

    return FileResponse(
        field_file.storage.open(field_file.name, 'rb'),
        as_attachment=request.GET.get('download') == '1',
    )