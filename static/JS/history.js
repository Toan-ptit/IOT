function showToast(message, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `fixed top-4 right-4 px-6 py-3 rounded-lg shadow-lg text-white ${type === 'success' ? 'bg-green-500' : 'bg-red-500'}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function attachCopyListeners() {
    document.querySelectorAll('.copy-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            navigator.clipboard.writeText(btn.dataset.text)
                .then(() => showToast('Đã sao chép thời gian!', 'success'))
                .catch(error => {
                    console.error('Lỗi khi sao chép:', error);
                    showToast('Lỗi khi sao chép thời gian', 'error');
                });
        });
    });
}

function fetchHistoryData(page = 1) {
    const light = document.getElementById('filter-light').value;
    const status = document.getElementById('filter-status').value;
    const time = document.getElementById('filter-time').value;
    const limit = document.getElementById('page-limit').value;

    // Xây dựng URL với các tham số
    let url = `/history?limit=${limit}&page=${page}`;
    if (light) url += `&light=${encodeURIComponent(light)}`;
    if (status) url += `&status=${encodeURIComponent(status)}`;
    if (time) url += `&time=${encodeURIComponent(time)}`;

    // Hiển thị loading spinner
    const loading = document.getElementById('loading');
    if (loading) loading.classList.remove('hidden');

    // Hiển thị trạng thái tải trong bảng
    document.getElementById('history-body').innerHTML = '<tr><td colspan="4" class="text-center py-4">Đang tải...</td></tr>';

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
            // Hiển thị thông báo nếu có
            if (data.message) {
                showToast(data.message, data.history_data.length ? 'success' : 'error');
            }

            // Cập nhật bảng dữ liệu
            const tbody = document.getElementById('history-body');
            tbody.innerHTML = '';
            data.history_data.forEach(row => {
                const tr = document.createElement('tr');
                tr.className = `hover:bg-gray-100 transition-colors duration-150`;
                tr.title = `Đèn ${row.led.slice(-1)} - ${row.status === 'ON' ? 'Bật' : 'Tắt'} - ${row.timestamp}`;
                tr.innerHTML = `
                    <td class="px-6 py-4 text-sm text-gray-600">Đèn ${row.led.slice(-1)}</td>
                    <td class="px-6 py-4 text-sm text-gray-600">
                        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${row.status === 'ON' ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}">
                            ${row.status === 'ON' ? 'Bật' : 'Tắt'}
                        </span>
                    </td>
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
            const pagination = document.getElementById('pagination-controls');
            pagination.innerHTML = `
                <a href="#" data-page="${data.current_page - 1}" class="page-link px-4 py-2 border border-gray-300 rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200 ${data.current_page === 1 ? 'opacity-50 cursor-not-allowed' : ''} transition-colors duration-200">« Trước</a>
                ${Array.from({length: Math.min(5, data.total_pages)}, (_, i) => {
                    const pageNum = Math.max(1, Math.min(data.current_page - 2, data.total_pages - 4)) + i;
                    return `<a href="#" data-page="${pageNum}" class="page-link page-btn px-4 py-2 border border-gray-300 rounded-lg ${pageNum === data.current_page ? 'bg-blue-500 text-white' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'} transition-colors duration-200">${pageNum}</a>`;
                }).join('')}
                <a href="#" data-page="${data.current_page + 1}" class="page-link px-4 py-2 border border-gray-300 rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200 ${data.current_page === data.total_pages || data.total_pages === 0 ? 'opacity-50 cursor-not-allowed' : ''} transition-colors duration-200">Sau »</a>
            `;

            // Gắn lại các sự kiện
            attachCopyListeners();
            attachHistoryPaginationListeners();
        })
        .catch(error => {
            console.error('Lỗi khi tải dữ liệu lịch sử:', error);
            showToast('Lỗi khi tải dữ liệu lịch sử', 'error');
        })
        .finally(() => {
            // Ẩn loading spinner
            if (loading) loading.classList.add('hidden');
        });
}

function attachHistoryPaginationListeners() {
    document.querySelectorAll('.page-link').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            if (link.classList.contains('cursor-not-allowed')) return;
            const page = parseInt(link.dataset.page);
            fetchHistoryData(page);
        });
    });
}

// Khởi tạo khi trang load
window.addEventListener('load', () => {
    attachCopyListeners();
    attachHistoryPaginationListeners();

    // Xử lý sự kiện cho nút tìm kiếm
    const searchForm = document.getElementById('search-form');
    if (searchForm) {
        searchForm.addEventListener('submit', (e) => {
            e.preventDefault();
            fetchHistoryData(1);
        });
    }

    // Xử lý sự kiện thay đổi số bản ghi mỗi trang
    const pageLimit = document.getElementById('page-limit');
    if (pageLimit) {
        pageLimit.addEventListener('change', () => {
            fetchHistoryData(1);
        });
    }
});