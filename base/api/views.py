from django.shortcuts import get_object_or_404
from rest_framework.decorators import (
    api_view,
    parser_classes,
    permission_classes,
)
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from base.models import CellImage
from .serializers import CellImageSerializer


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


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def cell_image_detail(request, pk):
    cell_image = get_object_or_404(
        CellImage,
        pk=pk,
        user=request.user,
    )
    serializer = CellImageSerializer(
        cell_image,
        context={'request': request},
    )
    return Response(serializer.data)