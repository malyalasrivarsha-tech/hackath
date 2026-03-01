/**
 * Study rooms: list, create, join, room detail with members and activity. Poll activity every 10s when viewing a room.
 */
(function() {
    const roomsList = document.getElementById('roomsList');
    const roomDetailPanel = document.getElementById('roomDetailPanel');
    const roomDetailContent = document.getElementById('roomDetailContent');
    let selectedRoomId = null;
    let activityPollInterval = null;

    function loadRooms() {
        fetch('/api/rooms').then(r => r.json()).then(rooms => {
            roomsList.innerHTML = rooms.length ? rooms.map(r => `
                <li class="room-item ${r.id === selectedRoomId ? 'active' : ''}" data-id="${r.id}">
                    <span class="room-name">${escapeHtml(r.name)}</span>
                    <span class="room-meta">${r.member_count || 0} members</span>
                </li>
            `).join('') : '<li class="empty">No rooms yet. Create or join one.</li>';
            roomsList.querySelectorAll('.room-item[data-id]').forEach(el => {
                el.addEventListener('click', function() {
                    selectedRoomId = parseInt(this.dataset.id, 10);
                    loadRooms();
                    loadRoomDetail(selectedRoomId);
                    startActivityPoll();
                });
            });
        }).catch(() => { roomsList.innerHTML = '<li class="empty">Could not load rooms.</li>'; });
    }

    function loadRoomDetail(rid) {
        if (!rid) {
            roomDetailContent.innerHTML = '<p class="empty-state">Select a room or create one.</p>';
            return;
        }
        fetch('/api/rooms/' + rid).then(r => r.json()).then(data => {
            const members = data.members || [];
            const totalMin = data.total_study_minutes || 0;
            const activeCount = members.filter(m => m.status === 'active' || m.status === 'studying').length;
            function mascotMode(status) {
                const s = status || 'offline';
                if (s === 'dnd') return 'dnd';
                if (s === 'sleep' || s === 'offline') return 'sleep';
                return 'studying';
            }
            roomDetailContent.innerHTML = `
                <div class="room-detail-header">
                    <h3>${escapeHtml(data.name)}</h3>
                    <p class="room-join-code">Code: <strong>${escapeHtml(data.join_code)}</strong></p>
                </div>
                <div class="room-stats">
                    <span>${members.length} members</span>
                    <span>${activeCount} active</span>
                    <span>${Math.floor(totalMin / 60)}h study (7d)</span>
                </div>
                <div class="room-members">
                    <h4>Members</h4>
                    <ul class="member-list">
                        ${members.map(m => `
                            <li class="member-item status-${m.status || 'offline'}">
                                <div class="member-mascot" data-mascot="${mascotMode(m.status)}"></div>
                                <span class="member-name">${escapeHtml(m.display_name)}</span>
                                <span class="member-status">${(m.status || 'offline')}</span>
                            </li>
                        `).join('')}
                    </ul>
                </div>
                <div class="room-activity-buttons">
                    <button type="button" class="btn btn-primary" id="btnImStudying">Studying</button>
                    <button type="button" class="btn btn-secondary" id="btnSleep">Sleep</button>
                    <button type="button" class="btn btn-secondary" id="btnDnd">DND</button>
                </div>
            `;
            if (window.Mascot) {
                roomDetailContent.querySelectorAll('.member-mascot').forEach(function(el) {
                    const mode = el.getAttribute('data-mascot') || 'studying';
                    const wrap = Mascot.get(mode, { size: 48, className: 'mascot-small' });
                    el.appendChild(wrap);
                });
            }
            const btn = document.getElementById('btnImStudying');
            if (btn) btn.addEventListener('click', () => sendActivity('studying', rid));
            const btnSleep = document.getElementById('btnSleep');
            if (btnSleep) btnSleep.addEventListener('click', () => sendActivity('sleep', rid));
            const btnDnd = document.getElementById('btnDnd');
            if (btnDnd) btnDnd.addEventListener('click', () => sendActivity('dnd', rid));
        }).catch(() => {
            roomDetailContent.innerHTML = '<p class="empty-state">Could not load room.</p>';
        });
    }

    function sendActivity(status, roomId) {
        fetch('/api/activity', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: status || 'active', room_id: roomId || selectedRoomId }),
        }).catch(() => {});
    }

    function startActivityPoll() {
        if (activityPollInterval) clearInterval(activityPollInterval);
        activityPollInterval = setInterval(function() {
            sendActivity(selectedRoomId ? 'studying' : 'active', selectedRoomId);
            if (selectedRoomId) loadRoomDetail(selectedRoomId);
        }, 10000);
    }

    function stopActivityPoll() {
        if (activityPollInterval) {
            clearInterval(activityPollInterval);
            activityPollInterval = null;
        }
    }

    document.getElementById('openCreateRoom').addEventListener('click', function() {
        document.getElementById('createRoomName').value = 'Study Room';
        document.getElementById('modalCreateRoom').classList.add('open');
    });
    document.getElementById('openJoinRoom').addEventListener('click', function() {
        document.getElementById('joinCode').value = '';
        document.getElementById('joinDisplayName').value = '';
        document.getElementById('modalJoinRoom').classList.add('open');
    });

    document.getElementById('formCreateRoom').addEventListener('submit', function(e) {
        e.preventDefault();
        const name = document.getElementById('createRoomName').value.trim() || 'Study Room';
        fetch('/api/rooms', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: name }),
        }).then(r => r.json()).then(data => {
            document.getElementById('modalCreateRoom').classList.remove('open');
            loadRooms();
            selectedRoomId = data.id;
            loadRooms();
            loadRoomDetail(data.id);
            startActivityPoll();
        }).catch(() => alert('Failed to create room.'));
    });

    document.getElementById('formJoinRoom').addEventListener('submit', function(e) {
        e.preventDefault();
        const code = document.getElementById('joinCode').value.trim().toUpperCase();
        const displayName = document.getElementById('joinDisplayName').value.trim() || 'Guest';
        if (!code) {
            alert('Enter the room code.');
            return;
        }
        fetch('/api/rooms/join', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ join_code: code, display_name: displayName }),
        }).then(r => {
            return r.json().then(data => ({ ok: r.ok, data }));
        }).then(({ ok, data }) => {
            document.getElementById('modalJoinRoom').classList.remove('open');
            if (!ok) {
                alert(data.error || 'Could not join room.');
                return;
            }
            if (data.room_id) {
                loadRooms();
                selectedRoomId = data.room_id;
                loadRooms();
                loadRoomDetail(data.room_id);
                startActivityPoll();
            }
        }).catch(() => alert('Could not join room.'));
    });

    document.querySelectorAll('.modal [data-close]').forEach(btn => {
        btn.addEventListener('click', function() {
            document.getElementById(btn.dataset.close).classList.remove('open');
        });
    });

    function escapeHtml(s) {
        const d = document.createElement('div');
        d.textContent = s;
        return d.innerHTML;
    }

    loadRooms();
    sendActivity('active');
})();
