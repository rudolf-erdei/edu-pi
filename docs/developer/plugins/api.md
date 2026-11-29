# Plugin API Reference

Complete API reference for the Tinko PluginBase class.

## PluginBase Class

All plugins must inherit from `PluginBase` and implement required methods.

### Class Definition

```python
from core.plugin_system.base import PluginBase

class Plugin(PluginBase):
    name = "Plugin Name"
    description = "Description"
    author = "Author"
    version = "1.0.0"
    icon = "star"
    
    def boot(self): ...
    def register(self): ...
    def uninstall(self): ...
```

### Metadata Attributes

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `name` | str | Yes | Display name |
| `description` | str | Yes | Short description |
| `author` | str | Yes | Plugin author |
| `version` | str | Yes | Semantic version (x.y.z) |
| `icon` | str | No | Font Awesome icon name |
| `requires` | list | No | Plugin dependencies (see below) |

### Plugin Dependencies

Use the `requires` attribute to declare dependencies on other plugins. This ensures that dependent plugins are loaded first.

```python
class Plugin(PluginBase):
    name = "My Plugin"
    description = "A plugin that uses LCD display"
    author = "Developer"
    version = "1.0.0"
    icon = "star"
    requires = ["plugins.edupi.lcd_display"]
```

**Calling Other Plugins:**

Once a dependency is declared, you can import and use the other plugin's services:

```python
def some_method(self):
    from plugins.edupi.lcd_display.lcd_service import lcd_service
    from plugins.edupi.lcd_display.mood import Mood
    
    if lcd_service.is_initialized():
        lcd_service.set_mood(Mood.HAPPY)
        lcd_service.show_text("Hello from My Plugin!")
```

**Best Practices:**
- Always check `lcd_service.is_initialized()` before calling LCD methods
- Handle import errors gracefully in case the dependency is not available
- Document which plugins you depend on in your plugin's README

## Lifecycle Methods

### boot()

Called when plugin is loaded and enabled.

```python
def boot(self) -> None:
    """Initialize plugin."""
    # Register GPIO pins
    self.register_gpio_pins({
        'sensor': 4,
        'led': 17
    })
    
    # Schedule background tasks
    self.register_schedule(
        interval=60,
        callback=self.read_sensor
    )
```

**Use for:**
- GPIO pin registration
- Hardware initialization
- Background task scheduling
- Event listener registration

### register()

Called after boot() to register Django components.

```python
def register(self) -> None:
    """Register components."""
    from .models import MyModel
    from .views import MyView
    
    # Register models
    self.register_model(MyModel)
    
    # Register URLs
    self.register_url_pattern('', MyView.as_view())
    
    # Register settings
    self.register_setting('timeout', 'Timeout', default=30)
```

**Use for:**
- Model registration
- URL registration
- Admin menu items
- Settings registration

### uninstall()

Called when plugin is disabled or removed.

```python
def uninstall(self) -> None:
    """Cleanup resources."""
    self.cleanup_gpio_pins()
    # Additional cleanup...
```

**Use for:**
- GPIO cleanup
- Remove event listeners
- Save pending data
- Release resources

## GPIO Methods

### register_gpio_pins()

Request GPIO pins for exclusive use.

```python
def boot(self):
    self.register_gpio_pins({
        'led_red': 17,
        'led_green': 27,
        'sensor': 4
    })
```

**Parameters:**
- `pins`: dict[str, int] - Pin name to BCM number mapping

**Raises:**
- `GPIOPinConflictError`: If pins already allocated

### get_gpio_pin()

Get BCM pin number by name.

```python
def some_method(self):
    led_pin = self.get_gpio_pin('led_red')  # Returns 17
```

**Returns:** int - BCM pin number

### cleanup_gpio_pins()

Release all allocated GPIO pins.

```python
def uninstall(self):
    self.cleanup_gpio_pins()
```

## Configuration Methods

### register_settings_tab()

Declare the page that edits this plugin's configuration. The Settings page
shows one tab per declared page and links to it. The plugin page stays the
only editor, so there is no second form to keep in sync.

```python
def register(self):
    self.register_settings_tab(
        _("My Plugin"),
        "/plugins/acme/my_plugin/config/",
        description=_("Thresholds and timings"),
        icon="cog",
    )
```

**Parameters:**
- `label`: Tab label
- `url`: Literal path of the plugin's settings page (a URL name cannot be
  reversed yet when `register()` runs)
- `description`: One line shown on the tab's card
- `icon`: Icon name the Settings template understands

### register_setting()

Records metadata about a setting on the plugin instance (`get_config("settings")`).
**No page renders this**, and it is not a storage mechanism — keep the real
configuration in a plugin model and edit it on the plugin's own page, declared
with `register_settings_tab()` above.

```python
def register(self):
    # Text setting
    self.register_setting(
        'api_key',
        'API Key',
        default='',
        field_type='text'
    )
    
    # Number setting
    self.register_setting(
        'interval',
        'Update Interval',
        default=60,
        field_type='number',
        min=10,
        max=3600
    )
    
    # Select setting
    self.register_setting(
        'mode',
        'Mode',
        default='auto',
        field_type='select',
        choices=[
            ('auto', 'Automatic'),
            ('manual', 'Manual')
        ]
    )
```

**Parameters:**
- `key`: Setting identifier
- `label`: Display label
- `default`: Default value
- `field_type`: text, number, select, boolean
- `min/max`: For number type
- `choices`: For select type

