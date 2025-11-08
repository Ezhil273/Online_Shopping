function validateRegisterForm(){
    let pass= document.getElementById("password").value;
    let confirmPass= document.getElementById("confirm_password").value;
    if (pass.length < 8){
        alert("Password must be atleast 8 chars long.");
        return false;
    }
    if (pass!=confirmPass){
        alert("Passwords don't match!");
        return false;
    }
    return true;
}