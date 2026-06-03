from django.db import models
from django.utils import timezone

class User(models.Model):
    ROLE_CHOICES = [
        ('educator', 'educator'),
        ('student', 'student'),
    ]
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    photoUrl = models.URLField(max_length=1024, default="", blank=True)
    
    # We define the enrolledCourses ManyToMany relationship. 
    # Mongoose uses two arrays: User.enrolledCourses and Course.enrolledStudents.
    # In Django, a single ManyToManyField on User handles both directions automatically!
    enrolledCourses = models.ManyToManyField(
        'Course',
        related_name='enrolledStudents',
        blank=True
    )
    
    resetOtp = models.CharField(max_length=10, null=True, blank=True)
    otpExpires = models.DateTimeField(null=True, blank=True)
    isOtpVerifed = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Course(models.Model):
    LEVEL_CHOICES = [
        ('Beginner', 'Beginner'),
        ('Intermediate', 'Intermediate'),
        ('Advanced', 'Advanced'),
    ]
    title = models.CharField(max_length=255)
    subTitle = models.CharField(max_length=255, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    category = models.CharField(max_length=255)
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, null=True, blank=True)
    price = models.FloatField(null=True, blank=True)
    thumbnail = models.URLField(max_length=1024, null=True, blank=True)
    
    # Creator field
    creator = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_courses'
    )
    
    isPublished = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class Lecture(models.Model):
    # In Mongoose, lectures are stored in a standalone collection and referenced as an array on Course.
    # In Django, we add a ForeignKey to Course for proper relational integrity and easy querying.
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='lectures',
        null=True,
        blank=True
    )
    lectureTitle = models.CharField(max_length=255)
    videoUrl = models.URLField(max_length=1024, null=True, blank=True)
    isPreviewFree = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.lectureTitle


class Order(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='orders'
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='orders'
    )
    razorpay_order_id = models.CharField(max_length=255)
    razorpay_payment_id = models.CharField(max_length=255, null=True, blank=True)
    razorpay_signature = models.CharField(max_length=255, null=True, blank=True)
    amount = models.FloatField()
    currency = models.CharField(max_length=10, default="INR")
    isPaid = models.BooleanField(default=False)
    paidAt = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Order {self.razorpay_order_id} - {self.student.name}"


class Review(models.Model):
    # In Django, a review has a ForeignKey to Course and User.
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    rating = models.IntegerField()  # min 1, max 5 will be validated in views
    comment = models.TextField(null=True, blank=True)
    reviewedAt = models.DateTimeField(default=timezone.now)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Review ({self.rating}) by {self.user.name} on {self.course.title}"
