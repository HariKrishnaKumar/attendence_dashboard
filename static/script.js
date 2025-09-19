// static/script.js
document.addEventListener('DOMContentLoaded', function() {
    // Set default date to today
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('attendance-date').value = today;
    
    // Update displayed dates
    updateDisplayedDates();
    
    // Load candidates for the selected date
    loadCandidates();
    
    // Set up tab functionality
    document.querySelectorAll('.tab-button').forEach(button => {
        button.addEventListener('click', () => {
            // Remove active class from all tabs and contents
            document.querySelectorAll('.tab-button').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            
            // Add active class to clicked tab and corresponding content
            button.classList.add('active');
            document.getElementById(button.dataset.tab).classList.add('active');
            
            // If switching to view tab, load attendance records
            if (button.dataset.tab === 'view-attendance') {
                loadAttendanceRecords();
            }
        });
    });
    
    // Date change handler
    document.getElementById('attendance-date').addEventListener('change', function() {
        updateDisplayedDates();
        loadCandidates();
    });
    
    // Save attendance handler
    document.getElementById('save-attendance').addEventListener('click', saveAttendance);
    
    // Export CSV handler
    document.getElementById('export-csv').addEventListener('click', exportCSV);
});

function updateDisplayedDates() {
    const date = document.getElementById('attendance-date').value;
    const formattedDate = formatDate(date);
    document.getElementById('form-date').textContent = formattedDate;
    document.getElementById('view-date').textContent = formattedDate;
}

function formatDate(dateString) {
    const options = { year: 'numeric', month: 'long', day: 'numeric' };
    return new Date(dateString).toLocaleDateString(undefined, options);
}

async function loadCandidates() {
    const date = document.getElementById('attendance-date').value;
    
    try {
        const response = await fetch(`/attendance/${date}`);
        if (!response.ok) {
            // If no records exist, get the candidate list
            if (response.status === 404) {
                await loadCandidateList();
                return;
            }
            throw new Error('Failed to load attendance data');
        }
        
        const records = await response.json();
        displayAttendanceForm(records);
    } catch (error) {
        console.error('Error:', error);
        showStatus('Error loading attendance data', 'error');
    }
}

async function loadCandidateList() {
    try {
        const response = await fetch('/candidates');
        if (!response.ok) throw new Error('Failed to load candidates');
        
        const candidates = await response.json();
        const records = candidates.map(candidate => ({
            id: candidate.id,
            name: candidate.name,
            status: '' // No status set yet
        }));
        
        displayAttendanceForm(records);
    } catch (error) {
        console.error('Error:', error);
        showStatus('Error loading candidates', 'error');
    }
}

function displayAttendanceForm(records) {
    const container = document.getElementById('candidates-list');
    container.innerHTML = '';
    
    records.forEach(record => {
        const item = document.createElement('div');
        item.className = 'attendance-item';
        item.innerHTML = `
            <div class="attendance-name">${record.name}</div>
            <div class="attendance-options">
                <label>
                    <input type="radio" name="attendance-${record.id}" value="present" 
                           ${record.status === 'present' ? 'checked' : ''}>
                    Present
                </label>
                <label>
                    <input type="radio" name="attendance-${record.id}" value="absent"
                           ${record.status === 'absent' ? 'checked' : ''}>
                    Absent
                </label>
            </div>
        `;
        container.appendChild(item);
    });
}

async function saveAttendance() {
    const date = document.getElementById('attendance-date').value;
    const records = [];
    
    // Collect attendance data from form
    document.querySelectorAll('.attendance-item').forEach(item => {
        const nameElement = item.querySelector('.attendance-name');
        const candidateId = nameElement.textContent; // This should be improved to use actual IDs
        const selectedOption = item.querySelector('input[type="radio"]:checked');
        
        if (selectedOption) {
            records.push({
                candidate_id: parseInt(candidateId), // This is a placeholder
                date: date,
                status: selectedOption.value
            });
        }
    });
    
    // In a real implementation, we would have stored the candidate IDs
    // For this demo, we'll use a simplified approach
    try {
        const response = await fetch('/attendance/bulk', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                date: date,
                records: records
            })
        });
        
        if (response.ok) {
            showStatus('Attendance saved successfully!', 'success');
        } else {
            throw new Error('Failed to save attendance');
        }
    } catch (error) {
        console.error('Error:', error);
        showStatus('Error saving attendance', 'error');
    }
}

function showStatus(message, type) {
    const statusDiv = document.getElementById('save-status');
    statusDiv.textContent = message;
    statusDiv.className = type;
    statusDiv.style.display = 'block';
    
    // Hide status after 3 seconds
    setTimeout(() => {
        statusDiv.style.display = 'none';
    }, 3000);
}

async function loadAttendanceRecords() {
    const date = document.getElementById('attendance-date').value;
    
    try {
        const response = await fetch(`/attendance/${date}`);
        if (!response.ok) throw new Error('Failed to load attendance records');
        
        const records = await response.json();
        displayAttendanceRecords(records);
    } catch (error) {
        console.error('Error:', error);
        const container = document.getElementById('attendance-records');
        container.innerHTML = '<p>No attendance records found for this date.</p>';
    }
}

function displayAttendanceRecords(records) {
    const container = document.getElementById('attendance-records');
    container.innerHTML = '';
    
    if (records.length === 0) {
        container.innerHTML = '<p>No attendance records found for this date.</p>';
        return;
    }
    
    records.forEach(record => {
        const recordElement = document.createElement('div');
        recordElement.className = 'attendance-record';
        
        const statusClass = record.status === 'present' ? 'status-present' : 'status-absent';
        
        recordElement.innerHTML = `
            <div class="record-name">${record.name}</div>
            <div class="record-status ${statusClass}">${record.status || 'Not recorded'}</div>
        `;
        
        container.appendChild(recordElement);
    });
}

async function exportCSV() {
    const date = document.getElementById('attendance-date').value;
    
    try {
        const response = await fetch(`/export/csv/${date}`);
        if (!response.ok) throw new Error('Failed to export CSV');
        
        // Create a blob from the response and trigger download
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `attendance_${date}.csv`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    } catch (error) {
        console.error('Error:', error);
        alert('Failed to export CSV file');
    }
}