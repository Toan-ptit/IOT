function attachCopyListeners() {
    document.querySelectorAll('.copy-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            navigator.clipboard.writeText(btn.dataset.text)
                .then(() => alert('Đã sao chép thời gian!'))
                .catch(error => console.error('Lỗi khi sao chép:', error));
        });
    });
}

function showToast(message, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `fixed top-4 right-4 px-6 py-3 rounded-lg shadow-lg text-white ${type === 'success' ? 'bg-green-500' : 'bg-red-500'}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function fetchSensorData(page = 1) {
    const sensorType = document.getElementById('sensor-type').value;
    const value = document.getElementById('sensor-value').value;
    const date = document.getElementById('sensor-date').value;
    const limit = document.getElementById('page-limit').value;

    // Xây dựng URL với các tham số
    let url = `/data_sensor?limit=${limit}&page=${page}`;
    if (sensorType) url += `&sensor=${encodeURIComponent(sensorType)}`;
    if (value) url += `&value=${encodeURIComponent(value)}`;
    if (date) url += `&date=${encodeURIComponent(date)}`;

    // Hiển thị loading
    const loading = document.getElementById('loading');
    if (loading) loading.classList.remove('hidden');

    fetch(url, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! Status: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            if (data.status !== 'success') {
                showToast(data.message || 'Lỗi khi tìm kiếm dữ liệu', 'error');
                return;
            }

            // Cập nhật bảng dữ liệu
            const tbody = document.getElementById('sensor-table-body');
            tbody.innerHTML = '';
            data.sensor_data.forEach(row => {
                const tr = document.createElement('tr');
                tr.className = 'hover:bg-gray-100 transition-colors duration-150';
                tr.title = `${row.sensor_type === 'temperature' ? 'Nhiệt độ' : row.sensor_type === 'humidity' ? 'Độ ẩm' : 'Ánh sáng'} - ${row.value.toFixed(row.sensor_type === 'light' ? 0 : 1)} ${row.sensor_type === 'temperature' ? '°C' : row.sensor_type === 'humidity' ? '%' : 'lux'} - ${row.timestamp}`;

                tr.innerHTML = `
                    <td class="px-6 py-4 text-sm text-gray-600">${row.sensor_type === 'temperature' ? 'Nhiệt độ' : row.sensor_type === 'humidity' ? 'Độ ẩm' : 'Ánh sáng'}</td>
                    <td class="px-6 py-4 text-sm text-gray-600">${row.value.toFixed(row.sensor_type === 'light' ? 0 : 1)} ${row.sensor_type === 'temperature' ? '°C' : row.sensor_type === 'humidity' ? '%' : 'lux'}</td>
                    <td class="px-6 py-4 text-sm text-gray-600 time-col">${row.timestamp}</td>
                    <td class="px-6 py-4 text-sm">
                        <button class="copy-btn bg-orange-500 text-white px-3 py-1 rounded-lg hover:bg-orange-600 transition-colors duration-200" data-text="${row.timestamp}">
                            <i class="fas fa-copy mr-1"></i>Sao chép
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });

            // Cập nhật phân trang
            const pagination = document.querySelector('.pagination');
            if (pagination) {
                const pageControls = document.createElement('div');
                pageControls.className = 'page-controls flex gap-2';
                pageControls.innerHTML = `
                    <a href="/data_sensor?page=${data.current_page - 1}&limit=${data.page_limit}&sensor=${encodeURIComponent(sensorType)}&value=${encodeURIComponent(value)}&date=${encodeURIComponent(date)}" class="px-4 py-2 border border-gray-300 rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200 ${data.current_page === 1 ? 'opacity-50 cursor-not-allowed' : ''} transition-colors duration-200">« Trước</a>
                `;
                for (let i = Math.max(data.current_page - 2, 1); i < Math.min(data.current_page + 3, data.total_pages + 1); i++) {
                    pageControls.innerHTML += `
                        <a href="/data_sensor?page=${i}&limit=${data.page_limit}&sensor=${encodeURIComponent(sensorType)}&value=${encodeURIComponent(value)}&date=${encodeURIComponent(date)}" class="page-btn px-4 py-2 border border-gray-300 rounded-lg ${i === data.current_page ? 'bg-blue-500 text-white' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'} transition-colors duration-200">${i}</a>
                    `;
                }
                pageControls.innerHTML += `
                    <a href="/data_sensor?page=${data.current_page + 1}&limit=${data.page_limit}&sensor=${encodeURIComponent(sensorType)}&value=${encodeURIComponent(value)}&date=${encodeURIComponent(date)}" class="px-4 py-2 border border-gray-300 rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200 ${data.current_page === data.total_pages || data.total_pages === 0 ? 'opacity-50 cursor-not-allowed' : ''} transition-colors duration-200">Sau »</a>
                `;
                pagination.innerHTML = `
                    <div class="flex items-center gap-2">
                        <label for="page-limit" class="text-sm font-semibold text-gray-700">Số bản ghi mỗi trang:</label>
                        <select name="limit" id="page-limit" class="px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-white text-gray-700">
                            <option value="10" ${data.page_limit === 10 ? 'selected' : ''}>10</option>
                            <option value="20" ${data.page_limit === 20 ? 'selected' : ''}>20</option>
                            <option value="50" ${data.page_limit === 50 ? 'selected' : ''}>50</option>
                            <option value="100" ${data.page_limit === 100 ? 'selected' : ''}>100</option>
                        </select>
                    </div>
                    ${pageControls.outerHTML}
                `;
            }

            // Gắn lại sự kiện
            attachCopyListeners();
            attachSensorPaginationListeners();
        })
        .catch(error => {
            console.error('Lỗi khi tải dữ liệu cảm biến:', error);
            showToast('Lỗi khi tải dữ liệu cảm biến', 'error');
        })
        .finally(() => {
            if (loading) loading.classList.add('hidden');
        });
}

function attachSensorPaginationListeners() {
    document.querySelectorAll('.page-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const page = parseInt(btn.textContent);
            fetchSensorData(page);
        });
    });

    document.querySelectorAll('.pagination a').forEach(link => {
        link.addEventListener('click', (e) => {
            if (link.classList.contains('cursor-not-allowed')) {
                e.preventDefault();
                return;
            }
            e.preventDefault();
            const url = new URL(link.href);
            const page = url.searchParams.get('page') || 1;
            fetchSensorData(parseInt(page));
        });
    });
}

window.addEventListener('load', () => {
    attachCopyListeners();
    attachSensorPaginationListeners();

    const searchBtn = document.getElementById('search-btn');
    if (searchBtn) {
        searchBtn.addEventListener('click', (e) => {
            e.preventDefault();
            fetchSensorData(1);
        });
    }

    const pageLimit = document.getElementById('page-limit');
    if (pageLimit) {
        pageLimit.addEventListener('change', () => {
            fetchSensorData(1);
        });
    }
});