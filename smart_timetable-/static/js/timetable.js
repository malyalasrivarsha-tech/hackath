/**
 * Timetable view: daily, weekly, calendar. Task CRUD, drag-to-reschedule.
 */
(function() {
    const viewDaily = document.getElementById('viewDaily');
    const viewWeekly = document.getElementById('viewWeekly');
    const viewCalendar = document.getElementById('viewCalendar');
    const dayColumns = document.getElementById('dayColumns');
    const weekGrid = document.getElementById('weekGrid');
    const calendarGrid = document.getElementById('calendarGrid');
    const currentRange = document.getElementById('currentRange');
    const prevDay = document.getElementById('prevDay');
    const nextDay = document.getElementById('nextDay');
    const modalTask = document.getElementById('modalTask');
    const formTask = document.getElementById('formTask');

    let currentDate = new Date();
    let currentView = 'daily';
    let tasks = [];
    let subjects = [];
    let goals = [];

    function fmtDate(d) {
        return d.toISOString().slice(0, 10);
    }
    function fmtShort(d) {
        return d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
    }

    function loadSubjects() {
        return fetch('/api/subjects').then(r => r.json()).then(s => { subjects = s; return s; });
    }
    function loadGoals() {
        return fetch('/api/goals').then(r => r.json()).then(g => { goals = g; return g; });
    }
    function loadTasks(start, end) {
        const startStr = start ? fmtDate(start) : '';
        const endStr = end ? fmtDate(end) : '';
        const url = startStr && endStr ? `/api/tasks?view=range&start=${startStr}&end=${endStr}` : '/api/tasks';
        return fetch(url).then(r => r.json()).then(t => { tasks = t; return t; });
    }

    function renderDaily() {
        const d = new Date(currentDate);
        const dayStr = fmtDate(d);
        currentRange.textContent = fmtShort(d);
        dayColumns.innerHTML = '<div class="day-column"><h4>' + fmtShort(d) + '</h4><div class="day-slots" id="daySlots"></div></div>';
        const daySlots = document.getElementById('daySlots');
        const dayTasks = tasks.filter(t => t.scheduled_date === dayStr).sort((a, b) => (a.scheduled_time || '').localeCompare(b.scheduled_time || ''));
        const hourSlots = [];
        for (let h = 6; h <= 22; h++) {
            const time = (h < 10 ? '0' : '') + h + ':00';
            const slotTasks = dayTasks.filter(t => (t.scheduled_time || '').startsWith((h < 10 ? '0' : '') + h));
            hourSlots.push(`<div class="hour-row" data-time="${time}">
                <span class="hour-label">${time}</span>
                <div class="hour-tasks">${slotTasks.map(t => taskCard(t)).join('')}</div>
            </div>`);
        }
        daySlots.innerHTML = hourSlots.join('');
        bindTaskCards(daySlots);
    }

    function taskCard(t) {
        const subColor = t.subject_color || '#6366f1';
        return `<div class="task-card ${t.completed ? 'completed' : ''}" data-id="${t.id}" draggable="true" style="--task-color:${subColor}">
            <div class="task-card-body">
                <span class="task-card-title">${escapeHtml(t.title)}</span>
                ${t.subject_name ? `<span class="task-card-subject">${escapeHtml(t.subject_name)}</span>` : ''}
                <span class="task-card-duration">${t.duration_minutes || 60} min</span>
            </div>
            <div class="task-card-actions">
                <input type="checkbox" ${t.completed ? 'checked' : ''} class="task-complete" />
                <div class="task-card-menu">
                    <button type="button" class="btn-icon task-menu-trigger" aria-label="Options">⋯</button>
                    <div class="task-dropdown" style="display: none;">
                        <button type="button" class="task-dropdown-item edit-task" data-id="${t.id}">Edit</button>
                        <button type="button" class="task-dropdown-item delete-task" data-id="${t.id}">Delete</button>
                    </div>
                </div>
            </div>
        </div>`;
    }
    function escapeHtml(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

    function bindTaskCards(container) {
        if (!container) return;
        container.querySelectorAll('.task-complete').forEach(cb => {
            cb.addEventListener('change', function() {
                const card = this.closest('.task-card');
                const id = card && card.dataset.id;
                if (!id) return;
                fetch('/api/tasks/' + id, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ completed: this.checked }) })
                    .then(() => { card.classList.toggle('completed', this.checked); });
            });
        });
        container.querySelectorAll('.task-menu-trigger').forEach(btn => {
            btn.addEventListener('click', function(e) {
                e.stopPropagation();
                const parent = container.closest('.view-panel') || document;
                const open = parent.querySelector('.task-dropdown[style="display: block;"]');
                if (open && open !== this.nextElementSibling) open.style.display = 'none';
                const dd = this.nextElementSibling;
                dd.style.display = dd.style.display === 'block' ? 'none' : 'block';
            });
        });
        container.querySelectorAll('.edit-task').forEach(btn => {
            btn.addEventListener('click', function(e) { e.stopPropagation(); openTaskModal(this.dataset.id); this.closest('.task-dropdown') && (this.closest('.task-dropdown').style.display = 'none'); });
        });
        container.querySelectorAll('.delete-task').forEach(btn => {
            btn.addEventListener('click', function(e) {
                e.stopPropagation();
                if (!confirm('Delete this task?')) return;
                fetch('/api/tasks/' + this.dataset.id, { method: 'DELETE' }).then(() => refresh());
            });
        });
        container.querySelectorAll('.task-card[draggable]').forEach(card => {
            card.addEventListener('dragstart', function(e) {
                e.dataTransfer.setData('text/plain', this.dataset.id);
                this.classList.add('dragging');
            });
            card.addEventListener('dragend', function() { this.classList.remove('dragging'); });
        });
        container.querySelectorAll('.hour-row').forEach(row => {
            row.addEventListener('dragover', function(e) {
                e.preventDefault();
                this.classList.add('drop-over');
            });
            row.addEventListener('dragleave', function() { this.classList.remove('drop-over'); });
            row.addEventListener('drop', function(e) {
                e.preventDefault();
                this.classList.remove('drop-over');
                const id = e.dataTransfer.getData('text/plain');
                const time = this.dataset.time;
                const date = currentView === 'daily' ? fmtDate(currentDate) : null;
                if (!id) return;
                fetch('/api/tasks/' + id, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scheduled_date: date || fmtDate(currentDate), scheduled_time: time }) })
                    .then(() => refresh());
            });
        });
    }

    function renderWeekly() {
        const start = new Date(currentDate);
        start.setDate(start.getDate() - start.getDay());
        const end = new Date(start);
        end.setDate(end.getDate() + 6);
        currentRange.textContent = fmtShort(start) + ' – ' + fmtShort(end);
        const days = [];
        for (let i = 0; i < 7; i++) {
            const d = new Date(start);
            d.setDate(d.getDate() + i);
            days.push(d);
        }
        weekGrid.innerHTML = days.map(d => {
            const dayStr = fmtDate(d);
            const dayTasks = tasks.filter(t => t.scheduled_date === dayStr).sort((a, b) => (a.scheduled_time || '').localeCompare(b.scheduled_time || ''));
            return `<div class="week-day">
                <h4>${fmtShort(d)}</h4>
                <div class="week-day-tasks" data-date="${dayStr}">${dayTasks.map(t => taskCard(t)).join('')}</div>
            </div>`;
        }).join('');
        weekGrid.querySelectorAll('.week-day').forEach(dayCol => bindTaskCards(dayCol));
    }

    function renderCalendar() {
        const y = currentDate.getFullYear();
        const m = currentDate.getMonth();
        const first = new Date(y, m, 1);
        const last = new Date(y, m + 1, 0);
        const startPad = first.getDay();
        const daysInMonth = last.getDate();
        currentRange.textContent = first.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
        const startDate = new Date(first);
        startDate.setDate(startDate.getDate() - startPad);
        const cells = [];
        for (let i = 0; i < 42; i++) {
            const d = new Date(startDate);
            d.setDate(startDate.getDate() + i);
            const dayStr = fmtDate(d);
            const dayTasks = tasks.filter(t => t.scheduled_date === dayStr);
            const isCurrentMonth = d.getMonth() === m;
            const isToday = dayStr === fmtDate(new Date());
            cells.push(`<div class="cal-cell ${isCurrentMonth ? '' : 'other-month'} ${isToday ? 'today' : ''}" data-date="${dayStr}">
                <span class="cal-num">${d.getDate()}</span>
                <div class="cal-events">${dayTasks.slice(0, 3).map(t => `<div class="cal-event" style="--c:${t.subject_color||'#6366f1'}" title="${escapeHtml(t.title)}">${escapeHtml(t.title).slice(0, 15)}</div>`).join('')}</div>
            </div>`);
        }
        calendarGrid.innerHTML = '<div class="cal-weekday-headers"><span>Sun</span><span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span><span>Sat</span></div><div class="cal-body">' + cells.join('') + '</div>';
        calendarGrid.querySelectorAll('.cal-cell').forEach(cell => {
            cell.addEventListener('click', () => {
                const date = cell.dataset.date;
                currentDate = new Date(date);
                document.querySelectorAll('.view-panel').forEach(p => p.classList.remove('active'));
                viewDaily.classList.add('active');
                document.querySelectorAll('.view-tabs .tab').forEach(t => t.classList.remove('active'));
                document.querySelector('.view-tabs .tab[data-view="daily"]').classList.add('active');
                currentView = 'daily';
                loadTasks(currentDate, currentDate).then(() => renderDaily());
            });
        });
    }

    function refresh() {
        if (currentView === 'daily') {
            loadTasks(currentDate, currentDate).then(() => renderDaily());
        } else if (currentView === 'weekly') {
            const start = new Date(currentDate);
            start.setDate(start.getDate() - start.getDay());
            const end = new Date(start);
            end.setDate(end.getDate() + 6);
            loadTasks(start, end).then(() => renderWeekly());
        } else {
            const y = currentDate.getFullYear();
            const m = currentDate.getMonth();
            loadTasks(new Date(y, m, 1), new Date(y, m + 1, 0)).then(() => renderCalendar());
        }
    }

    let currentTaskSubtasks = [];

    function renderSubtasksList(listEl, taskId) {
        listEl.innerHTML = currentTaskSubtasks.map(st => `
            <li class="subtask-item" data-id="${st.id}">
                <input type="checkbox" class="subtask-complete" ${st.completed ? 'checked' : ''} data-id="${st.id}" />
                <span class="subtask-title ${st.completed ? 'completed' : ''}">${escapeHtml(st.title)}</span>
                <button type="button" class="btn-icon subtask-delete" data-id="${st.id}" aria-label="Delete">×</button>
            </li>
        `).join('');
        listEl.querySelectorAll('.subtask-complete').forEach(cb => {
            cb.addEventListener('change', function() {
                const id = this.dataset.id;
                fetch('/api/subtasks/' + id, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ completed: this.checked }) })
                    .then(() => { const s = currentTaskSubtasks.find(x => x.id == id); if (s) s.completed = this.checked; });
                this.nextElementSibling.classList.toggle('completed', this.checked);
            });
        });
        listEl.querySelectorAll('.subtask-delete').forEach(btn => {
            btn.addEventListener('click', function() {
                const id = this.dataset.id;
                fetch('/api/subtasks/' + id, { method: 'DELETE' }).then(() => {
                    currentTaskSubtasks = currentTaskSubtasks.filter(x => x.id != id);
                    renderSubtasksList(listEl, taskId);
                });
            });
        });
    }

    function openTaskModal(editId) {
        document.getElementById('taskId').value = editId || '';
        document.getElementById('formTask').reset();
        document.getElementById('taskDuration').value = 60;
        document.getElementById('taskPriority').value = 2;
        const subjectSel = document.getElementById('taskSubject');
        subjectSel.innerHTML = '<option value="">—</option>' + subjects.map(s => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join('');
        const goalSel = document.getElementById('taskGoal');
        const subtasksList = document.getElementById('subtasksList');
        const addSubtaskBtn = document.getElementById('addSubtaskBtn');
        currentTaskSubtasks = [];
        function populateGoalAndOpen() {
            goalSel.innerHTML = '<option value="">— None (scheduled task)</option>' + (goals || []).map(function(goal) {
                return '<option value="' + goal.id + '">' + escapeHtml(goal.title) + '</option>';
            }).join('');
            if (editId) {
                fetch('/api/tasks/' + editId).then(r => r.json()).then(task => {
                    document.getElementById('taskTitle').value = task.title;
                    document.getElementById('taskSubject').value = task.subject_id || '';
                    document.getElementById('taskDate').value = task.scheduled_date || '';
                    document.getElementById('taskTime').value = (task.scheduled_time || '').slice(0, 5);
                    document.getElementById('taskDuration').value = task.duration_minutes || 60;
                    document.getElementById('taskDeadline').value = task.deadline || '';
                    document.getElementById('taskPriority').value = task.priority ?? 2;
                    document.getElementById('taskDescription').value = task.description || '';
                    goalSel.value = task.goal_id || '';
                    document.getElementById('btnReschedule').style.display = 'inline-block';
                    currentTaskSubtasks = task.subtasks || [];
                    renderSubtasksList(subtasksList, editId);
                }).catch(() => {
                    const t = tasks.find(x => x.id == editId);
                    if (t) {
                        document.getElementById('taskTitle').value = t.title;
                        document.getElementById('taskSubject').value = t.subject_id || '';
                        document.getElementById('taskDate').value = t.scheduled_date || '';
                        document.getElementById('taskTime').value = (t.scheduled_time || '').slice(0, 5);
                        document.getElementById('taskDuration').value = t.duration_minutes || 60;
                        document.getElementById('taskDeadline').value = t.deadline || '';
                        document.getElementById('taskPriority').value = t.priority ?? 2;
                        document.getElementById('taskDescription').value = t.description || '';
                        goalSel.value = t.goal_id || '';
                        document.getElementById('btnReschedule').style.display = 'inline-block';
                    }
                    renderSubtasksList(subtasksList, editId);
                });
                addSubtaskBtn.style.display = 'inline-block';
                addSubtaskBtn.onclick = function() {
                    const title = (prompt('Subtask title') || '').trim();
                    if (!title) return;
                    fetch('/api/tasks/' + editId + '/subtasks', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title }) })
                        .then(r => r.json()).then(st => { currentTaskSubtasks.push(st); renderSubtasksList(subtasksList, editId); });
                };
            } else {
                document.getElementById('taskDate').value = fmtDate(currentDate);
                document.getElementById('btnReschedule').style.display = 'none';
                renderSubtasksList(subtasksList, null);
                addSubtaskBtn.style.display = 'none';
            }
            modalTask.classList.add('open');
        }
        loadGoals().then(function(g) { goals = g || []; populateGoalAndOpen(); });
    }

    prevDay.addEventListener('click', () => {
        if (currentView === 'calendar') {
            currentDate.setMonth(currentDate.getMonth() - 1);
        } else {
            currentDate.setDate(currentDate.getDate() - (currentView === 'weekly' ? 7 : 1));
        }
        refresh();
    });
    nextDay.addEventListener('click', () => {
        if (currentView === 'calendar') {
            currentDate.setMonth(currentDate.getMonth() + 1);
        } else {
            currentDate.setDate(currentDate.getDate() + (currentView === 'weekly' ? 7 : 1));
        }
        refresh();
    });

    document.querySelectorAll('.view-tabs .tab').forEach(tab => {
        tab.addEventListener('click', function() {
            document.querySelectorAll('.view-tabs .tab').forEach(t => t.classList.remove('active'));
            this.classList.add('active');
            document.querySelectorAll('.view-panel').forEach(p => p.classList.remove('active'));
            currentView = this.dataset.view;
            if (currentView === 'daily') {
                viewDaily.classList.add('active');
                loadTasks(currentDate, currentDate).then(() => renderDaily());
            } else if (currentView === 'weekly') {
                viewWeekly.classList.add('active');
                const start = new Date(currentDate);
                start.setDate(start.getDate() - start.getDay());
                const end = new Date(start);
                end.setDate(end.getDate() + 6);
                loadTasks(start, end).then(() => renderWeekly());
            } else {
                viewCalendar.classList.add('active');
                const y = currentDate.getFullYear();
                const m = currentDate.getMonth();
                loadTasks(new Date(y, m, 1), new Date(y, m + 1, 0)).then(() => renderCalendar());
            }
        });
    });

    document.addEventListener('click', () => document.querySelectorAll('.task-dropdown').forEach(d => { if (d && d.style) d.style.display = 'none'; }));
    document.getElementById('openAddTask').addEventListener('click', () => openTaskModal());
    document.getElementById('openAddSubject').addEventListener('click', () => {
        document.getElementById('formSubject').reset();
        document.getElementById('subjectColor').value = '#6366f1';
        document.getElementById('modalSubject').classList.add('open');
    });
    document.getElementById('btnReschedule').addEventListener('click', function() {
        const id = document.getElementById('taskId').value;
        if (!id) return;
        fetch('/api/tasks/' + id + '/reschedule', { method: 'POST' }).then(r => r.json()).then(data => {
            if (data.success) {
                document.getElementById('taskDate').value = data.scheduled_date;
                document.getElementById('taskTime').value = data.scheduled_time;
                refresh();
            } else {
                alert(data.error || 'Could not reschedule');
            }
        });
    });

    formTask.addEventListener('submit', function(e) {
        e.preventDefault();
        const id = document.getElementById('taskId').value;
        const goalId = document.getElementById('taskGoal').value;
        const isGoalTask = !!goalId;
        const payload = {
            title: document.getElementById('taskTitle').value,
            subject_id: document.getElementById('taskSubject').value || null,
            scheduled_date: isGoalTask ? null : (document.getElementById('taskDate').value || null),
            scheduled_time: isGoalTask ? null : (document.getElementById('taskTime').value || null),
            duration_minutes: parseInt(document.getElementById('taskDuration').value, 10) || 60,
            deadline: document.getElementById('taskDeadline').value || null,
            priority: parseInt(document.getElementById('taskPriority').value, 10) || 2,
            description: document.getElementById('taskDescription').value,
            is_goal_task: isGoalTask ? 1 : 0,
            goal_id: isGoalTask ? parseInt(goalId, 10) : null
        };
        const url = id ? '/api/tasks/' + id : '/api/tasks';
        const method = id ? 'PUT' : 'POST';
        fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
            .then(r => r.json()).then(() => { modalTask.classList.remove('open'); refresh(); });
    });

    document.getElementById('formSubject').addEventListener('submit', function(e) {
        e.preventDefault();
        fetch('/api/subjects', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: document.getElementById('subjectName').value, color: document.getElementById('subjectColor').value })
        }).then(r => r.json()).then(() => {
            document.getElementById('modalSubject').classList.remove('open');
            loadSubjects().then(() => refresh());
        });
    });
    document.querySelectorAll('.modal [data-close]').forEach(btn => {
        btn.addEventListener('click', function() {
            document.getElementById(btn.dataset.close).classList.remove('open');
        });
    });

    loadSubjects().then(() => {
        loadTasks(currentDate, currentDate).then(() => {
            renderDaily();
            if (window.location.search.indexOf('add=1') !== -1) openTaskModal();
        });
    });
})();
