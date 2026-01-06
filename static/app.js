// Image Compressor UI JavaScript
console.log('Image Compressor UI Script Loaded');

// Tab management
window.switchSection = function (sectionId) {
    console.log('Switching to section:', sectionId);
    // Update nav-items
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.remove('active');
        if (item.getAttribute('onclick') && item.getAttribute('onclick').includes(`'${sectionId}'`)) {
            item.classList.add('active');
        }
    });

    // Update page-sections
    document.querySelectorAll('.page-section').forEach(section => {
        section.classList.remove('active');
    });
    const targetSection = document.getElementById(sectionId);
    if (targetSection) {
        targetSection.classList.add('active');
    }
}

let selectedPath = '';
let currentJobId = null;
let progressInterval = null;

// Update quality value display
function updateQuality(value) {
    document.getElementById('qualityValue').textContent = value;
}

// Validate and browse path
async function validatePath() {
    const path = document.getElementById('pathInput').value;
    const errorDiv = document.getElementById('pathError');
    const emptyState = document.getElementById('explorer-empty');

    try {
        const response = await fetch('/api/validate-path', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path })
        });

        const data = await response.json();

        if (data.is_valid) {
            errorDiv.textContent = '';
            emptyState.style.display = 'none';
            await browsePath(path);
        } else {
            errorDiv.textContent = data.error;
            document.getElementById('browserSection').style.display = 'none';
            emptyState.style.display = 'block';
        }
    } catch (error) {
        errorDiv.textContent = 'Failed to validate path: ' + error.message;
    }
}

// Browse directory
async function browsePath(path) {
    try {
        const response = await fetch(`/api/browse?path=${encodeURIComponent(path)}`);
        const entries = await response.json();

        const listDiv = document.getElementById('directoryList');
        listDiv.innerHTML = '';

        // Add parent directory link if not root
        if (path !== '/') {
            const parentItem = document.createElement('div');
            parentItem.className = 'directory-item';
            parentItem.innerHTML = '<span class="icon">📁</span> ..';
            parentItem.onclick = () => {
                const parentPath = path.split('/').slice(0, -1).join('/') || '/';
                document.getElementById('pathInput').value = parentPath;
                browsePath(parentPath);
            };
            listDiv.appendChild(parentItem);
        }

        // Add entries
        entries.forEach(entry => {
            const item = document.createElement('div');
            item.className = 'directory-item';

            if (entry.is_directory) {
                item.innerHTML = `<span class="icon">📁</span> ${entry.name}`;
                item.onclick = () => {
                    document.getElementById('pathInput').value = entry.path;
                    browsePath(entry.path);
                };
            } else {
                item.innerHTML = `<span class="icon">📄</span> ${entry.name} (${formatBytes(entry.size)})`;
                item.className += ' file-item';
            }

            listDiv.appendChild(item);
        });

        // Show browser sections
        document.getElementById('browserSection').style.display = 'block';

        // Update selected path
        selectedPath = path;
        document.getElementById('selectedPath').innerHTML =
            `<span><strong>Source:</strong> ${path}</span> <button onclick="window.switchSection('settings')" class="small-button">Configure Job</button>`;

        // Show start button and hide hint
        document.getElementById('startBtn').style.display = 'block';
        document.getElementById('start-hint').style.display = 'none';

    } catch (error) {
        console.error('Failed to browse directory:', error);
    }
}

// Start compression job
async function startJob() {
    if (!selectedPath) {
        alert('Please select a directory first in the Explorer tab');
        window.switchSection('explorer');
        return;
    }

    const quality = parseInt(document.getElementById('qualitySlider').value);
    const suffix = document.getElementById('suffixInput').value;
    const outputDirectory = document.getElementById('outputDirInput').value.trim() || null;

    try {
        const response = await fetch('/api/jobs', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                parent_directory: selectedPath,
                quality: quality,
                output_suffix: suffix,
                output_directory: outputDirectory
            })
        });

        if (!response.ok) {
            const error = await response.json();
            alert('Compression Error: ' + error.detail);
            return;
        }

        const job = await response.json();
        currentJobId = job.job_id;

        // Switch to queue section
        window.switchSection('queue');

        // Show progress section
        document.getElementById('progressSection').style.display = 'block';

        // Start polling for progress
        startProgressPolling(job.job_id);

        // Refresh jobs list
        loadJobs();

    } catch (error) {
        alert('System Error: ' + error.message);
    }
}

