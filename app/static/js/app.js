// Photo Manager - Main JavaScript

/* ========================================
   Global State
   ======================================== */
let currentPage = 1;
let loading = false;
let hasMore = true;
let currentFilters = {};

/* ========================================
   Utility Functions
   ======================================== */
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function showToast(message, type = 'info') {
    const container = document.querySelector('.flash-messages') || createToastContainer();

    const toast = document.createElement('div');
    toast.className = `flash-message flash-${type}`;
    toast.innerHTML = `
        <i class="fas fa-${type === 'error' ? 'exclamation-circle' : type === 'success' ? 'check-circle' : 'info-circle'}"></i>
        <span>${message}</span>
        <button class="flash-close"><i class="fas fa-times"></i></button>
    `;

    container.appendChild(toast);

    // Auto-remove after 5 seconds
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease-out';
        setTimeout(() => toast.remove(), 300);
    }, 5000);

    // Manual close
    toast.querySelector('.flash-close').addEventListener('click', () => {
        toast.style.animation = 'slideOut 0.3s ease-out';
        setTimeout(() => toast.remove(), 300);
    });
}

function createToastContainer() {
    const container = document.createElement('div');
    container.className = 'flash-messages';
    document.body.appendChild(container);
    return container;
}

/* ========================================
   Photo Loading and Pagination
   ======================================== */
function loadPhotos(page = 1, replace = false) {
    if (loading) return;

    loading = true;
    const loadingIndicator = document.getElementById('loading-indicator');
    if (loadingIndicator) {
        loadingIndicator.style.display = 'block';
    }

    // Build query parameters
    const params = new URLSearchParams({
        page: page,
        per_page: 50,
        ...currentFilters
    });

    // Add tags as array
    if (currentFilters.tags && currentFilters.tags.length > 0) {
        params.delete('tags');
        currentFilters.tags.forEach(tag => params.append('tags', tag));
    }

    fetch(`/api/photos?${params}`)
        .then(response => response.json())
        .then(data => {
            const photoGrid = document.getElementById('photo-grid');

            if (replace) {
                photoGrid.innerHTML = '';
            }

            if (data.photos.length === 0 && page === 1) {
                photoGrid.innerHTML = `
                    <div class="empty-state">
                        <i class="fas fa-images"></i>
                        <h2>No Photos Found</h2>
                        <p>Try adjusting your filters or scan your photos directory.</p>
                        <a href="/scan" class="btn btn-primary">
                            <i class="fas fa-sync"></i>
                            Scan Photos
                        </a>
                    </div>
                `;
            } else {
                data.photos.forEach(photo => {
                    photoGrid.appendChild(createPhotoCard(photo));
                });
            }

            currentPage = page;
            hasMore = data.has_next;

            // Show/hide load more button
            const loadMoreContainer = document.getElementById('load-more-container');
            if (loadMoreContainer) {
                loadMoreContainer.style.display = hasMore ? 'block' : 'none';
            }

            loading = false;
            if (loadingIndicator) {
                loadingIndicator.style.display = 'none';
            }
        })
        .catch(error => {
            console.error('Error loading photos:', error);
            showToast('Error loading photos', 'error');
            loading = false;
            if (loadingIndicator) {
                loadingIndicator.style.display = 'none';
            }
        });
}

function createPhotoCard(photo) {
    const card = document.createElement('div');
    card.className = 'photo-card';
    card.dataset.photoId = photo.id;

    const tags = photo.tags.slice(0, 3).map(tag =>
        `<span class="tag-badge" style="--tag-color: ${tag.color}">${tag.name}</span>`
    ).join('');

    const moreTagsCount = photo.tags.length > 3 ?
        `<span class="tag-badge">+${photo.tags.length - 3}</span>` : '';

    const dateText = photo.date_taken ?
        new Date(photo.date_taken).toLocaleDateString('en-US', {
            year: 'numeric', month: 'long', day: 'numeric'
        }) : '';

    card.innerHTML = `
        <a href="/photo/${photo.id}" class="photo-link">
            <div class="photo-thumbnail">
                <img 
                    src="/thumbnail/${photo.id}?size=250"
                    alt="${photo.filename}"
                    loading="lazy"
                    class="photo-img"
                >
                <div class="photo-overlay">
                    <div class="photo-info">
                        <p class="photo-filename">${photo.filename}</p>
                        ${dateText ? `<p class="photo-date"><i class="fas fa-calendar"></i> ${dateText}</p>` : ''}
                    </div>
                </div>
            </div>
        </a>
        <div class="photo-meta">
            <div class="photo-tags">
                ${tags}
                ${moreTagsCount}
            </div>
            <div class="photo-actions">
                <button class="action-btn" title="Add tags" data-action="tag" data-photo-id="${photo.id}">
                    <i class="fas fa-tag"></i>
                </button>
            </div>
        </div>
    `;

    // Attach event listener for tag button
    card.querySelector('[data-action="tag"]').addEventListener('click', function (e) {
        e.preventDefault();
        openTagModal(photo.id);
    });

    return card;
}

