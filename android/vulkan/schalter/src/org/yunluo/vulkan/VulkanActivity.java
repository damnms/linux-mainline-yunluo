// SPDX-License-Identifier: Apache-2.0

package org.yunluo.vulkan;

import android.app.AlertDialog;
import android.os.Bundle;
import android.os.PowerManager;
import android.os.SystemProperties;

import androidx.preference.PreferenceFragmentCompat;
import androidx.preference.PreferenceScreen;
import androidx.preference.SwitchPreferenceCompat;

import com.android.settingslib.collapsingtoolbar.CollapsingToolbarBaseActivity;
import com.android.settingslib.widget.FooterPreference;

/** Settings, Display, Vulkan: sets the property that yunluo-vulkan.rc reads at the next start. */
public class VulkanActivity extends CollapsingToolbarBaseActivity {
    private static final String WANTED = "persist.sys.yunluo.vulkan";
    /** Set by yunluo-vulkan.rc when Vulkan is on since the last start */
    private static final String ACTIVE = "ro.hardware.vulkan";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state == null) {
            getSupportFragmentManager().beginTransaction()
                    .replace(com.android.settingslib.collapsingtoolbar.R.id.content_frame,
                            new VulkanFragment())
                    .commit();
        }
    }

    public static class VulkanFragment extends PreferenceFragmentCompat {
        private SwitchPreferenceCompat mSwitch;

        @Override
        public void onCreatePreferences(Bundle state, String rootKey) {
            PreferenceScreen screen = getPreferenceManager().createPreferenceScreen(requireContext());

            mSwitch = new SwitchPreferenceCompat(requireContext());
            mSwitch.setKey("vulkan");
            mSwitch.setPersistent(false);
            mSwitch.setTitle(R.string.use_vulkan);
            mSwitch.setChecked(wanted());
            mSwitch.setOnPreferenceChangeListener((preference, value) -> {
                SystemProperties.set(WANTED, (Boolean) value ? "1" : "0");
                update();
                if (wanted() != active()) {
                    askForRestart();
                }
                return true;
            });
            screen.addPreference(mSwitch);

            FooterPreference footer = new FooterPreference(requireContext());
            footer.setKey("footer");
            footer.setTitle(R.string.footer);
            screen.addPreference(footer);

            setPreferenceScreen(screen);
            update();
        }

        private void update() {
            mSwitch.setSummary(wanted() != active() ? R.string.after_restart
                    : active() ? R.string.on : R.string.off);
        }

        private void askForRestart() {
            new AlertDialog.Builder(requireContext())
                    .setTitle(R.string.restart_title)
                    .setMessage(R.string.restart_text)
                    .setPositiveButton(R.string.restart_now, (dialog, which) ->
                            requireContext().getSystemService(PowerManager.class).reboot(null))
                    .setNegativeButton(R.string.restart_later, null)
                    .show();
        }

        private static boolean wanted() {
            return SystemProperties.getBoolean(WANTED, false);
        }

        private static boolean active() {
            return !SystemProperties.get(ACTIVE).isEmpty();
        }
    }
}
