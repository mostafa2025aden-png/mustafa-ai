# FormPassport 0.2.2

FormPassport is an early prototype for testing whether public web forms tolerate common international identity and contact formats.

## Current capabilities
- Opens a public HTTP(S) page that the operator owns or is authorized to test.
- Detects up to 120 input, select and textarea fields.
- Classifies common name, email, phone, address, city and postal-code fields.
- Tests synthetic country profiles for the US, UK, Saudi Arabia and Yemen.
- Tests name edge cases (single-word, Arabic, long and punctuation), address variations, phone formatting and missing postal codes.
- Reports the detected field inventory, fields recognized for testing, and browser-side validation findings.\n- Lets the user download the report locally as JSON.
- Limits browser requests to GET, HEAD and OPTIONS, blocks service workers and caps the number of browser requests per scan.
- Does not submit forms, click purchase buttons or save reports in a database.

## Important limitations
This is still an MVP. It checks browser-side HTML validity after filling fields. It does not prove server-side acceptance, complete checkout flows, authenticated pages, custom validation logic, accessibility, or payment behavior. Dynamic forms may not expose every field immediately. Some field types may be classified incorrectly. A zero-issue report is not a guarantee that a site accepts every user worldwide.

Only test websites you own or are explicitly authorized to assess.

## Downloadable package\n\nA GitHub Actions workflow creates a ZIP of this application after the unit tests pass. Open the repository Actions tab, choose **FormPassport downloadable package**, open the latest successful run, and download the `FormPassport-0.2.2` artifact. This ZIP is the application source package, not an Android APK.\n\n## Deploy on Render
Repository: https://github.com/mostafa2025aden-png/mustafa-ai  
Root directory: `formpassport`  
Branch: `main`  
Health check: `/healthz`

## Local run
```bash
docker build -t formpassport .
docker run -p 10000:10000 formpassport
```

## Unit tests
```bash
python -m unittest formpassport.test_server
```
