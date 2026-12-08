// Newsletter sign-up: posts to Netlify Forms without leaving the page.
{
  for (const form of document.querySelectorAll('form.signup')) {
    const note = form.querySelector('.note');
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      note.textContent = 'Signing you up…';
      try {
        const res = await fetch('/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: new URLSearchParams(new FormData(form)).toString(),
        });
        if (!res.ok) throw new Error(res.status);
        form.reset();
        note.textContent = "Thank you, you're on the list.";
      } catch (err) {
        note.textContent = "Sign-up isn't available on this preview. It will work once the site is live.";
      }
    });
  }
}
