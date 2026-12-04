/**
 * Voting Management System - Main Interactive JavaScript
 */

document.addEventListener('DOMContentLoaded', function () {
    initLiveClock();
    initMobileNav();
    initFaqAccordion();
    initAnimatedCounters();
    initFormValidations();
});

/**
 * 1. Live System Clock in Top Bar
 */
function initLiveClock() {
    const clockEl = document.getElementById('currentClock');
    if (!clockEl) return;

    function updateTime() {
        const now = new Date();
        const options = {
            weekday: 'short',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        };
        clockEl.textContent = now.toLocaleDateString('en-US', options) + ' (Online)';
    }

    updateTime();
    setInterval(updateTime, 1000);
}

/**
 * 2. Mobile Navigation Toggle
 */
function initMobileNav() {
    const navToggle = document.getElementById('navToggle');
    const navMenu = document.getElementById('navMenu');

    if (navToggle && navMenu) {
        navToggle.addEventListener('click', function () {
            navMenu.classList.toggle('show');
            const icon = navToggle.querySelector('i');
            if (navMenu.classList.contains('show')) {
                icon.classList.remove('fa-bars');
                icon.classList.add('fa-xmark');
            } else {
                icon.classList.remove('fa-xmark');
                icon.classList.add('fa-bars');
            }
        });
    }
}

/**
 * 3. FAQ Accordion (on About Page)
 */
function initFaqAccordion() {
    const accordionHeaders = document.querySelectorAll('.accordion-header');
    accordionHeaders.forEach(header => {
        header.addEventListener('click', function () {
            const item = this.parentElement;
            const isOpen = item.classList.contains('active');

            // Close siblings
            document.querySelectorAll('.accordion-item').forEach(i => i.classList.remove('active'));

            if (!isOpen) {
                item.classList.add('active');
            }
        });
    });
}

/**
 * 4. Animated Number Counters
 */
function initAnimatedCounters() {
    const counters = document.querySelectorAll('.stat-number[data-target]');
    if (counters.length === 0) return;

    counters.forEach(counter => {
        const target = +counter.getAttribute('data-target');
        if (isNaN(target) || target === 0) return;

        let count = 0;
        const speed = Math.max(1, Math.floor(target / 40));

        const updateCount = () => {
            count += speed;
            if (count < target) {
                counter.innerText = count;
                setTimeout(updateCount, 30);
            } else {
                counter.innerText = target;
            }
        };

        updateCount();
    });
}

/**
 * 5. Password Visibility Toggle
 */
function togglePasswordVisibility(inputId, buttonEl) {
    const input = document.getElementById(inputId);
    if (!input) return;

    const icon = buttonEl.querySelector('i');
    if (input.type === 'password') {
        input.type = 'text';
        icon.classList.remove('fa-eye');
        icon.classList.add('fa-eye-slash');
    } else {
        input.type = 'password';
        icon.classList.remove('fa-eye-slash');
        icon.classList.add('fa-eye');
    }
}

/**
 * 6. Copy to Clipboard with Feedback
 */
function copyToClipboard(text, buttonEl) {
    navigator.clipboard.writeText(text).then(function () {
        const originalHtml = buttonEl.innerHTML;
        buttonEl.innerHTML = '<i class="fa-solid fa-check text-success"></i>';
        setTimeout(() => {
            buttonEl.innerHTML = originalHtml;
        }, 1800);
    }).catch(function (err) {
        console.error('Could not copy text: ', err);
    });
}

/**
 * 7. Client-side Form Validation
 */
function initFormValidations() {
    const registerForm = document.getElementById('registerForm');
    if (registerForm) {
        registerForm.addEventListener('submit', function (e) {
            const pwd = document.getElementById('password').value;
            const confirm = document.getElementById('confirm_password').value;

            if (pwd !== confirm) {
                e.preventDefault();
                alert('Passwords do not match! Please verify your password entry.');
            }
        });
    }
}

