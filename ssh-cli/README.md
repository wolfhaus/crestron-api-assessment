# SSH CLI Reference

## 4-Series control processors

Crestron documents the CP4N as a 4-Series processor with SSH support. Connect an SSH client to the processor's IP address or hostname using the configured SSH port. [CP4N specifications](https://docs.crestron.com/en-us/9214/Content/Topics/Specifications/Specifications-CP4N.htm) · [CP4N configuration](https://docs.crestron.com/en-us/9214/Content/Topics/Configuration/Configuration.htm)

| Console input | Result | Effect |
| --- | --- | --- |
| `help` | Lists command categories. | Displays help |
| `help all` | Lists the console commands exposed by the device. | Displays help |
| `<command> ?` | Shows the available options and parameters for the named command. | Displays help |

These entries come from Crestron's 4-Series manual. The command list can vary by firmware. This reference has no device-verified firmware coverage yet. [4-Series console command documentation](https://docs.crestron.com/en-us/8559/Content/Topics/Reference/Architecture.htm#Console)

When adding a device inventory, record the model, firmware version, and commands reported by `help all`. For individual commands, record the exact syntax and whether they display information or change device state.
