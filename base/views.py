from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from .forms import (
    CellImageCollectionForm,
    CellImageForm,
    CellImageTitleForm,
)
from .models import CellImage, CellImageCollection


@login_required
def secure_media(request, field_name, pk):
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


def HomeView(request, *args, **kwargs):
    template = "base/home.html"
    form = CellImageForm(request.POST or None, request.FILES or None)
    cell_image = None

    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"{reverse('account:login')}?next={reverse('home')}")
        elif form.is_valid():
            try:
                cell_image = CellImage.objects.create(
                    user=request.user,
                    title=form.cleaned_data["title"],
                    uploaded_image=form.cleaned_data["uploaded_image"],
                )
            except ValueError as error:
                form.add_error("uploaded_image", str(error))

    context = {
        "form": form,
        "cell_image": cell_image,
    }
    return render(request, template, context)


@login_required
def dashboard(request):
    cell_images = CellImage.objects.filter(user=request.user).order_by('-pk')
    return render(request, 'base/dashboard.html', {
        'cell_images': cell_images,
    })


@login_required
def cell_image_detail(request, pk):
    cell_image = get_object_or_404(
        CellImage,
        pk=pk,
        user=request.user,
    )
    form = CellImageTitleForm(
        request.POST or None,
        instance=cell_image,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Image title updated.')
        return redirect('cell_image_detail', pk=cell_image.pk)

    return render(request, 'base/cell_image_detail.html', {
        'cell_image': cell_image,
        'form': form,
    })


@login_required
@require_POST
def delete_cell_image(request, pk):
    cell_image = get_object_or_404(
        CellImage,
        pk=pk,
        user=request.user,
    )
    files = []
    for field_name in ('uploaded_image', 'preview_image', 'processed_image'):
        image_file = getattr(cell_image, field_name)
        if image_file:
            files.append((image_file.storage, image_file.name))

    cell_image.delete()
    for storage, name in files:
        storage.delete(name)

    messages.success(request, 'Your image and its analysis have been deleted.')
    return redirect('dashboard')


@login_required
def collection_list(request):
    collections = CellImageCollection.objects.filter(
        user=request.user,
    ).order_by('-pk')
    return render(request, 'base/collection_list.html', {
        'collections': collections,
    })


@login_required
def collection_detail(request, pk):
    collection = get_object_or_404(
        CellImageCollection,
        pk=pk,
        user=request.user,
    )
    images = collection.images.filter(user=request.user).order_by('-pk')
    return render(request, 'base/collection_detail.html', {
        'collection': collection,
        'cell_images': images,
    })


@login_required
def collection_create(request):
    form = CellImageCollectionForm(
        request.POST or None,
        user=request.user,
    )
    if request.method == 'POST' and form.is_valid():
        collection = form.save(commit=False)
        collection.user = request.user
        collection.save()
        form.save_m2m()
        messages.success(request, 'Collection created.')
        return redirect('collection_detail', pk=collection.pk)
    return render(request, 'base/collection_form.html', {
        'form': form,
        'page_title': 'Create collection',
        'submit_label': 'Create collection',
    })


@login_required
def collection_update(request, pk):
    collection = get_object_or_404(
        CellImageCollection,
        pk=pk,
        user=request.user,
    )
    form = CellImageCollectionForm(
        request.POST or None,
        user=request.user,
        instance=collection,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Collection updated.')
        return redirect('collection_detail', pk=collection.pk)
    return render(request, 'base/collection_form.html', {
        'form': form,
        'collection': collection,
        'page_title': 'Edit collection',
        'submit_label': 'Save changes',
    })


@login_required
@require_POST
def collection_delete(request, pk):
    collection = get_object_or_404(
        CellImageCollection,
        pk=pk,
        user=request.user,
    )
    collection.delete()
    messages.success(request, 'Collection deleted.')
    return redirect('collection_list')