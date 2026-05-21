const API_BASE = "http://localhost:8000";
let currentDocId = null;

// DOM Elements
const fileDropzone = document.getElementById('fileDropzone');
const fileInput = document.getElementById('fileInput');
const fileNameDisplay = document.getElementById('fileNameDisplay');
const uploadBtn = document.getElementById('uploadBtn');

const uploadProgress = document.getElementById('uploadProgress');
const uploadSuccess = document.getElementById('uploadSuccess');
const uploadStatusText = document.getElementById('uploadStatusText');
const uploadError = document.getElementById('uploadError');

const qaSection = document.getElementById('qaSection');
const questionInput = document.getElementById('questionInput');
const askBtn = document.getElementById('askBtn');

const searchingProgress = document.getElementById('searchingProgress');
const resultSection = document.getElementById('resultSection');
const answerArea = document.getElementById('answerArea');
const sourcesArea = document.getElementById('sourcesArea');

// Handle Drag & Drop / File Selection UI
fileDropzone.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', () => {
    const file = fileInput.files[0];
    if (file) {
        fileNameDisplay.textContent = `Selected file: ${file.name}`;
        resetStatusDisplays();
    } else {
        fileNameDisplay.textContent = "";
    }
});

// Setup dragover and drop handlers
fileDropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    fileDropzone.style.borderColor = "var(--primary-accent)";
    fileDropzone.style.background = "rgba(99, 102, 241, 0.05)";
});

fileDropzone.addEventListener('dragleave', () => {
    fileDropzone.style.borderColor = "rgba(255, 255, 255, 0.15)";
    fileDropzone.style.background = "var(--input-bg)";
});

fileDropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    fileDropzone.style.borderColor = "rgba(255, 255, 255, 0.15)";
    fileDropzone.style.background = "var(--input-bg)";
    
    if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        const file = fileInput.files[0];
        fileNameDisplay.textContent = `Selected file: ${file.name}`;
        resetStatusDisplays();
    }
});

function resetStatusDisplays() {
    uploadProgress.classList.add('hidden');
    uploadSuccess.classList.add('hidden');
    uploadError.classList.add('hidden');
}

// Upload file API call
uploadBtn.onclick = async () => {
    const file = fileInput.files[0];
    if (!file) {
        showUploadError("Please select a file to upload first");
        return;
    }

    const filename = file.name.toLowerCase();
    if (!filename.endswith(".txt") && !filename.endswith(".pdf")) {
        showUploadError("Only text files (.txt) and PDF files (.pdf) are supported");
        return;
    }

    // Prepare UI for uploading state
    resetStatusDisplays();
    uploadProgress.classList.remove('hidden');
    uploadBtn.disabled = true;
    fileInput.disabled = true;

    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch(`${API_BASE}/upload`, {
            method: 'POST',
            body: formData
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || "Upload failed");
        }

        const data = await res.json();
        currentDocId = data.document_id;
        
        // Success state
        uploadProgress.classList.add('hidden');
        uploadSuccess.classList.remove('hidden');
        uploadStatusText.textContent = `Uploaded: ${data.filename} (${data.total_chunks} chunks)`;
        
        // Enable QA Section
        qaSection.classList.remove('hidden');
        resultSection.classList.add('hidden');
        questionInput.value = "";
        
    } catch (error) {
        uploadProgress.classList.add('hidden');
        showUploadError(error.message);
    } finally {
        uploadBtn.disabled = false;
        fileInput.disabled = false;
    }
};

function showUploadError(msg) {
    uploadError.classList.remove('hidden');
    uploadError.textContent = msg;
}

// Ask question API call
askBtn.onclick = async () => {
    const question = questionInput.value.trim();
    if (!question) {
        return;
    }
    if (!currentDocId) {
        showUploadError("Please upload a document before asking a question");
        return;
    }

    // Set UI to searching state
    searchingProgress.classList.remove('hidden');
    resultSection.classList.add('hidden');
    askBtn.disabled = true;
    questionInput.disabled = true;

    try {
        const res = await fetch(`${API_BASE}/ask`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                document_id: currentDocId,
                question: question
            })
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || "Search request failed");
        }

        const data = await res.json();
        
        // Update results
        answerArea.textContent = data.answer;
        
        if (data.sources && data.sources.length > 0) {
            sourcesArea.classList.remove('hidden');
            // Format sources nicely
            const uniqueSources = [...new Set(data.sources)].sort((a, b) => a - b);
            sourcesArea.innerHTML = `<div class="sources-title">Relevant Context Sources</div>Found in chunks: ${uniqueSources.join(', ')}`;
        } else {
            sourcesArea.classList.add('hidden');
        }

        searchingProgress.classList.add('hidden');
        resultSection.classList.remove('hidden');
        
    } catch (error) {
        searchingProgress.classList.add('hidden');
        resultSection.classList.remove('hidden');
        answerArea.innerHTML = `<span style="color: var(--error-color)">Error: ${error.message}</span>`;
        sourcesArea.classList.add('hidden');
    } finally {
        askBtn.disabled = false;
        questionInput.disabled = false;
    }
};

// Listen to Enter key in question input
questionInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
        askBtn.click();
    }
});

// Polyfill for string.endswith in older environments if needed
if (!String.prototype.endswith) {
    String.prototype.endswith = function(suffix) {
        return this.indexOf(suffix, this.length - suffix.length) !== -1;
    };
}