/* ========================================
   Tag Management
   ======================================== */
let currentPhotoId = null;
let selectedTagsSet = new Set();

function openTagModal(photoId) {
    currentPhotoId = photoId;
    selectedTagsSet.clear();

    // Fetch current photo tags
    fetch(`/api/photos/${photoId}`)
        .then(res => res.json())
        .then(photo => {
            photo.tags.forEach(tag => selectedTagsSet.add(tag.name));
            updateSelectedTags();
        });

    const modal = document.getElementById('tag-modal');
    if (modal) {
        modal.classList.add('active');
    }
}

function updateSelectedTags() {
    const container = document.getElementById('selected-tags');
    if (!container) return;

    container.innerHTML = Array.from(selectedTagsSet).map(tag => `
        <span class="tag-badge" style="display: inline-flex; align-items: center; gap: 0.25rem; margin: 0.25rem;">
            ${tag}
            <button class="remove-tag" data-tag="${tag}" style="background: none; border: none; color: white; cursor: pointer; padding: 0;">
                ×
            </button>
        </span>
    `).join('');

    // Attach remove listeners
    container.querySelectorAll('.remove-tag').forEach(btn => {
        btn.addEventListener('click', function () {
            selectedTagsSet.delete(this.dataset.tag);
            updateSelectedTags();
        });
    });
}

/* ========================================
   Search and Filters
   ======================================== */
const searchInput = document.querySelector('.search-input');
if (searchInput) {
    searchInput.addEventListener('input', debounce(function () {
        currentFilters.q = this.value;
        loadPhotos(1, true);
    }, 500));
}

/* ========================================
   Keyboard Shortcuts
   ======================================== */
document.addEventListener('keydown', function (e) {
    // Close modals with Escape
    if (e.key === 'Escape') {
        document.querySelectorAll('.modal.active').forEach(modal => {
            modal.classList.remove('active');
        });
    }
});

/* ========================================
   Initialize
   ======================================== */
document.addEventListener('DOMContentLoaded', function () {
    console.log('Photo Manager initialized');

    // Load more button
    const loadMoreBtn = document.getElementById('load-more-btn');
    if (loadMoreBtn) {
        loadMoreBtn.addEventListener('click', function () {
            if (hasMore && !loading) {
                loadPhotos(currentPage + 1, false);
            }
        });
    }

    // Modal close buttons
    document.querySelectorAll('.modal-close').forEach(btn => {
        btn.addEventListener('click', function () {
            this.closest('.modal').classList.remove('active');
        });
    });

    // Save tags button
    const saveTagsBtn = document.getElementById('save-tags');
    if (saveTagsBtn) {
        saveTagsBtn.addEventListener('click', function () {
            if (!currentPhotoId) return;

            fetch(`/api/photos/${currentPhotoId}/tags`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    tags: Array.from(selectedTagsSet)
                })
            })
                .then(res => res.json())
                .then(data => {
                    showToast('Tags updated successfully', 'success');
                    document.getElementById('tag-modal').classList.remove('active');
                    // Refresh the photo card
                    location.reload();
                })
                .catch(err => {
                    console.error('Error updating tags:', err);
                    showToast('Error updating tags', 'error');
                });
        });
    }

    // Tag input
    const tagInput = document.getElementById('tag-input');
    if (tagInput) {
        tagInput.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                const tag = this.value.trim();
                if (tag) {
                    selectedTagsSet.add(tag);
                    updateSelectedTags();
                    this.value = '';
                }
            }
        });
    }

    // Cancel tags button
    const cancelTagsBtn = document.getElementById('cancel-tags');
    if (cancelTagsBtn) {
        cancelTagsBtn.addEventListener('click', function () {
            document.getElementById('tag-modal').classList.remove('active');
        });
    }
});

// Add slideOut animation to CSS if needed
const style = document.createElement('style');
style.textContent = `
@keyframes slideOut {
    from {
        transform: translateX(0);
        opacity: 1;
    }
    to {
        transform: translateX(400px);
        opacity: 0;
    }
}
`;
document.head.appendChild(style);
