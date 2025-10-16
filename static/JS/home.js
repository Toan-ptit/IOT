let sensorChart = null;
const ctx = document.getElementById('sensorChart')?.getContext('2d');

if (ctx) {
    try {
        sensorChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [
                    {
                        label: 'Nhiệt độ (°C)',
                        data: [],
                        borderColor: '#f97316',
                        backgroundColor: 'rgba(249, 115, 22, 0.2)',
                        fill: true,
                        tension: 0.4,
                        pointRadius: 4,
                        pointHoverRadius: 8,
                        pointBackgroundColor: '#f97316',
                        pointBorderColor: '#ffffff',
                        pointBorderWidth: 2
                    },
                    {
                        label: 'Độ ẩm (%)',
                        data: [],
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.2)',
                        fill: true,
                        tension: 0.4,
                        pointRadius: 4,
                        pointHoverRadius: 8,
                        pointBackgroundColor: '#3b82f6',
                        pointBorderColor: '#ffffff',
                        pointBorderWidth: 2
                    },
                    {
                        label: 'Ánh sáng (lux)',
                        data: [],
                        borderColor: '#22c55e',
                        backgroundColor: 'rgba(34, 197, 94, 0.2)',
                        fill: true,
                        tension: 0.4,
                        pointRadius: 4,
                        pointHoverRadius: 8,
                        pointBackgroundColor: '#22c55e',
                        pointBorderColor: '#ffffff',
                        pointBorderWidth: 2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        type: 'time',
                        time: {
                            unit: 'minute',
                            displayFormats: { minute: 'dd/MM HH:mm' },
                            tooltipFormat: 'dd/MM/yyyy HH:mm:ss'
                        },
                        ticks: { maxTicksLimit: 12, font: { size: 12 } },
                        grid: { color: 'rgba(0, 0, 0, 0.05)' },
                        title: { display: true, text: 'Thời gian', font: { size: 14 } }
                    },
                    y: {
                        beginAtZero: true,
                        title: { display: true, text: 'Giá trị', font: { size: 14 } },
                        grid: { color: 'rgba(0, 0, 0, 0.05)' },
                        ticks: { font: { size: 12 } }
                    }
                },
                plugins: {
                    legend: {
                        position: 'top',
                        labels: { font: { size: 12 }, padding: 20, boxWidth: 20 }
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false,
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        titleFont: { size: 14 },
                        bodyFont: { size: 12 },
                        padding: 12,
                        cornerRadius: 8
                    }
                },
                interaction: {
                    mode: 'nearest',
                    axis: 'x',
                    intersect: false
                },
                animation: {
                    duration: 1000,
                    easing: 'easeInOutQuad'
                }
            }
        });

        window.addEventListener('load', function () {
            if (labels && temps && hums && lights) {
                // Giới hạn dữ liệu ban đầu tối đa 30 điểm
                sensorChart.data.labels = labels.slice(-30).map(l => new Date(l.replace(/(\d{2})\/(\d{2})\/(\d{4})/, '$3-$2-$1')));
                sensorChart.data.datasets[0].data = temps.slice(-30);
                sensorChart.data.datasets[1].data = hums.slice(-30);
                sensorChart.data.datasets[2].data = lights.slice(-30);
                sensorChart.update();
            } else {
                console.error('Dữ liệu biểu đồ không hợp lệ:', { labels, temps, hums, lights });
            }
            updateLedStates(esp_connected);
            initSocketIO();
        });
    } catch (error) {
        console.error('Lỗi khi khởi tạo biểu đồ:', error);
    }
}

function showToast(message, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `fixed top-4 right-4 px-6 py-3 rounded-lg shadow-lg text-white ${type === 'success' ? 'bg-green-500' : 'bg-red-500'}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function updateLedStates(espConnected) {
    const switches = document.querySelectorAll('.switch input');
    if (!espConnected) {
        switches.forEach(switchInput => {
            switchInput.checked = false;
            switchInput.disabled = true;
        });
        document.getElementById('esp-status').classList.remove('hidden');
    } else {
        switches.forEach(switchInput => {
            const led = switchInput.id.toUpperCase();
            switchInput.checked = led_states[led] || false;
            switchInput.disabled = false;
        });
        document.getElementById('esp-status').classList.add('hidden');
    }
}

function initSocketIO() {
    const socket = io();
    socket.on('connect', () => {
        console.log('Đã kết nối WebSocket');
    });
    socket.on('connection_status', data => {
        updateLedStates(data.esp_connected);
        showToast(data.message, data.esp_connected ? 'success' : 'error');
    });
    socket.on('sensor_data', data => {
        const updateValue = (selector, value, unit) => {
            const element = document.querySelector(selector);
            element.classList.add('opacity-50', 'scale-95');
            setTimeout(() => {
                element.textContent = `${value} ${unit}`;
                element.classList.remove('opacity-50', 'scale-95');
            }, 200);
        };
        updateValue('.sensor-card.temp .value', data.temperature.toFixed(1), '°C');
        updateValue('.sensor-card.humidity .value', data.humidity.toFixed(1), '%');
        updateValue('.sensor-card.light .value', data.light.toFixed(0), 'lux');
        if (sensorChart) {
            const timestamp = new Date(data.timestamp.replace(/(\d{2})\/(\d{2})\/(\d{4})/, '$3-$2-$1'));
            sensorChart.data.labels.push(timestamp);
            sensorChart.data.datasets[0].data.push(data.temperature);
            sensorChart.data.datasets[1].data.push(data.humidity);
            sensorChart.data.datasets[2].data.push(data.light);
            // Giới hạn biểu đồ tối đa 30 điểm
            if (sensorChart.data.labels.length > 30) {
                sensorChart.data.labels.shift();
                sensorChart.data.datasets.forEach(ds => ds.data.shift());
            }
            sensorChart.update();
        }
    });
    socket.on('led_status', data => {
        Object.keys(data).forEach(led => {
            const switchInput = document.getElementById(led.toLowerCase());
            if (switchInput) {
                switchInput.checked = data[led];
            }
        });
    });
}

document.querySelectorAll('.switch input').forEach(checkbox => {
    checkbox.addEventListener('change', function () {
        if (this.disabled) return;
        const led = this.id.toUpperCase();
        const state = this.checked;
        fetch('/toggle_led', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ led, state })
        })
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! Status: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                if (data.status !== 'success') {
                    console.error('Lỗi khi bật/tắt đèn:', data);
                    this.checked = !state;
                    showToast(data.message || 'Lỗi khi bật/tắt đèn', 'error');
                } else {
                    showToast(`Đèn ${led.slice(-1)} đã ${state ? 'bật' : 'tắt'}`, 'success');
                }
            })
            .catch(error => {
                console.error('Lỗi khi bật/tắt đèn:', error);
                this.checked = !state;
                showToast('Lỗi khi bật/tắt đèn', 'error');
            });
    });
});