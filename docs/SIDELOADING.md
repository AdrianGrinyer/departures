# Install the app from Windows

You need an iPhone on iOS 26 or newer, a USB cable and a free Apple ID. The first time takes a while. Later installs are only steps 4 and 5.

Sideloadly signs the app by logging in to Apple with your Apple ID. It is a third party program, so consider making a second, free Apple ID just for this. Always use the same one.

## Once only

**1. Install iTunes and iCloud from Apple's website.** The Microsoft Store versions do not work with Sideloadly, so uninstall those first. The Sideloadly site links to the right ones. Restart the PC.

**2. Install Sideloadly** from https://sideloadly.io.

**3. Connect the iPhone by cable.** Unlock it, open iTunes and tap **Trust** on the phone.

## Each new build

**4. Download the app.** On the GitHub page, open **Actions**, open the newest run with a green tick, and download **Departures-ipa** at the bottom. You must be signed in to GitHub. Unzip it to get `Departures.ipa`.

**5. Install it.** Open Sideloadly, choose your iPhone, drag in `Departures.ipa`, enter the Apple ID, turn on automatic refresh and press **Start**. Do not remove app extensions or PlugIns in the advanced options, because the widget is one. If it asks for a code, use the one Apple sends you.

## First launch only

**6. Turn on Developer Mode.** Settings > Privacy & Security > Developer Mode. The phone restarts. The option only appears after step 5.

**7. Trust the app.** Settings > General > VPN & Device Management, tap your Apple ID, then **Trust**.

## The 7 day limit

The app stops opening 7 days after it was signed. To have it renewed for you, turn on **Sync with this iPhone over Wi-Fi** in iTunes. Sideloadly then renews it when the PC is on, the phone is on the same Wi-Fi and its screen is on. Otherwise repeat step 5. Installing over the top keeps your settings; deleting the app loses them.

## Phase 0 checklist

**Sharing**
1. Open the app. Note whether **Shared storage** says Open or Failed.
2. Add the **Departures** widget to the Home Screen.
3. In the app, tap **Send a new code to the widget**. The widget should show the same code within a few seconds.
4. On the widget, tap the refresh arrow. The updated time should change, and **Own fetch** should say Worked.
5. Hold the widget, choose **Edit Widget** and change the label. The new label should appear.

**Live Activity**
1. Go outside or near a window. Tap **Start 15 minute test** and allow location **While Using the App**.
2. Lock the phone and leave it for at least 15 minutes. Do not open the app during that time.
3. Glance at the Lock Screen now and then. The update number should keep rising.
4. Open the app. **Result** should say Passed.
5. Repeat once on a real journey, with Low Power Mode off.

Tap **Share results** and paste the text back. It contains no location or account details.
