(function () {
  'use strict';

  var apiBase = (window.NEXOVA_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
  var form = document.querySelector('[data-auth-form]');
  if (!form) return;

  var message = document.getElementById('form-message');
  var submit = form.querySelector('button[type="submit"]');

  function showMessage(text, kind) {
    message.textContent = text;
    message.className = 'message ' + kind;
    message.hidden = false;
  }

  function errorMessage(body, fallback) {
    if (body && typeof body.detail === 'string') return body.detail;
    return fallback;
  }

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    var data = new FormData(form);
    var flow = form.dataset.authForm;
    var originalLabel = submit.textContent;
    var keepDisabled = false;
    submit.disabled = true;
    submit.textContent = 'Please wait…';
    message.hidden = true;

    try {
      if (flow === 'forgot') {
        var forgotResponse = await fetch(apiBase + '/auth/forgot-password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: data.get('email') })
        });
        if (!forgotResponse.ok) throw new Error('We could not process the request. Please try again.');
        showMessage("If that address is registered, you'll receive a reset link shortly.", 'success');
        submit.textContent = 'Request sent';
        form.querySelectorAll('input, button').forEach(function (field) { field.disabled = true; });
        keepDisabled = true;
      } else if (flow === 'reset') {
        var token = new URLSearchParams(window.location.search).get('token');
        if (!token) throw new Error('This reset link is missing its token. Request a new link.');
        var newPassword = String(data.get('new_password'));
        var confirmPassword = String(data.get('confirm_password'));
        if (newPassword !== confirmPassword) throw new Error('The new passwords do not match.');
        var resetResponse = await fetch(apiBase + '/auth/reset-password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: token, new_password: newPassword })
        });
        var resetBody = await resetResponse.json().catch(function () { return {}; });
        if (!resetResponse.ok) throw new Error(errorMessage(resetBody, 'This reset link is invalid or expired.'));
        window.location.assign('../login/?reset=success');
      } else if (flow === 'change') {
        var changePassword = String(data.get('new_password'));
        if (changePassword !== String(data.get('confirm_password'))) {
          throw new Error('The new passwords do not match.');
        }
        var accessToken = localStorage.getItem('nexova_access_token');
        if (!accessToken) {
          window.location.assign('../../login/');
          return;
        }
        var changeResponse = await fetch(apiBase + '/auth/change-password', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + accessToken
          },
          body: JSON.stringify({
            current_password: data.get('current_password'),
            new_password: changePassword
          })
        });
        var changeBody = await changeResponse.json().catch(function () { return {}; });
        if (!changeResponse.ok) throw new Error(errorMessage(changeBody, 'Could not change password.'));
        form.reset();
        showMessage('Your password has been changed.', 'success');
      } else if (flow === 'login') {
        var loginBody = new URLSearchParams();
        loginBody.set('username', String(data.get('email')));
        loginBody.set('password', String(data.get('password')));
        var loginResponse = await fetch(apiBase + '/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: loginBody.toString()
        });
        var result = await loginResponse.json().catch(function () { return {}; });
        if (!loginResponse.ok) throw new Error(errorMessage(result, 'Email or password is incorrect.'));
        localStorage.setItem('nexova_access_token', result.access_token);
        window.location.assign('../account/change-password/');
      }
    } catch (error) {
      showMessage(error instanceof Error ? error.message : 'Something went wrong. Please try again.', 'error');
    } finally {
      if (!keepDisabled) {
        submit.disabled = false;
        submit.textContent = originalLabel;
      }
    }
  });

  if (form.dataset.authForm === 'login' && new URLSearchParams(window.location.search).get('reset') === 'success') {
    showMessage('Password reset successfully. You can now sign in.', 'success');
  }
})();
