document.addEventListener('DOMContentLoaded', function() {
    // Auto-hide alerts
    setTimeout(() => {
        document.querySelectorAll('.alert').forEach(alert => {
            alert.style.display = 'none';
        });
    }, 5000);
    
    // Cart count update
    updateCartCount();
});

function updateCartCount() {
    const cartCounts = document.querySelectorAll('.cart-count');
    cartCounts.forEach(count => {
        if (count.textContent == '0') {
            count.style.display = 'none';
        }
    });
}

// Quantity controls
function increaseQuantity(inputId) {
    const input = document.getElementById(inputId);
    if (input && parseInt(input.value) < 10) {
        input.value = parseInt(input.value) + 1;
    }
}

function decreaseQuantity(inputId) {
    const input = document.getElementById(inputId);
    if (input && parseInt(input.value) > 1) {
        input.value = parseInt(input.value) - 1;
    }
}
// أضف هذا للتحكم في الكمية
function updateQuantity(inputId, change) {
    const input = document.getElementById(inputId);
    let value = parseInt(input.value) + change;
    if (value >= 1 && value <= 10) {
        input.value = value;
    }
}
