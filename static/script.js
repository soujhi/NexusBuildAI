document.addEventListener('DOMContentLoaded', () => {
    console.log('NexusBuild AI: DOM Loaded');
    const navItems = document.querySelectorAll('.nav-links li');
    const views = document.querySelectorAll('.view-section');
    const viewTitle = document.getElementById('view-title');
    
    const projectsList = document.getElementById('projects-list');
    const statActive = document.getElementById('stat-active');
    
    const projectForm = document.getElementById('project-form');
    const projectModal = document.getElementById('project-modal');
    const updateModal = document.getElementById('update-task-modal');
    
    let currentProjects = [];
    
    // Navigation Logic
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const viewId = item.getAttribute('data-view');
            console.log('Switching to view:', viewId);
            
            navItems.forEach(n => n.classList.remove('active'));
            item.classList.add('active');
            
            views.forEach(v => v.classList.remove('active'));
            const targetView = document.getElementById(`${viewId}-view`);
            if (targetView) targetView.classList.add('active');
            
            viewTitle.textContent = item.textContent.trim();
            
            if (viewId === 'dashboard') fetchProjects();
        });
    });

    async function fetchProjects() {
        console.log('Fetching projects...');
        try {
            const res = await fetch('/api/projects');
            if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
            const data = await res.json();
            currentProjects = data;
            renderDashboard(data);
        } catch (error) {
            console.error('Error fetching projects:', error);
            if (projectsList) projectsList.innerHTML = `<div class="empty-state" style="color: #ef4444;">Error connecting to server. Please ensure the backend is running.</div>`;
        }
    }

    function renderDashboard(projects) {
        if (!statActive || !projectsList) return;
        statActive.textContent = projects.length;

        if (projects.length === 0) {
            projectsList.innerHTML = '<div class="empty-state">No projects found. Create a new project to get started.</div>';
            return;
        }

        projectsList.innerHTML = projects.map(p => `
            <div class="project-card glass" data-id="${p.id}">
                <div class="card-header">
                    <h4 class="card-title">${p.name || 'Untitled Project'}</h4>
                    <span class="badge ${p.status === 'Active' ? 'badge-highlight' : ''}">${p.status || 'Active'}</span>
                </div>
                <div class="card-body">
                    <p>Timeline Set: ${p.duration || 0} Days</p>
                    <p>Tasks Mapped: ${p.tasks ? p.tasks.length : 0}</p>
                    <p style="font-size: 0.8rem; margin-top: 1rem; color: var(--text-secondary)">Created: ${p.created_at || 'Recently'}</p>
                </div>
            </div>
        `).join('');

        document.querySelectorAll('.project-card').forEach(card => {
            card.addEventListener('click', () => {
                const id = parseInt(card.getAttribute('data-id'));
                openProjectDetails(id);
            });
        });
    }

    // Project Form Submission
    if (projectForm) {
        projectForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            console.log('Form submission started');
            
            const nameInput = document.getElementById('project-name');
            const durationInput = document.getElementById('project-duration');
            const floorsInput = document.getElementById('project-floors');
            const areaInput = document.getElementById('project-area');
            
            if (!nameInput || !durationInput || !floorsInput || !areaInput) {
                console.error('Missing form inputs');
                return;
            }

            const name = nameInput.value;
            const duration = parseInt(durationInput.value);
            const floors = parseInt(floorsInput.value);
            const area = parseInt(areaInput.value);

            if (!name || isNaN(duration) || isNaN(floors) || isNaN(area)) {
                alert('Please provide valid Name, Duration, Floors, and Area.');
                return;
            }

            const projectData = { name, duration, floors, area };
            const btn = document.getElementById('generate-plan-btn');
            const originalText = btn ? btn.innerHTML : '';
            
            if (btn) {
                btn.innerHTML = 'AI Mapping Structural Phases...';
                btn.disabled = true;
            }

            try {
                console.log('Sending POST request to /api/projects');
                const res = await fetch('/api/projects', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(projectData)
                });
                
                if (res.ok) {
                    console.log('Project created successfully');
                    projectForm.reset();
                    // Go to dashboard
                    if (navItems[0]) navItems[0].click();
                } else {
                    const errorData = await res.json();
                    throw new Error(errorData.error || 'Server failed to create project');
                }
            } catch (error) {
                console.error('Error creating project:', error);
                alert(`Failed to create project: ${error.message}`);
            } finally {
                if (btn) {
                    btn.innerHTML = originalText;
                    btn.disabled = false;
                }
            }
        });
    }

    // Modal Closing
    document.querySelectorAll('.close-modal, .close-update-modal').forEach(btn => {
        btn.addEventListener('click', () => {
            if (projectModal) projectModal.classList.remove('show');
            if (updateModal) updateModal.classList.remove('show');
        });
    });

    function renderGanttChart(tasks) {
        if(!tasks || tasks.length === 0) return '<div class="empty-state">No tasks to display in Gantt chart.</div>';
        
        try {
            let minDate = new Date(tasks[0].start_date);
            let maxDate = new Date(tasks[0].end_date);
            
            tasks.forEach(t => {
                let sd = new Date(t.start_date);
                let ed = new Date(t.end_date);
                if(sd < minDate) minDate = sd;
                if(ed > maxDate) maxDate = ed;
            });
            
            const totalDurationMS = maxDate.getTime() - minDate.getTime();
            const totalDays = Math.max(1, Math.ceil(totalDurationMS / (1000 * 3600 * 24)));
            const dayWidth = 20; 
            const timelineWidth = Math.max(600, totalDays * dayWidth);
            
            let html = `<div class="gantt-grid" style="min-width: ${timelineWidth + 250}px">`;
            html += `
                <div class="gantt-row gantt-header">
                    <div class="gantt-task-name">Standard Construction Tasks</div>
                    <div class="gantt-timeline-area" style="padding-left: 10px; font-size: 0.8rem;">
                        Gantt Timeline (${totalDays} Days Span)
                    </div>
                </div>
            `;
            
            tasks.forEach(t => {
                let sd = new Date(t.start_date);
                const startOffsetDays = Math.floor((sd.getTime() - minDate.getTime()) / (1000 * 3600 * 24));
                const durationDays = Math.max(1, t.duration);
                
                const leftPercent = (startOffsetDays / totalDays) * 100;
                const widthPercent = (durationDays / totalDays) * 100;
                
                let statusClass = t.status === 'Completed' ? 'status-Completed' : (t.status === 'Delayed' ? 'status-Delayed' : '');
                
                html += `
                    <div class="gantt-row">
                        <div class="gantt-task-name" title="${t.name}">Phase ${t.priority}: ${t.name}</div>
                        <div class="gantt-timeline-area">
                            <div class="gantt-bar ${statusClass}" style="left: ${leftPercent}%; width: ${widthPercent}%;">
                                <div class="gantt-bar-progress" style="width: ${t.progress || 0}%"></div>
                                <span class="gantt-bar-text">${durationDays}d</span>
                            </div>
                        </div>
                    </div>
                `;
            });
            html += `</div>`;
            return html;
        } catch (e) {
            console.error('Gantt rendering error:', e);
            return '<div class="empty-state">Error rendering Gantt chart.</div>';
        }
    }

    async function openProjectDetails(projectId) {
        console.log('Opening project details for:', projectId);
        try {
            const res = await fetch('/api/projects');
            const data = await res.json();
            const project = data.find(p => p.id === projectId);
            if (!project) return;
            
            const modalTitle = document.getElementById('modal-project-title');
            if (modalTitle) modalTitle.textContent = project.name;
            
            const modalStatus = document.getElementById('modal-project-status');
            if (modalStatus) {
                modalStatus.textContent = project.status;
                modalStatus.className = 'badge ' + (project.status === 'Completed' ? 'status-Completed' : 'badge-highlight');
            }
            
            const modalDuration = document.getElementById('modal-duration');
            if (modalDuration) modalDuration.textContent = `${project.duration} Days Setup`;
            

            
            const ganttWrapper = document.getElementById('gantt-chart-wrapper');
            if (ganttWrapper) {
                ganttWrapper.innerHTML = `<div class="gantt-chart-container">${renderGanttChart(project.tasks)}</div>`;
            }
            
            const timeline = document.getElementById('timeline-container');
            if (timeline && project.tasks) {
                timeline.innerHTML = project.tasks.map(task => `
                    <div class="timeline-item status-${task.status.replace(' ', '-')}">
                        <div class="timeline-header">
                            <div class="task-title">${task.name} <span class="badge" style="font-size:0.7rem;">Phase ${task.priority}</span></div>
                            <div class="badge">${task.status}</div>
                        </div>
                        <div class="task-dates">
                            <span>📅 ${task.start_date} to ${task.end_date}</span>
                            <span>⏱️ ${task.duration} Days</span>
                        </div>
                        <div style="font-size: 0.8rem; margin: 5px 0; color: var(--accent-secondary);">
                            <strong>Standard AI Timeline Allocation</strong>
                        </div>
                        <div class="progress-bar-container">
                            <div class="progress-bar" style="width: ${task.progress || 0}%"></div>
                        </div>
                        ${task.status !== 'Completed' ? `
                        <button class="btn btn-secondary btn-sm update-task-btn" style="width:100%" data-pid="${project.id}" data-tid="${task.id}" data-progress="${task.progress}">
                            Update Progress / Report Delay
                        </button>
                        ` : '<p style="color:#10b981; font-size: 0.8rem; text-align: center; margin-top: 10px;">✓ Task Finalized</p>'}
                    </div>
                `).join('');

                document.querySelectorAll('.update-task-btn').forEach(btn => {
                    btn.addEventListener('click', (e) => {
                        const pid = e.target.getAttribute('data-pid');
                        const tid = e.target.getAttribute('data-tid');
                        const progress = e.target.getAttribute('data-progress');
                        
                        const pidInput = document.getElementById('update-project-id');
                        const tidInput = document.getElementById('update-task-id');
                        const progInput = document.getElementById('task-progress');
                        const delayInput = document.getElementById('task-delay');
                        
                        if (pidInput) pidInput.value = pid;
                        if (tidInput) tidInput.value = tid;
                        if (progInput) progInput.value = progress;
                        if (delayInput) delayInput.value = 0;
                        
                        const updateTitle = document.getElementById('update-task-title');
                        if (updateTitle) {
                            const t_obj = project.tasks.find(x => x.id === parseInt(tid));
                            updateTitle.textContent = `Update: ${t_obj ? t_obj.name : 'Task'}`;
                        }
                        
                        if (updateModal) updateModal.classList.add('show');
                    });
                });
            }
            
            if (projectModal) projectModal.classList.add('show');
        } catch (error) {
            console.error('Error opening details:', error);
        }
    }

    const updateForm = document.getElementById('update-task-form');
    if (updateForm) {
        updateForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const pid = document.getElementById('update-project-id').value;
            const tid = document.getElementById('update-task-id').value;
            
            const payload = {
                progress: parseInt(document.getElementById('task-progress').value),
                delay_days: parseInt(document.getElementById('task-delay').value)
            };
            
            try {
                const res = await fetch(`/api/projects/${pid}/tasks/${tid}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                
                if (res.ok) {
                    if (updateModal) updateModal.classList.remove('show');
                    openProjectDetails(parseInt(pid));
                    fetchProjects();
                } else {
                    alert('Failed to update task.');
                }
            } catch (error) {
                console.error('Update failed:', error);
            }
        });
    }

    fetchProjects();
});
