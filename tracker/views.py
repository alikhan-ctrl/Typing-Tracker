from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
import csv
from django.http import HttpResponse
import re
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404


from .models import Group, Student, TypingResult, Lesson

def normalize_group_name(name):
    name = name.lower()
    name = re.sub(r'[^a-z0-9]', '', name)
    return name


def home(request):
    return render(request, 'tracker/home.html')


def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('dashboard')
    else:
        form = UserCreationForm()

    return render(request, 'tracker/register.html', {'form': form})


@login_required
def dashboard(request):
    if request.user.is_staff:
        groups = Group.objects.filter(mentor=request.user)
        admin_groups = Group.objects.exclude(mentor=request.user)
    else:
        groups = Group.objects.filter(mentor=request.user)
        admin_groups = []

    groups_data = []

    for group in groups:
        students = Student.objects.filter(group=group)
        results = TypingResult.objects.filter(student__group=group).order_by('-created_at')

        best_result = results.order_by('-wpm').first()
        last_result = results.first()

        groups_data.append({
            'group': group,
            'students_count': students.count(),
            'best_result': best_result,
            'last_result': last_result,
        })

    admin_groups_data = []

    for group in admin_groups:
        students = Student.objects.filter(group=group)
        results = TypingResult.objects.filter(student__group=group).order_by('-created_at')

        best_result = results.order_by('-wpm').first()
        last_result = results.first()

        admin_groups_data.append({
            'group': group,
            'students_count': students.count(),
            'best_result': best_result,
            'last_result': last_result,
        })

    return render(request, 'tracker/dashboard.html', {
        'groups_data': groups_data,
        'admin_groups_data': admin_groups_data
    })


