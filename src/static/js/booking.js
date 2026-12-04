const form = document.getElementById("booking-form");
const button = form.querySelector("button[type=submit]");

button.disabled = true;
form.addEventListener("change", function () {
    button.disabled = !form.querySelector("input[name=slot_id]:checked");
});