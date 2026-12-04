from django.contrib import admin

from .models import (
    Assessment,
    ClassRoster,
    CourseClass,
    Grade,
    GradeHistory,
    Notification,
    PendingGrade,
)


@admin.register(CourseClass)
class CourseClassAdmin(admin.ModelAdmin):
    list_display = ("code", "class_name", "name", "semester", "join_code", "assistant_invite_code")
    list_filter = ("semester", "code")
    search_fields = ("code", "name", "class_name", "lecturer", "join_code")
    filter_horizontal = ("assistants", "students")


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("title", "course_class", "assessment_type", "date", "weight", "is_published")
    list_filter = ("assessment_type", "is_published", "course_class")
    search_fields = ("title", "course_class__name", "course_class__class_name")


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("student", "assessment", "score", "letter_grade", "updated_by", "updated_at")
    list_filter = ("assessment__course_class", "assessment__assessment_type")
    search_fields = ("student__first_name", "student__last_name", "student__npm", "assessment__title")


@admin.register(GradeHistory)
class GradeHistoryAdmin(admin.ModelAdmin):
    list_display = ("grade", "previous_score", "new_score", "source", "changed_by", "changed_at")
    list_filter = ("source", "changed_at")
    readonly_fields = ("grade", "previous_score", "new_score", "changed_by", "source", "reason", "changed_at")


@admin.register(ClassRoster)
class ClassRosterAdmin(admin.ModelAdmin):
    list_display = ("npm", "student_name", "course_class", "claimed_user", "claimed_at")
    list_filter = ("course_class",)
    search_fields = ("npm", "student_name")


@admin.register(PendingGrade)
class PendingGradeAdmin(admin.ModelAdmin):
    list_display = ("npm", "assessment", "score", "updated_by", "updated_at")
    list_filter = ("assessment__course_class",)
    search_fields = ("npm",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "category", "title", "is_read", "created_at")
    list_filter = ("category", "is_read")
    search_fields = ("recipient__username", "title", "message")