### get_config()

Read setting value.

```python
def some_method(self):
    interval = self.get_config('interval', default=60)
```

### set_config()

Set setting value.

```python
def some_method(self):
    self.set_config('interval', 120)
```

## URL Methods

### register_url_pattern()

Add URL routes.

```python
def register(self):
    from django.urls import path
    from . import views
    
    self.register_url_pattern(
        'dashboard/',
        views.DashboardView.as_view(),
        name='dashboard'
    )
```

URLs are prefixed: `/plugins/{author}/{plugin_name}/`

### Visibility: show_on_home and register_nav_item()

Every enabled plugin gets a card on the Home dashboard. Two declarations
control where else it appears:

```python
class Plugin(PluginBase):
    # Default True. False keeps the plugin out of the dashboard; it stays
    # reachable by URL (useful for support plugins or ones another app opens).
    show_on_home = True

    def register(self):
        # Optional: a link in the navbar, on every page. Most plugins do not
        # need one — their Home card is the way in.
        self.register_nav_item(
            _("My Plugin"),
            "/plugins/acme/myplugin/",
            icon="star",
            order=100,
        )
```

`order` places links relative to Home (lower sits closer); ties sort by label.
A plugin can be hidden from Home and still declare a navbar link.

**Removed:** `register_admin_menu()` wrote into a list nothing read. Use the
declarations above instead.

## Model Methods

### register_model()

Register Django model.

```python
def register(self):
    from .models import Reading
    self.register_model(Reading)
```

**Important:** Set `app_label` in model Meta:

```python
class Reading(models.Model):
    class Meta:
        app_label = 'acme_myplugin'
```

## Scheduling Methods

### register_schedule()

Run function periodically.

```python
def boot(self):
    self.register_schedule(
        interval=300,      # seconds
        callback=self.update,
        name='updater'     # optional
    )

def update(self):
    # Called every 5 minutes
    pass
```

## Event System

### register_event()

Listen to events.

```python
def boot(self):
    self.register_event(
        'noise.level_changed',
        self.on_noise_change
    )

def on_noise_change(self, level, timestamp):
    print(f"Noise: {level}")
```

### emit_event()

Trigger events.

```python
def some_method(self):
    self.emit_event(
        'myplugin.sensor_read',
        value=42,
        timestamp=now()
    )
```

## Activity Methods

A classroom Pi runs one activity at a time: the speaker, the LEDs and the
robot face are shared hardware, so a plugin that starts something has to be
able to quiet whatever else is running. Each plugin declares how to stop what
it runs, and the plugin that wants the room asks for it.

### register_activity()

Declare something this plugin runs that another can stop. Call it in `boot()`,
once — not when the activity starts. The callable must therefore be safe to
call while nothing is running.

```python
def boot(self):
    self.register_activity(
        "monitoring",                 # short name, unique in this plugin
        self._stop_monitoring,
        description=_("Noise monitoring and LEDs"),
    )

def _stop_monitoring(self):
    from .noise_service import noise_service
    noise_service.stop_monitoring()   # already returns early if not running
```

### get_activities()

The activities this plugin registered, as `{name: {"stop", "description",
"plugin"}}`.

### stop_activities()

Stop every activity this plugin registered, and return the names it stopped.
Each callable is called on its own, so one that raises does not leave the
others running — the error is logged instead.

### PluginManager.stop_other_activities()

Stop what every other plugin is running. Called by the plugin claiming the
room, usually through a small module of its own so the decision is visible in
one place:

```python
from core.plugin_system.base import plugin_manager

plugin_manager.stop_other_activities(
    except_plugins=("plugins.edupi.lcd_display",),   # shared output, not a competitor
    reason="Touch Piano",
)
```

Plugins that are disabled, and plugins that registered nothing, are skipped.

**Order matters when the display is involved.** A plugin that owns the robot
face usually hands it back to the display's default as it stops, so set the
face you want *after* calling this.

```python
plugin_manager.stop_other_activities(...)
lcd_service.set_mood_by_name("happy")
```

## Utility Methods

### get_identifier()

Get plugin import path.

```python
id = self.get_identifier()  # "plugins.acme.myplugin"
```

### get_namespace()

Get plugin namespace.

```python
ns = self.get_namespace()  # "acme.myplugin"
```

## Best Practices

1. **Always cleanup GPIO** in `uninstall()`
2. **Handle exceptions** gracefully
3. **Use type hints** for better code
4. **Log important events**
5. **Document your plugin**

## Example: Complete Plugin

```python
from core.plugin_system.base import PluginBase

class Plugin(PluginBase):
    name = "Example Plugin"
    description = "Demonstrates all API features"
    author = "Developer"
    version = "1.0.0"
    icon = "star"
    
    def boot(self):
        self.register_gpio_pins({'led': 17})
        self.register_schedule(60, self.update)
    
    def register(self):
        from .models import Data
        from .views import Dashboard
        
        self.register_model(Data)
        self.register_url_pattern('', Dashboard.as_view())
        self.register_setting('interval', 'Interval', default=60)
    
    def uninstall(self):
        self.cleanup_gpio_pins()
    
    def update(self):
        # Periodic update
        pass
```

## See Also

- [Plugin Tutorial](tutorial.md) - Step-by-step guide
- [Best Practices](best-practices.md) - Development guidelines
