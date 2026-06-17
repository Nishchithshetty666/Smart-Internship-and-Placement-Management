// ══════════════════════════════════════════
// SMART PLACEMENT - Main JavaScript
// ══════════════════════════════════════════

document.addEventListener('DOMContentLoaded', () => {

    // ─── Navbar scroll effect ───
    const navbar = document.querySelector('.navbar');
    if (navbar) {
        window.addEventListener('scroll', () => {
            navbar.classList.toggle('scrolled', window.scrollY > 30);
        });
    }

    // ─── User dropdown toggle ───
    const userBtn = document.querySelector('.nav-user-btn');
    const dropdown = document.querySelector('.user-dropdown');
    if (userBtn && dropdown) {
        userBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            dropdown.classList.toggle('show');
        });
        document.addEventListener('click', () => dropdown.classList.remove('show'));
    }

    // ─── Mobile nav toggle ───
    const navToggle = document.querySelector('.nav-toggle');
    const navLinks = document.querySelector('.nav-links');
    if (navToggle && navLinks) {
        navToggle.addEventListener('click', () => {
            navLinks.style.display = navLinks.style.display === 'flex' ? 'none' : 'flex';
        });
    }

    // ─── Flash message auto-dismiss ───
    document.querySelectorAll('.flash-alert').forEach(alert => {
        setTimeout(() => {
            alert.style.animation = 'slideInRight 0.4s ease reverse';
            setTimeout(() => alert.remove(), 400);
        }, 5000);
    });
    document.querySelectorAll('.flash-close').forEach(btn => {
        btn.addEventListener('click', () => {
            const alert = btn.closest('.flash-alert');
            alert.style.animation = 'slideInRight 0.4s ease reverse';
            setTimeout(() => alert.remove(), 400);
        });
    });

    // ─── Password toggles ───
    document.querySelectorAll('.toggle-password').forEach(btn => {
        btn.addEventListener('click', () => {
            const input = btn.previousElementSibling;
            if (input) {
                input.type = input.type === 'password' ? 'text' : 'password';
                const icon = btn.querySelector('i');
                if (icon) icon.className = input.type === 'password' ? 'bi bi-eye' : 'bi bi-eye-slash';
            }
        });
    });

    // ─── Skills tag preview ───
    document.querySelectorAll('[data-skills-input]').forEach(input => {
        const previewId = input.dataset.skillsInput;
        const preview = document.getElementById(previewId);
        if (!preview) return;

        function renderTags() {
            const skills = input.value.split(',').map(s => s.trim()).filter(s => s);
            preview.innerHTML = skills.map(s =>
                `<span class="preview-tag">${s} <i class="remove-skill" data-skill="${s}">×</i></span>`
            ).join('');
        }

        input.addEventListener('input', renderTags);
        renderTags();

        preview.addEventListener('click', (e) => {
            if (e.target.classList.contains('remove-skill')) {
                const skillToRemove = e.target.dataset.skill;
                const skills = input.value.split(',').map(s => s.trim()).filter(s => s && s !== skillToRemove);
                input.value = skills.join(', ');
                renderTags();
            }
        });
    });

    // ─── Resume drag & drop ───
    document.querySelectorAll('.resume-upload-zone').forEach(zone => {
        const fileInput = zone.querySelector('input[type="file"]');
        if (!fileInput) return;

        zone.addEventListener('click', () => fileInput.click());
        zone.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('drag-over'); });
        zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
        zone.addEventListener('drop', (e) => {
            e.preventDefault();
            zone.classList.remove('drag-over');
            if (e.dataTransfer.files.length) {
                fileInput.files = e.dataTransfer.files;
                const name = e.dataTransfer.files[0].name;
                zone.querySelector('.ruz-text').textContent = `Selected: ${name}`;
            }
        });
        fileInput.addEventListener('change', () => {
            if (fileInput.files.length) {
                zone.querySelector('.ruz-text').textContent = `Selected: ${fileInput.files[0].name}`;
            }
        });
    });

    // ─── Animated stat counters ───
    const counters = document.querySelectorAll('.stat-number, .stat-card-value');
    const animateCounter = (el) => {
        const target = parseInt(el.textContent) || 0;
        if (target === 0) return;
        let current = 0;
        const step = Math.max(1, Math.ceil(target / 40));
        const timer = setInterval(() => {
            current += step;
            if (current >= target) { current = target; clearInterval(timer); }
            el.textContent = current.toLocaleString();
        }, 30);
    };

    if (counters.length) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    animateCounter(entry.target);
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.5 });
        counters.forEach(c => observer.observe(c));
    }

    // ─── Hero particles ───
    const particleCanvas = document.querySelector('.hero-bg-particles');
    if (particleCanvas) {
        const canvas = document.createElement('canvas');
        canvas.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
        particleCanvas.appendChild(canvas);
        const ctx = canvas.getContext('2d');
        let particles = [];

        function resize() {
            canvas.width = canvas.offsetWidth;
            canvas.height = canvas.offsetHeight;
        }
        resize();
        window.addEventListener('resize', resize);

        for (let i = 0; i < 50; i++) {
            particles.push({
                x: Math.random() * canvas.width,
                y: Math.random() * canvas.height,
                r: Math.random() * 2 + 0.5,
                dx: (Math.random() - 0.5) * 0.4,
                dy: (Math.random() - 0.5) * 0.4,
                alpha: Math.random() * 0.4 + 0.1,
            });
        }

        function animate() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            particles.forEach(p => {
                p.x += p.dx;
                p.y += p.dy;
                if (p.x < 0 || p.x > canvas.width) p.dx *= -1;
                if (p.y < 0 || p.y > canvas.height) p.dy *= -1;
                ctx.beginPath();
                ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
                ctx.fillStyle = `rgba(139, 92, 246, ${p.alpha})`;
                ctx.fill();
            });

            // lines between nearby particles
            for (let i = 0; i < particles.length; i++) {
                for (let j = i + 1; j < particles.length; j++) {
                    const dx = particles[i].x - particles[j].x;
                    const dy = particles[i].y - particles[j].y;
                    const dist = Math.sqrt(dx * dx + dy * dy);
                    if (dist < 120) {
                        ctx.beginPath();
                        ctx.moveTo(particles[i].x, particles[i].y);
                        ctx.lineTo(particles[j].x, particles[j].y);
                        ctx.strokeStyle = `rgba(139, 92, 246, ${0.08 * (1 - dist / 120)})`;
                        ctx.stroke();
                    }
                }
            }
            requestAnimationFrame(animate);
        }
        animate();
    }

    // ─── Animate on scroll fadeIn ───
    const fadeEls = document.querySelectorAll('.step-card, .job-card, .stat-card, .chart-card, .applicant-card');
    if (fadeEls.length) {
        const fadeObserver = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.style.opacity = '1';
                    entry.target.style.transform = 'translateY(0)';
                    fadeObserver.unobserve(entry.target);
                }
            });
        }, { threshold: 0.1 });
        fadeEls.forEach(el => {
            el.style.opacity = '0';
            el.style.transform = 'translateY(20px)';
            el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
            fadeObserver.observe(el);
        });
    }
});
