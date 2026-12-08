import { Resend } from 'resend';

const apiKey = process.env.RESEND_API_KEY;
if (!apiKey) {
  console.error('Missing RESEND_API_KEY. Set it in the repository-root .env before running this script.');
  process.exit(1);
}

const resend = new Resend(apiKey);

try {
  const { data, error } = await resend.emails.send({
    from: 'onboarding@resend.dev',
    to: 'jsulkoski@gmail.com',
    subject: 'Hello World',
    html: '<p>Congrats on sending your <strong>first email</strong>!</p>',
  });

  if (error) {
    console.error('Resend could not send the email:', error.message);
    process.exitCode = 1;
  } else {
    console.log('Email accepted by Resend. ID:', data?.id ?? '(not provided)');
  }
} catch (error) {
  console.error('Email request failed:', error instanceof Error ? error.message : 'Unknown error');
  process.exitCode = 1;
}
