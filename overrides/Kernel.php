<?php

// Local override of Snipe-IT's app/Console/Kernel.php (based on v8.8.3).
// Derived from Snipe-IT, so this file stays under Snipe-IT's AGPL-3.0 license.
//
// mounted over the image's copy by docker-compose.yml. Times use APP_TIMEZONE.
// Re-diff against upstream when bumping APP_VERSION.

namespace App\Console;

use App\Models\Setting;
use Illuminate\Console\Scheduling\Schedule;
use Illuminate\Foundation\Console\Kernel as ConsoleKernel;

class Kernel extends ConsoleKernel
{
    /**
     * Define the application's command schedule.
     *
     * @return void
     */
    protected function schedule(Schedule $schedule)
    {
        if (Setting::getSettings()?->alerts_enabled === 1) {
            // Upstream: daily() at 00:00
            $schedule->command('snipeit:inventory-alerts')->weekdays()->at('07:00');
            $schedule->command('snipeit:expiring-alerts')->weekdays()->at('07:00');
            $schedule->command('snipeit:expected-checkin')->weekdays()->at('07:00');
            $schedule->command('snipeit:upcoming-audits')->weekdays()->at('07:00');
        }
        // Upstream: weekly() (Sunday 00:00)
        $schedule->command('snipeit:backup')->dailyAt('02:00');
        $schedule->command('backup:clean')->daily();
        $schedule->command('auth:clear-resets')->everyFifteenMinutes();
        $schedule->command('saml:clear_expired_nonces')->weekly();

        $schedule->command('snipeit:pull-inventory')
            ->daily()
            ->withoutOverlapping();

        // Push runs a few hours offset from the pull so the two
        // don't stack on a single Laravel scheduler tick if a slow
        // adapter's pull runs long.
        $schedule->command('snipeit:push-inventory')
            ->dailyAt('03:00')
            ->withoutOverlapping();
    }

    /**
     * This method is required by Laravel to handle any console routes
     * that are defined in routes/console.php.
     */
    protected function commands()
    {
        require base_path('routes/console.php');
        $this->load(__DIR__.'/Commands');
    }
}
