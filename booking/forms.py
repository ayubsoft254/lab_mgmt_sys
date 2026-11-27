from django import forms
from django.core.exceptions import ValidationError
import re
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Computer, LabSession, RecurringSession, ComputerBooking, StudentRating, User, ComputerBookingAttendance, Lab
from .conflicts import computer_booking_conflict, lab_session_conflict, recurring_session_conflicts

# Constants for domain validation
STUDENT_EMAIL_DOMAIN = 'students.ttu.ac.ke'
LECTURER_EMAIL_DOMAIN = 'ttu.ac.ke'

class ComputerBookingForm(forms.ModelForm):
    date = forms.DateField(widget=forms.DateInput(attrs={
        'type': 'date',
        'class': 'form-control'
    }))
    start_time = forms.TimeField(widget=forms.TimeInput(attrs={
        'type': 'time',
        'class': 'form-control'
    }))
    end_time = forms.TimeField(widget=forms.TimeInput(attrs={
        'type': 'time',
        'class': 'form-control'
    }))
    
    class Meta:
        model = ComputerBooking
        fields = ['computer', 'date', 'start_time', 'end_time', 'purpose']
        widgets = {
            'computer': forms.Select(attrs={'class': 'form-control'}),
            'purpose': forms.Textarea(attrs={
                'rows': 2,
                'placeholder': 'e.g. Final year project, CAT revision, online exam...',
            }),
        }
    
    def __init__(self, *args, **kwargs):
        self.lab_id = kwargs.pop('lab_id', None)
        self.student = kwargs.pop('student', None)
        super(ComputerBookingForm, self).__init__(*args, **kwargs)
        
        if self.lab_id:
            self.fields['computer'].queryset = Computer.objects.filter(
                lab_id=self.lab_id, 
                status='available'
            )
    
    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get('date')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        computer = cleaned_data.get('computer')
        
        if date and start_time and end_time:
            # Combine date and time fields
            start_datetime = timezone.make_aware(
                timezone.datetime.combine(date, start_time)
            )
            end_datetime = timezone.make_aware(
                timezone.datetime.combine(date, end_time)
            )
            
            # Ensure start time is in the future
            if start_datetime < timezone.now():
                self.add_error('start_time', 'Booking must be for a future time')
            
            # Ensure end time is after start time
            if end_datetime <= start_datetime:
                self.add_error('end_time', 'End time must be after start time')
            
            # Block overlaps with other bookings on this computer, any lab session
            # (pending or approved), and the student's own bookings elsewhere.
            if computer and end_datetime > start_datetime:
                conflict = computer_booking_conflict(
                    computer, start_datetime, end_datetime,
                    student=self.student,
                    exclude_booking_id=self.instance.pk,
                )
                if conflict:
                    self.add_error(None, conflict)

            cleaned_data['start_time'] = start_datetime
            cleaned_data['end_time'] = end_datetime
        
        return cleaned_data