// Start polling for progress
function startProgressPolling(jobId) {
    if (progressInterval) {
        clearInterval(progressInterval);
    }

    progressInterval = setInterval(() => updateProgress(jobId), 1500);
    updateProgress(jobId); // Initial update
}

// Update progress
async function updateProgress(jobId) {
    try {
        const response = await fetch(`/api/jobs/${jobId}/progress`);
        const progress = await response.json();

        // Update progress bar
        const percentage = progress.percentage;
        document.getElementById('progressFill').style.width = percentage + '%';

        // Update progress text
        document.getElementById('progressText').textContent =
            `${progress.processed_images} / ${progress.total_images} images (${percentage.toFixed(1)}%)`;

        // Update rate
        if (progress.processing_rate > 0) {
            document.getElementById('progressRate').textContent =
                `${progress.processing_rate.toFixed(1)} img/s`;
        }

        // Update current file
        if (progress.current_file) {
            document.getElementById('currentFile').textContent =
                `Current: ${progress.current_file.split('/').pop()}`;
        }

        // Check if completed
        if (percentage >= 100) {
            clearInterval(progressInterval);
            progressInterval = null;
            loadCompletedDirectories(jobId);
            loadJobs(); // Refresh statuses
        }

    } catch (error) {
        console.error('Failed to update progress:', error);
    }
}

// Load completed directories
async function loadCompletedDirectories(jobId) {
    try {
        const response = await fetch(`/api/jobs/${jobId}/completed`);
        const completed = await response.json();

        if (completed.length > 0) {
            const listDiv = document.getElementById('completedList');

            // Remove empty state if present
            const emptyState = listDiv.querySelector('.empty-state');
            if (emptyState) listDiv.innerHTML = '';

            completed.forEach(dir => {
                const item = document.createElement('div');
                item.className = 'completed-item';
                item.innerHTML = `
                    <div class="completed-info">
                        <div><strong>Source:</strong> ${dir.original_path}</div>
                        <div><strong>Target:</strong> ${dir.output_path}</div>
                        <div>
                            <span class="status-badge status-completed">Success</span>
                            ${dir.image_count} Images | 
                            <strong>Saved:</strong> ${formatBytes(dir.space_saved_bytes)}
                        </div>
                    </div>
                `;
                listDiv.prepend(item); // Add to top
            });
        }
    } catch (error) {
        console.error('Failed to load completed directories:', error);
    }
}

// Load jobs list
async function loadJobs() {
    try {
        const response = await fetch('/api/jobs');
        const jobs = await response.json();

        const listDiv = document.getElementById('jobsList');

        if (jobs.length === 0) {
            listDiv.innerHTML = `
                <div class="empty-state">
                    <span class="icon-large">📡</span>
                    <p>No active jobs in the queue</p>
                </div>`;
            return;
        }

        listDiv.innerHTML = '';

        jobs.forEach(job => {
            const item = document.createElement('div');
            item.className = 'job-item';

            let statusClass = 'status-queued';
            if (job.status === 'processing') statusClass = 'status-processing';
            if (job.status === 'completed') statusClass = 'status-completed';
            if (job.status === 'failed') statusClass = 'status-failed';

            item.innerHTML = `
                <div class="job-info">
                    <strong>${job.parent_directory.split('/').pop()}</strong>
                    <div class="job-meta">
                        <span class="status-badge ${statusClass}">${job.status}</span>
                        Progress: ${job.processed_images}/${job.total_images}
                    </div>
                </div>
                <button onclick="viewJob('${job.job_id}')" class="small-button">📊 Trace</button>
            `;
            listDiv.appendChild(item);
        });

    } catch (error) {
        console.error('Failed to load jobs:', error);
    }
}

// View job details
function viewJob(jobId) {
    currentJobId = jobId;
    document.getElementById('progressSection').style.display = 'block';
    startProgressPolling(jobId);
    window.switchSection('queue');
}

// Format bytes to human readable
function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// Initial Load
document.addEventListener('DOMContentLoaded', () => {
    loadJobs();
    setInterval(loadJobs, 4000); // Periodic refresh
});