@login_required
def create_group(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        name = name.strip().lower()

        if name:
            if not re.fullmatch(r'[A-Za-z0-9\s\-]+', name):
                messages.error(request, 'Название группы можно писать только английскими буквами, цифрами, пробелом и тире')
                return render(request, 'tracker/create_group.html')

            new_normalized = normalize_group_name(name)

            groups = Group.objects.all()

            for group in groups:
                existing_normalized = normalize_group_name(group.name)

                if (
                    new_normalized == existing_normalized
                    or new_normalized in existing_normalized
                    or existing_normalized in new_normalized
                ):
                    messages.error(request, 'Похожая группа уже существует')
                    return render(request, 'tracker/create_group.html')

            Group.objects.create(name=name, mentor=request.user)
            messages.success(request, 'Группа создана')
            return redirect('dashboard')

    return render(request, 'tracker/create_group.html')




@login_required
def group_detail(request, group_id):
    if request.user.is_staff:
        group = get_object_or_404(Group, id=group_id)
    else:
        group = get_object_or_404(Group, id=group_id, mentor=request.user)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add_student':
            full_name = request.POST.get('full_name')

            if full_name:
                if Student.objects.filter(group=group, full_name=full_name).exists():
                    messages.error(request, 'Такой ученик уже есть')
                else:
                    Student.objects.create(group=group, full_name=full_name)
                    messages.success(request, 'Ученик добавлен')

        if action == 'add_result':
            student_id = request.POST.get('student_id')
            wpm = request.POST.get('wpm')
            accuracy = request.POST.get('accuracy')

            if student_id and wpm and accuracy:
                wpm = wpm,
                accuracy = accuracy

                if wpm < 0:
                    messages.error(request, 'WPM не может быть меньше 0')
                    return redirect('group_detail', group_id=group.id)

                if accuracy < 0 or accuracy > 100:
                    messages.error(request, 'Accuracy должен быть от 0 до 100')
                    return redirect('group_detail', group_id=group.id)

                student = Student.objects.get(id=student_id, group=group)
                lesson = Lesson.objects.create(
                    group=group,
                    title='Занятие'
                )

                TypingResult.objects.create(
                    student=student,
                    lesson=lesson,
                    wpm=int(wpm),
                    accuracy=int(accuracy)
                )
                messages.success(request, 'Результат сохранён')

        return redirect('group_detail', group_id=group.id)

    students = Student.objects.filter(group=group).order_by('-is_pinned', 'full_name')
    students_data = []

    for student in students:
        results = TypingResult.objects.filter(student=student).order_by('-created_at')
        last_result = results.first()
        previous_result = results[1] if results.count() > 1 else None

        progress = None
        if last_result and previous_result:
            progress = last_result.wpm - previous_result.wpm

        students_data.append({
            'student': student,
            'last_result': last_result,
            'progress': progress
        })

    rating = []

    for student in students:
        last_result = TypingResult.objects.filter(student=student).order_by('-created_at').first()

        if last_result:
            rating.append({
                'student': student,
                'wpm': last_result.wpm
            })

    rating = sorted(rating, key=lambda x: x['wpm'], reverse=True)
    top_student_id = None

    if rating:
        top_student_id = rating[0]['student'].id

    return render(request, 'tracker/group_detail.html', {
        'group': group,
        'students_data': students_data,
        'rating': rating,
        'top_student_id': top_student_id
    })

@login_required
def student_detail(request, student_id):
    if request.user.is_staff:
        student = Student.objects.get(id=student_id)
    else:
        student = Student.objects.get(id=student_id, group__mentor=request.user)

    results = TypingResult.objects.filter(student=student).order_by('-created_at')

    best_wpm = 0
    average_wpm = 0
    best_growth = 0
    last_wpm = 0
    progress_text = 'Нет данных'

    chart_data = []

    if results.exists():
        best_wpm = max(result.wpm for result in results)
        average_wpm = round(sum(result.wpm for result in results) / results.count())
        last_wpm = results.first().wpm

        results_list = list(results.order_by('created_at'))

        previous_wpm = None

        for result in results_list:
            growth = None

            if previous_wpm is not None:
                growth = result.wpm - previous_wpm

                if growth > best_growth:
                    best_growth = growth

            height = 10
            if best_wpm > 0:
                height = int((result.wpm / best_wpm) * 120)

            chart_data.append({
                'result': result,
                'height': height,
                'growth': growth
            })

            previous_wpm = result.wpm

        if len(results_list) >= 2:
            difference = results_list[-1].wpm - results_list[0].wpm

            if difference > 0:
                progress_text = f'Вырос на +{difference} WPM'
            elif difference < 0:
                progress_text = f'Упал на {difference} WPM'
            else:
                progress_text = 'Без изменений'

    return render(request, 'tracker/student_detail.html', {
        'student': student,
        'results': results,
        'best_wpm': best_wpm,
        'average_wpm': average_wpm,
        'best_growth': best_growth,
        'last_wpm': last_wpm,
        'progress_text': progress_text,
        'chart_data': chart_data
    })


@login_required
def delete_student(request, student_id):
    student = Student.objects.get(id=student_id, group__mentor=request.user)
    group_id = student.group.id

    if request.method == 'POST':
        student.delete()
        messages.success(request, 'Ученик удалён')
        return redirect('group_detail', group_id=group_id)

    return redirect('group_detail', group_id=group_id)

@login_required
def pin_student(request, student_id):
    student = Student.objects.get(id=student_id, group__mentor=request.user)
    group_id = student.group.id

    if request.method == 'POST':
        student.is_pinned = not student.is_pinned
        student.save()

    return redirect('group_detail', group_id=group_id)


@login_required
def export_group(request, group_id):
    group = Group.objects.get(id=group_id, mentor=request.user)
    results = TypingResult.objects.filter(student__group=group).order_by('-created_at')

    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="{group.name}_typing.csv"'

    writer = csv.writer(response)
    writer.writerow(['Student', 'WPM', 'Accuracy', 'Date'])

    for result in results:
        writer.writerow([
            result.student.full_name,
            result.wpm,
            f'{result.accuracy}%',
            result.created_at.strftime('%d.%m.%Y %H:%M')
        ])

    return response

@login_required
def rename_group(request, group_id):
    group = Group.objects.get(id=group_id)

    if not request.user.is_staff:
        messages.error(request, 'У вас нет прав на переименование группы')
        return redirect('dashboard')

    if request.method == 'POST':
        new_name = request.POST.get('name')

        if new_name:
            group.name = new_name
            group.save()
            messages.success(request, 'Группа переименована')

    return redirect('dashboard')

@login_required
def delete_group(request, group_id):
    group = Group.objects.get(id=group_id)

    if not request.user.is_staff:
        messages.error(request, 'У вас нет прав на удаление группы')
        return redirect('dashboard')

    if request.method == 'POST':
        group.delete()
        messages.success(request, 'Группа удалена')

    return redirect('dashboard')

@login_required
def admin_users(request):
    if not request.user.is_staff:
        return redirect('dashboard')

    users = User.objects.all().order_by('username')

    users_data = []

    for user in users:
        groups_count = Group.objects.filter(
            mentor=user
        ).count()

        students_count = Student.objects.filter(
            group__mentor=user
        ).count()

        users_data.append({
            'user': user,
            'groups_count': groups_count,
            'students_count': students_count
        })

    return render(request, 'tracker/admin_users.html', {
        'users_data': users_data
    })


@login_required
def delete_user(request, user_id):
    if not request.user.is_staff:
        return redirect('dashboard')

    user = User.objects.get(id=user_id)

    if request.method == 'POST':
        if user == request.user:
            messages.error(request, 'Нельзя удалить самого себя')
        else:
            user.delete()
            messages.success(request, 'Пользователь удалён')

    return redirect('admin_users')


@login_required
def reset_user_password(request, user_id):
    if not request.user.is_staff:
        return redirect('dashboard')

    user = User.objects.get(id=user_id)

    if request.method == 'POST':
        new_password = request.POST.get('new_password')

        if new_password:
            user.set_password(new_password)
            user.save()
            messages.success(request, 'Пароль изменён')

    return redirect('admin_users')

@login_required
def platform_stats(request):
    if not request.user.is_staff:
        return redirect('dashboard')

    users_count = User.objects.count()
    mentors_count = User.objects.filter(is_staff=False).count()
    staff_count = User.objects.filter(is_staff=True).count()
    groups_count = Group.objects.count()
    students_count = Student.objects.count()
    results_count = TypingResult.objects.count()

    best_result = TypingResult.objects.order_by('-wpm').first()
    last_result = TypingResult.objects.order_by('-created_at').first()

    return render(request, 'tracker/platform_stats.html', {
        'users_count': users_count,
        'mentors_count': mentors_count,
        'staff_count': staff_count,
        'groups_count': groups_count,
        'students_count': students_count,
        'results_count': results_count,
        'best_result': best_result,
        'last_result': last_result,
    })
