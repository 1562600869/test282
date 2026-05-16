let currentUser = null;

function showMessage(text, type = 'success') {
    const msg = document.getElementById('message');
    msg.textContent = text;
    msg.className = `message ${type}`;
    msg.style.display = 'block';
    setTimeout(() => {
        msg.style.display = 'none';
    }, 3000);
}

async function register() {
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    
    if (!username || !password) {
        showMessage('请输入用户名和密码', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        const data = await res.json();
        
        if (data.success) {
            showMessage('注册成功，请登录');
        } else {
            showMessage(data.error || '注册失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

async function login() {
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    
    if (!username || !password) {
        showMessage('请输入用户名和密码', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        const data = await res.json();
        
        if (data.success) {
            currentUser = data.user;
            showMainSection();
            showMessage('登录成功');
        } else {
            showMessage(data.error || '登录失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

function logout() {
    currentUser = null;
    document.getElementById('auth-section').style.display = 'block';
    document.getElementById('main-section').style.display = 'none';
    document.getElementById('username').value = '';
    document.getElementById('password').value = '';
    showMessage('已退出登录');
}

function showMainSection() {
    document.getElementById('auth-section').style.display = 'none';
    document.getElementById('main-section').style.display = 'block';
    document.getElementById('welcome-username').textContent = currentUser.username;
    updateUserInfo();
    loadBikes();
    loadParkingSpots();
    loadStats();
    loadRideHistory();
}

function updateUserInfo() {
    document.getElementById('user-balance').textContent = currentUser.balance;
    document.getElementById('deposit-status').textContent = currentUser.deposit_paid ? '已支付' : '未支付';
    
    if (currentUser.deposit_paid) {
        document.getElementById('pay-deposit-btn').style.display = 'none';
    }
    
    if (currentUser.current_ride) {
        document.getElementById('current-ride-info').style.display = 'block';
        document.getElementById('riding-bike').textContent = currentUser.current_ride;
        document.getElementById('end-ride-section').style.display = 'block';
    } else {
        document.getElementById('current-ride-info').style.display = 'none';
        document.getElementById('end-ride-section').style.display = 'none';
    }
}

function showTab(tabName) {
    document.querySelectorAll('.tab-content').forEach(el => el.style.display = 'none');
    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
    
    document.getElementById(`${tabName}-tab`).style.display = 'block';
    event.target.classList.add('active');
    
    if (tabName === 'bikes') loadBikes();
    if (tabName === 'parking') loadParkingSpots();
    if (tabName === 'stats') loadStats();
    if (tabName === 'history') loadRideHistory();
}

async function startRide() {
    const bikeId = document.getElementById('bike-id-input').value;
    
    if (!bikeId) {
        showMessage('请输入车辆编号', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/start-ride', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: currentUser.username, bike_id: bikeId })
        });
        const data = await res.json();
        
        if (data.success) {
            currentUser.current_ride = bikeId;
            updateUserInfo();
            showMessage('骑行开始！');
        } else {
            showMessage(data.error || '开始骑行失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

async function endRide() {
    const lat = parseFloat(document.getElementById('end-lat').value);
    const lng = parseFloat(document.getElementById('end-lng').value);
    
    if (isNaN(lat) || isNaN(lng)) {
        showMessage('请输入有效的坐标', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/end-ride', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: currentUser.username, lat, lng })
        });
        const data = await res.json();
        
        if (data.success) {
            currentUser.current_ride = null;
            currentUser.balance = data.balance;
            updateUserInfo();
            
            let msg = `骑行结束！时长：${data.duration}分钟，费用：${data.cost}分`;
            if (!data.in_parking) {
                msg += '（含违停罚款100分）';
            }
            showMessage(msg);
        } else {
            showMessage(data.error || '结束骑行失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

async function loadBikes() {
    try {
        const res = await fetch('/api/bikes');
        const data = await res.json();
        const bikes = data.bikes || {};
        
        const statusMap = {
            'available': ['可用', 'status-available'],
            'riding': ['骑行中', 'status-riding'],
            'maintenance': ['维修中', 'status-maintenance'],
            'scrapped': ['报废', 'status-scrapped']
        };
        
        let html = '';
        for (const [id, bike] of Object.entries(bikes)) {
            const [statusText, statusClass] = statusMap[bike.status] || ['未知', ''];
            html += `
                <div class="bike-card">
                    <h4>🚲 车辆编号：${bike.id}</h4>
                    <p>型号：${bike.model}</p>
                    <p>位置：${bike.lat}, ${bike.lng}</p>
                    <span class="status ${statusClass}">${statusText}</span>
                    <div class="bike-actions">
                        <button onclick="updateBikeStatus('${bike.id}', 'available')">设为可用</button>
                        <button onclick="updateBikeStatus('${bike.id}', 'maintenance')">设为维修</button>
                    </div>
                </div>
            `;
        }
        
        document.getElementById('bikes-list').innerHTML = html || '<p>暂无车辆</p>';
    } catch (e) {
        console.error(e);
    }
}

async function updateBikeStatus(bikeId, status) {
    try {
        const res = await fetch(`/api/bikes/${bikeId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status })
        });
        const data = await res.json();
        
        if (data.success) {
            showMessage('车辆状态已更新');
            loadBikes();
        } else {
            showMessage(data.error || '更新失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

function showAddBikeForm() {
    document.getElementById('add-bike-form').style.display = 'block';
}

function hideAddBikeForm() {
    document.getElementById('add-bike-form').style.display = 'none';
}

async function addBike() {
    const model = document.getElementById('new-bike-model').value;
    const status = document.getElementById('new-bike-status').value;
    const lat = document.getElementById('new-bike-lat').value;
    const lng = document.getElementById('new-bike-lng').value;
    
    try {
        const res = await fetch('/api/bikes', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ model, status, lat, lng })
        });
        const data = await res.json();
        
        if (data.success) {
            showMessage('车辆添加成功');
            hideAddBikeForm();
            loadBikes();
        } else {
            showMessage(data.error || '添加失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

async function loadParkingSpots() {
    try {
        const res = await fetch('/api/parking-spots');
        const data = await res.json();
        const spots = data.parking_spots || [];
        
        let html = '';
        for (const spot of spots) {
            html += `
                <div class="parking-item">
                    <h4>📍 ${spot.name}</h4>
                    <p>坐标：${spot.lat}, ${spot.lng}</p>
                    <p>半径：${spot.radius}米</p>
                </div>
            `;
        }
        
        document.getElementById('parking-list').innerHTML = html || '<p>暂无停车点</p>';
    } catch (e) {
        console.error(e);
    }
}

function showAddParkingForm() {
    document.getElementById('add-parking-form').style.display = 'block';
}

function hideAddParkingForm() {
    document.getElementById('add-parking-form').style.display = 'none';
}

async function addParkingSpot() {
    const name = document.getElementById('new-parking-name').value;
    const lat = document.getElementById('new-parking-lat').value;
    const lng = document.getElementById('new-parking-lng').value;
    const radius = document.getElementById('new-parking-radius').value;
    
    if (!name || !lat || !lng) {
        showMessage('请填写完整信息', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/parking-spots', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, lat, lng, radius })
        });
        const data = await res.json();
        
        if (data.success) {
            showMessage('停车点添加成功');
            hideAddParkingForm();
            loadParkingSpots();
        } else {
            showMessage(data.error || '添加失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

async function loadStats() {
    try {
        const res = await fetch('/api/stats');
        const data = await res.json();
        
        document.getElementById('stat-active-bikes').textContent = data.active_bikes;
        document.getElementById('stat-today-rides').textContent = data.today_rides;
        document.getElementById('stat-revenue').textContent = data.revenue;
        document.getElementById('stat-broken').textContent = data.broken_bikes;
    } catch (e) {
        console.error(e);
    }
}

async function loadRideHistory() {
    try {
        const res = await fetch(`/api/user/rides/${currentUser.username}`);
        const data = await res.json();
        const rides = data.rides || [];
        
        let html = '';
        for (const ride of rides) {
            const startTime = new Date(ride.start_time).toLocaleString();
            const endTime = ride.end_time ? new Date(ride.end_time).toLocaleString() : '进行中';
            
            html += `
                <div class="history-item">
                    <p>🚲 车辆编号：${ride.bike_id}</p>
                    <p>开始：${startTime}</p>
                    <p>结束：${endTime}</p>
                    <p>时长：${ride.duration || 0}分钟</p>
                    <p class="cost">费用：${ride.cost || 0}分</p>
                </div>
            `;
        }
        
        document.getElementById('ride-history-list').innerHTML = html || '<p>暂无骑行记录</p>';
    } catch (e) {
        console.error(e);
    }
}

async function recharge() {
    const amount = parseInt(document.getElementById('recharge-amount').value);
    
    if (!amount || amount <= 0) {
        showMessage('请输入有效的充值金额', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/recharge', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: currentUser.username, amount })
        });
        const data = await res.json();
        
        if (data.success) {
            currentUser.balance = data.balance;
            updateUserInfo();
            showMessage(`充值成功！当前余额：${data.balance}分`);
        } else {
            showMessage(data.error || '充值失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}

async function payDeposit() {
    if (currentUser.balance < 9900) {
        showMessage('余额不足，请先充值', 'error');
        return;
    }
    
    try {
        const res = await fetch('/api/pay-deposit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: currentUser.username })
        });
        const data = await res.json();
        
        if (data.success) {
            currentUser.balance = data.balance;
            currentUser.deposit_paid = true;
            updateUserInfo();
            showMessage('押金支付成功！');
        } else {
            showMessage(data.error || '支付失败', 'error');
        }
    } catch (e) {
        showMessage('网络错误', 'error');
    }
}
