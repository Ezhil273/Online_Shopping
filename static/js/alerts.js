window.onload = function() {
    let flashMsg = document.getElementById("flash-msg");
    if (flashMsg) {
        setTimeout(() => {
            flashMsg.style.display = "none";
        }, 2000);
    }
};
