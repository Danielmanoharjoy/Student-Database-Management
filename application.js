const form = document.getElementById("applicationForm");
const messageEl = document.getElementById("formMessage");

function setMessage(text, kind = "info") {
  messageEl.textContent = text;
  messageEl.style.color =
    kind === "error" ? "#b91c1c" : (kind === "success" ? "#047857" : "#0b2a3a");
}

// File helpers
function bindFileInput(inputId, hintId) {
  const input = document.getElementById(inputId);
  const hint = document.getElementById(hintId);

  input.addEventListener("change", () => {
    if (!input.files || input.files.length === 0) {
      hint.textContent = "No file selected";
      return;
    }

    const file = input.files[0];
    const okTypes = ["application/pdf", "image/jpeg", "image/png", "image/jpg"];

    // Some browsers may not set jpg separately; keep accept broad.
    const isPdf = file.type === "application/pdf";
    const isImg = file.type.startsWith("image/");

    if (!isPdf && !isImg) {
      hint.textContent = "Invalid file type (use PDF/JPG/PNG).";
      hint.style.color = "#b91c1c";
      input.value = "";
      return;
    }

    hint.textContent = `Selected: ${file.name}`;
    hint.style.color = "#4b5563";
  });
}

bindFileInput("aadhar", "aadharHint");
bindFileInput("tc", "tcHint");
bindFileInput("casteCert", "casteCertHint");
bindFileInput("photo", "photoHint");

// Form submit (front-end only)
form.addEventListener("submit", (e) => {
  e.preventDefault();

  // Simple check for required fields is handled by HTML `required`.
  const fd = new FormData(form);

  const payload = {
    firstName: fd.get("firstName"),
    middleName: fd.get("middleName"),
    lastName: fd.get("lastName"),
    gender: fd.get("gender"),
    dob: fd.get("dob"),
    fatherName: fd.get("fatherName"),
    motherName: fd.get("motherName"),
    caste: fd.get("caste"),
    motherTongue: fd.get("motherTongue"),
    religion: fd.get("religion"),
    prevSchool: fd.get("prevSchool"),
    prevClass: fd.get("prevClass"),
    prevMarks: fd.get("prevMarks"),
    presentClass: fd.get("presentClass"),
    address: fd.get("address"),
    email: fd.get("email"),
    phone: fd.get("phone"),
    altPhone: fd.get("altPhone"),
    totalAmount: fd.get("totalAmount"),
  };

  // Since we don't have backend yet, we just confirm.
  console.log("Application payload:", payload);

  setMessage("Submitted successfully! (Save to database next.)", "success");
});

// Reset message
form.addEventListener("reset", () => {
  setMessage("", "info");
});