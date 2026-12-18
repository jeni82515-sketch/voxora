// Welcome message
console.log("Smart Complaint Management System Loaded!");

// Button click animation
document.querySelectorAll("button").forEach(button => {
    button.addEventListener("click", function () {
        this.style.transform = "scale(0.95)";

        setTimeout(() => {
            this.style.transform = "scale(1)";
        }, 150);
    });
});

// Confirm before submitting complaint
document.querySelectorAll('form[action="/submit"]').forEach(form => {
    form.addEventListener("submit", function (event) {
        const confirmed = confirm(
            "Are you sure you want to submit this complaint?"
        );

        if (!confirmed) {
            event.preventDefault();
        }
    });
});