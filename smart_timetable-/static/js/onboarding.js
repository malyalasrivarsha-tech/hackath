/**
 * Onboarding multi-step form: student vs working, then conditional step 2.
 */
(function() {
    const form = document.getElementById('onboardingForm');
    const step1 = document.getElementById('step1');
    const step2Student = document.getElementById('step2Student');
    const step2Working = document.getElementById('step2Working');
    const nextFrom1 = document.getElementById('nextFrom1');
    const backTo1 = document.getElementById('backTo1');
    const backTo1Work = document.getElementById('backTo1Work');

    nextFrom1.addEventListener('click', function() {
        const who = form.querySelector('input[name="who"]:checked');
        if (!who) {
            alert('Please select Student or Working Professional.');
            return;
        }
        document.getElementById('userType').value = who.value;
        step1.classList.remove('active');
        if (who.value === 'student') {
            step2Student.classList.add('active');
        } else {
            step2Working.classList.add('active');
        }
    });

    backTo1.addEventListener('click', function() {
        step2Student.classList.remove('active');
        step1.classList.add('active');
    });
    backTo1Work.addEventListener('click', function() {
        step2Working.classList.remove('active');
        step1.classList.add('active');
    });

    const hasExistingStudent = document.getElementById('hasExistingScheduleStudent');
    const hasExistingWork = document.getElementById('hasExistingScheduleWork');
    const blockStudent = document.getElementById('existingBlockStudent');
    const blockWork = document.getElementById('existingBlockWork');
    if (hasExistingStudent) hasExistingStudent.addEventListener('change', function() { blockStudent.style.display = this.checked ? 'block' : 'none'; });
    if (hasExistingWork) hasExistingWork.addEventListener('change', function() { blockWork.style.display = this.checked ? 'block' : 'none'; });
    if (blockStudent) blockStudent.style.display = hasExistingStudent && hasExistingStudent.checked ? 'block' : 'none';
    if (blockWork) blockWork.style.display = hasExistingWork && hasExistingWork.checked ? 'block' : 'none';

    form.addEventListener('submit', function(e) {
        e.preventDefault();
        const userType = document.getElementById('userType').value;
        let payload = {
            user_type: userType,
            name: (userType === 'student' ? document.getElementById('name').value : document.getElementById('nameWork').value).trim() || 'User',
        };
        if (userType === 'student') {
            const ed = form.querySelector('input[name="education_level_s"]:checked');
            const sp = form.querySelector('input[name="study_pref_s"]:checked');
            payload.education_level = ed ? ed.value : null;
            payload.study_preference = sp ? sp.value : 'day';
            payload.available_hours = parseFloat(document.getElementById('availableHoursStudent').value) || 2;
            if (hasExistingStudent && hasExistingStudent.checked) {
                const daysRad = form.querySelector('input[name="existing_days_s"]:checked');
                payload.existing_schedule = [{
                    label: document.getElementById('existingLabelStudent').value.trim() || 'College',
                    day_start: daysRad && daysRad.value === 'alldays' ? 0 : 0,
                    day_end: daysRad && daysRad.value === 'alldays' ? 6 : 4,
                    time_start: document.getElementById('existingStartStudent').value || '09:00',
                    time_end: document.getElementById('existingEndStudent').value || '14:00'
                }];
            } else {
                payload.existing_schedule = [];
            }
        } else {
            payload.work_start = document.getElementById('workStartW').value || '09:00';
            payload.work_end = document.getElementById('workEndW').value || '17:00';
            const f = form.querySelector('input[name="focus_w"]:checked');
            payload.focus_time = f ? f.value : 'after_work';
            payload.available_hours = parseFloat(document.getElementById('availableHoursWork').value) || 2;
            if (hasExistingWork && hasExistingWork.checked) {
                const daysRad = form.querySelector('input[name="existing_days_w"]:checked');
                payload.existing_schedule = [{
                    label: document.getElementById('existingLabelWork').value.trim() || 'Other',
                    day_start: daysRad && daysRad.value === 'alldays' ? 0 : 0,
                    day_end: daysRad && daysRad.value === 'alldays' ? 6 : 4,
                    time_start: document.getElementById('existingStartWork').value || '18:00',
                    time_end: document.getElementById('existingEndWork').value || '19:00'
                }];
            } else {
                payload.existing_schedule = [];
            }
        }

        fetch('/api/onboarding', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        })
            .then(function(r) {
                if (r.status === 401 || r.status === 400) {
                    return r.json().then(function(d) {
                        throw new Error(d.error || 'Request failed');
                    });
                }
                return r.json();
            })
            .then(function(data) {
                if (data.redirect) {
                    window.location.href = data.redirect;
                } else {
                    window.location.href = '/dashboard';
                }
            })
            .catch(function(err) {
                alert(err.message || 'Something went wrong. Please try again.');
            });
    });
})();
