from django.contrib import admin
from .models import Group, Student, TypingResult, Lesson

admin.site.register(Group)
admin.site.register(Student)
admin.site.register(TypingResult)
admin.site.register(Lesson)