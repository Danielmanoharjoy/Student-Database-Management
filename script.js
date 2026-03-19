function openSection(section) {
  // Replace alerts with real page navigation when you create those pages.
  switch (section) {
    case "application":
       window.location.href = "application.html";
      break;
    case "students":
      window.location.href = "students.html";
      break;
    case "teachers":
      alert("Navigate to Teacher Management page (teachers.html).");
      // window.location.href = "teachers.html";
      break;
    case "fees":
      alert("Navigate to Fee Management page (fees.html).");
      // window.location.href = "fees.html";
      break;
    default:
      console.warn("Unknown section:", section);
  }
}