import { expect, test } from '@playwright/test'

const API_BASE_URL = 'http://127.0.0.1:8010'
const authHeaders = {
  'Content-Type': 'application/json',
  'X-API-Key': 'playwright-test-key',
  'X-Actor-Name': 'CEO',
  'X-Actor-Role': 'CEO',
}

function trackBrowserErrors(page) {
  const consoleErrors = []
  const pageErrors = []

  page.on('console', (message) => {
    if (message.type() === 'error') {
      consoleErrors.push(message.text())
    }
  })

  page.on('pageerror', (error) => {
    pageErrors.push(error.message)
  })

  return { consoleErrors, pageErrors }
}

function expectNoBrowserErrors(capture) {
  expect(capture.consoleErrors, `Unexpected browser console errors:\n${capture.consoleErrors.join('\n')}`).toEqual([])
  expect(capture.pageErrors, `Unexpected uncaught page errors:\n${capture.pageErrors.join('\n')}`).toEqual([])
}

async function seedProtectedUiState(request) {
  const createRunResponse = await request.post(`${API_BASE_URL}/runs/execute`, {
    headers: authHeaders,
    data: {
      mock_mode: true,
      save_artifact: false,
      strategy_profile: 'balanced',
    },
  })
  expect(createRunResponse.ok()).toBeTruthy()
  const createRunPayload = await createRunResponse.json()

  const approveRunResponse = await request.post(`${API_BASE_URL}/runs/${createRunPayload.run.id}/approve`, {
    headers: authHeaders,
    data: {
      approved_by: 'CEO',
      notes: 'Seed initiative for browser smoke coverage.',
    },
  })
  expect(approveRunResponse.ok()).toBeTruthy()
}

async function openCleanApp(page) {
  await page.addInitScript(() => {
    window.localStorage.clear()
    window.sessionStorage.clear()
  })

  await page.goto('/')
  await expect(page.getByPlaceholder('Enter API key for protected pages')).toHaveValue('')
  await expect(page.locator('aside').getByText('Protected pages and write actions use this key.')).toBeVisible()
}

async function openNavItem(page, label, headingPattern) {
  await page.locator('aside').getByRole('button', { name: label, exact: true }).click()
  await expect(page.getByRole('heading', { name: headingPattern })).toBeVisible()
  await expect(page.getByText('API key required').first()).toBeVisible()
}

test.beforeAll(async ({ request }) => {
  await seedProtectedUiState(request)
})

test('protected pages show API key required via sidebar navigation with no browser errors', async ({ page }) => {
  const capture = trackBrowserErrors(page)

  await openCleanApp(page)

  const navChecks = [
    { label: 'CTO Dashboard', heading: /CTO dashboard/i },
    { label: 'Engineering', heading: /Engineering/i },
    { label: 'Infrastructure', heading: /Infrastructure/i },
    { label: 'Incidents', heading: /Incidents/i },
    { label: 'CPO Dashboard', heading: /CPO dashboard/i },
    { label: 'Roadmap', heading: /Roadmap/i },
    { label: 'Customers', heading: /Customers/i },
    { label: 'Revenue', heading: /Revenue/i },
    { label: 'Initiatives', heading: /Initiatives/i },
    { label: 'Connectors', heading: /Connectors/i },
    { label: 'Runs', heading: /Runs/i },
  ]

  for (const navCheck of navChecks) {
    await openNavItem(page, navCheck.label, navCheck.heading)
  }

  expectNoBrowserErrors(capture)
})

test('protected actions are disabled or hidden without entering an API key', async ({ page }) => {
  const capture = trackBrowserErrors(page)

  await openCleanApp(page)

  await openNavItem(page, 'Runs', /Runs/i)
  await expect(page.locator('main').getByRole('button', { name: 'Generate Mock Run', exact: true })).toBeDisabled()
  await expect(page.locator('main').getByRole('button', { name: 'Approve', exact: true })).toBeDisabled()
  await expect(page.locator('main').getByRole('button', { name: 'Reject', exact: true })).toBeDisabled()
  await page.getByPlaceholder('Override decision').fill('Override without credentials')
  await expect(page.locator('main').getByRole('button', { name: 'Override', exact: true })).toBeDisabled()
  await expect(page.locator('main').getByRole('button', { name: 'Execute', exact: true })).toBeDisabled()

  await openNavItem(page, 'Connectors', /Connectors/i)
  await expect(page.locator('main').getByRole('button', { name: 'Sync', exact: true })).toHaveCount(0)

  await openNavItem(page, 'Initiatives', /Initiatives/i)
  await expect(page.locator('main').getByRole('button', { name: 'Add Outcome', exact: true }).first()).toBeDisabled()
  await expect(page.locator('main').getByRole('button', { name: 'IN PROGRESS', exact: true }).first()).toBeDisabled()

  await openNavItem(page, 'Customers', /Customers/i)
  await expect(page.locator('main').getByRole('button', { name: 'Save signal', exact: true })).toHaveCount(0)

  expectNoBrowserErrors(capture)
})
