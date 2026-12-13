# Rick’s Web Development — static website

This is a static HTML, CSS and JavaScript website. It is designed for GitHub Pages and sends project enquiries directly to WhatsApp. It does not need Flask, Python, a database, an admin dashboard or a server.

## Before publishing

1. Open `index.html`.
2. Find `const PHONE = "233XXXXXXXXX";` near the bottom.
3. Replace the placeholder with your WhatsApp number in international format, using digits only. For Ghana, for example, `024 123 4567` becomes `233241234567`.
4. Save and test the buttons. The project planner creates a WhatsApp message using the visitor’s selected business type, features, name and contact number.

## Publish with GitHub Pages

1. Create or open the repository named `Fredrick1shim.github.io`.
2. Upload `index.html` and this `README.md` to the repository root (not inside another folder).
3. In the repository, open **Settings → Pages**.
4. Under **Build and deployment**, choose **Deploy from a branch**, select **main** and **/(root)**, then save.
5. Wait for GitHub Pages to publish the site. It will be available at `https://Fredrick1shim.github.io/`.

## What works

- Responsive homepage, services, sample concepts and pricing sections.
- Project planner with selectable business type and features.
- WhatsApp contact button, package enquiry buttons and custom project brief.
- No form submission to a server and no lead database. Visitors send the message themselves in WhatsApp.

## Important scope note

This version is a WhatsApp-first catalogue/lead-generation website. It does not include a shopping cart, online checkout, Mobile Money payment processing, customer accounts or a product-management admin panel. Those features need a separate backend or third-party service.