class LabSessionForm(forms.ModelForm):
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    start_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}))
    end_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}))
    
    class Meta:
        model = LabSession
        fields = ['lab', 'title', 'date', 'start_time', 'end_time', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. CSC 210 Data Structures Practical'}),
            'description': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Software needed, number of students, special setup...',
            }),
        }

    def __init__(self, *args, **kwargs):
        self.lecturer = kwargs.pop('lecturer', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get('date')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        lab = cleaned_data.get('lab')
        
        if date and start_time and end_time:
            # Combine date and time fields
            start_datetime = timezone.make_aware(
                timezone.datetime.combine(date, start_time)
            )
            end_datetime = timezone.make_aware(
                timezone.datetime.combine(date, end_time)
            )
            
            # Ensure start time is in the future
            if start_datetime < timezone.now():
                self.add_error('start_time', 'Session must be scheduled for a future time')
            
            # Ensure end time is after start time
            if end_datetime <= start_datetime:
                self.add_error('end_time', 'End time must be after start time')
            
            # Block overlaps with any session in this lab (pending or approved),
            # pending recurring schedules, and the lecturer's own sessions elsewhere.
            if lab and end_datetime > start_datetime:
                conflict = lab_session_conflict(
                    lab, start_datetime, end_datetime,
                    lecturer=self.lecturer,
                    exclude_session_id=self.instance.pk,
                )
                if conflict:
                    self.add_error(None, conflict)

                # Check if there are more than 10 approved computer bookings during this time
                booked_computers_count = ComputerBooking.objects.filter(
                    computer__lab=lab,
                    is_approved=True,
                    is_cancelled=False,
                    start_time__lt=end_datetime,
                    end_time__gt=start_datetime
                ).count()
                if booked_computers_count > 10:
                    self.add_error(
                        None,
                        f'Cannot book lab session. There are {booked_computers_count} approved computer bookings during this time (maximum allowed is 10). Please choose a different time.'
                    )
            
            cleaned_data['start_time'] = start_datetime
            cleaned_data['end_time'] = end_datetime
        
        return cleaned_data
    
class RecurringSessionForm(forms.ModelForm):
    start_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    end_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    start_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}))
    end_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}))
    
    class Meta:
        model = RecurringSession
        fields = ['lab', 'title', 'start_date', 'end_date', 'start_time', 'end_time', 'recurrence_type']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. CSC 210 Weekly Practical'}),
        }

    def __init__(self, *args, **kwargs):
        self.lecturer = kwargs.pop('lecturer', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        
        # Validate dates and times
        if start_date and end_date and start_date > end_date:
            self.add_error('end_date', 'End date must be after start date')
        
        if start_time and end_time and start_time >= end_time:
            self.add_error('end_time', 'End time must be after start time')
        
        # Check if start date is in the past
        if start_date and start_date < timezone.now().date():
            self.add_error('start_date', 'Start date cannot be in the past')
            
        # Check for reasonable date range (e.g., not scheduling too far in advance)
        if start_date and end_date and (end_date - start_date).days > 365:
            self.add_error('end_date', 'Recurring sessions cannot be scheduled more than a year in advance')

        # Check every occurrence against existing sessions (pending or approved),
        # other pending recurring schedules, and the lecturer's own sessions.
        lab = cleaned_data.get('lab')
        recurrence_type = cleaned_data.get('recurrence_type')
        if (lab and recurrence_type and start_date and end_date and start_time and end_time
                and start_date <= end_date and start_time < end_time and not self.errors):
            candidate = RecurringSession(
                lab=lab,
                lecturer=self.lecturer,
                start_date=start_date,
                end_date=end_date,
                start_time=start_time,
                end_time=end_time,
                recurrence_type=recurrence_type,
            )
            conflicts = recurring_session_conflicts(candidate, exclude_schedule_id=self.instance.pk)
            if conflicts:
                self.add_error(None, 'These dates clash with existing bookings: ' + ' '.join(conflicts))

        return cleaned_data


User = get_user_model()

class CustomUserCreationForm(forms.ModelForm):
    ROLE_CHOICES = [
        ('student', 'Student'),
        ('lecturer', 'Lecturer'),
    ]
    
    password1 = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password', 'placeholder': 'Create a password'}),
    )
    password2 = forms.CharField(
        label='Confirm Password',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password', 'placeholder': 'Repeat your password'}),
    )
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.RadioSelect)

    class Meta:
        model = User
        fields = ('salutation', 'first_name', 'last_name', 'username', 'email')
        labels = {
            'email': 'Institutional email',
            'first_name': 'First name',
            'last_name': 'Last name',
        }
        help_texts = {'email': '', 'username': ''}
        widgets = {
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name', 'placeholder': 'Jane'}),
            'last_name': forms.TextInput(attrs={'autocomplete': 'family-name', 'placeholder': 'Wanjiku'}),
            'username': forms.TextInput(attrs={'autocomplete': 'username', 'placeholder': 'e.g. jwanjiku'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email', 'placeholder': 'you@students.ttu.ac.ke'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['salutation'].required = False

    def clean_email(self):
        email = self.cleaned_data.get('email', '').lower().strip()

        if not email:
            raise ValidationError('Email is required for registration.')

        # Check uniqueness - do case-insensitive comparison
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("This email is already registered.")

        return email

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            raise ValidationError("Passwords do not match.")

        # Enforce AUTH_PASSWORD_VALIDATORS (length, common, numeric, similarity)
        if password2:
            from django.contrib.auth.password_validation import validate_password
            candidate = User(
                username=self.cleaned_data.get('username', ''),
                email=self.cleaned_data.get('email', ''),
                first_name=self.cleaned_data.get('first_name', ''),
                last_name=self.cleaned_data.get('last_name', ''),
            )
            validate_password(password2, user=candidate)

        return password2

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get('email', '').lower().strip()
        role = cleaned_data.get('role')

        # Enforce role selection
        if not role:
            self.add_error('role', 'Role selection is required.')
            return cleaned_data

        # Enforce email presence
        if not email:
            self.add_error('email', 'Email is required for registration.')
            return cleaned_data

        # Domain patterns
        domain_patterns = {
            'student': f'^[a-zA-Z0-9._%+-]+@{STUDENT_EMAIL_DOMAIN}$',
            'lecturer': f'^[a-zA-Z0-9._%+-]+@{LECTURER_EMAIL_DOMAIN}$'
        }

        pattern = domain_patterns.get(role)
        if pattern and not re.match(pattern, email):
            # Custom friendly error message
            example_email = (
                f"someone@{STUDENT_EMAIL_DOMAIN}" if role == "student" else f"someone@{LECTURER_EMAIL_DOMAIN}"
            )
            self.add_error(
                'email',
                f'Invalid email for {role}. Use your institutional email like: {example_email}'
            )

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])

        # Assign role flags (your model must have these)
        role = self.cleaned_data['role']
        user.is_student = (role == 'student')
        user.is_lecturer = (role == 'lecturer')

        if commit:
            user.save()

        return user       
    
    # ===== Allauth Compatibility Methods =====
    def custom_signup(self, request, user):
        """Optional: For additional user setup."""
        pass

    def try_save(self, request):
        """
        Required by allauth to return (user, None).
        """
        user = self.save()
        return (user, None)
    
    @property
    def by_passkey(self):        
        return False

class CustomSignupForm(CustomUserCreationForm):
    salutation = forms.ChoiceField(
        choices=User.SALUTATION_CHOICES, 
        label='Salutation', 
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    first_name = forms.CharField(max_length=30, label='First Name')
    last_name = forms.CharField(max_length=30, label='Last Name')
    course = forms.CharField(max_length=100, label='Course/Program', required=False)
    school = forms.ChoiceField(choices=User.SCHOOL_CHOICES, label='School')
    
    is_student = forms.BooleanField(required=False, label='Register as Student')
    is_lecturer = forms.BooleanField(required=False, label='Register as Lecturer')
    
    def clean(self):
        cleaned_data = super().clean()
        is_student = cleaned_data.get('is_student')
        is_lecturer = cleaned_data.get('is_lecturer')
        
        # Ensure at least one role is selected
        if not is_student and not is_lecturer:
            raise forms.ValidationError("Please select at least one role: Student or Lecturer")
            
        # Lecturer shouldn't need to specify a course
        if is_lecturer and not is_student and cleaned_data.get('course'):
            cleaned_data['course'] = None
            
        return cleaned_data
    
    def save(self, request):
        user = super().save(request)
        user.salutation = self.cleaned_data['salutation']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.course = self.cleaned_data['course']
        user.school = self.cleaned_data['school']
        user.is_student = self.cleaned_data['is_student']
        user.is_lecturer = self.cleaned_data['is_lecturer']
        user.save()
        return user

class StudentRatingForm(forms.ModelForm):
    class Meta:
        model = StudentRating
        fields = ['score', 'comment']
        widgets = {
            'score': forms.RadioSelect(),
            'comment': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Optional comment about the student\'s behavior'}),
        }

class UserProfileForm(forms.ModelForm):
    """Form for updating user profile information"""
    
    class Meta:
        model = User
        fields = [
            'salutation', 
            'first_name', 
            'last_name', 
            'email',
            'school', 
            'course'
        ]
        widgets = {
            'salutation': forms.Select(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'school': forms.Select(attrs={'class': 'form-control'}),
            'course': forms.TextInput(attrs={'class': 'form-control'}),
        }
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        
        # Add help texts
        self.fields['school'].help_text = "Select your academic school"
        self.fields['course'].help_text = "Enter your program or course of study"
        
        # Update labels
        self.fields['first_name'].label = "First Name"
        self.fields['last_name'].label = "Last Name"

class AttendanceForm(forms.ModelForm):
    """Form for recording attendance"""
    class Meta:
        model = ComputerBookingAttendance
        fields = ['status', 'notes', 'check_out_time']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'check_out_time': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
        }

class BulkAttendanceForm(forms.Form):
    """Form for bulk attendance submission"""
    # This is just a placeholder - the actual form will be built dynamically
    pass