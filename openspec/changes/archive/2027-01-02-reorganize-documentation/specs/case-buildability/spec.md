# Spec Delta

## MODIFIED Requirements

### Requirement: Each gun has one build order
Each gun SHALL have one ordered list of build steps. Every printed part, bought part and lead of a configuration SHALL be placed exactly once, and every soldered or plugged end SHALL be connected exactly once. The parts list and the gun's guide SHALL take their steps from that list.

#### Scenario: A part nobody places
- **WHEN** a part is added to a gun and to no step
- **THEN** the check fails, naming the part

#### Scenario: A part left on the bench
- **WHEN** a part is put together with others and no step puts them in
  the gun
- **THEN** the check fails, naming the part

#### Scenario: The instructions follow the list
- **WHEN** a step's text or order is changed
- **THEN** the parts list changes with it, and the suite fails until the
  gun's guide gives the same steps

### Requirement: Each gun has one netlist
Each gun SHALL have one netlist naming every electrical connection. Each lead's ways, each header pin and each polarity in the parts list and the gun's guide SHALL come from it, and the voltage and current limits it uses SHALL each name their source.

#### Scenario: A lead that disagrees
- **WHEN** a lead's table gives a way a signal that the netlist does not
- **THEN** the check fails, naming the lead and the way

#### Scenario: A wire on the wrong pin
- **WHEN** a soldered wire ends on a pin that does not carry what the
  wire's table says, or on none
- **THEN** the check fails, naming the wire and the pin

#### Scenario: A ground wire left out
- **WHEN** a switch or a board has no way back to ground
- **THEN** the check fails, naming it

#### Scenario: Unmarked polarity
- **WHEN** a battery contact has no mark on the part or in the
  instructions that says which is positive
- **THEN** the check fails, naming the contact

### Requirement: A gun with known faults says so
Building a configuration with known faults SHALL print them, and its parts list SHALL open with a warning that names them. The case's README SHALL say at its start which guns can be built today, and the guide of a gun that cannot SHALL open with that warning.

#### Scenario: Building a faulty configuration
- **WHEN** a user builds a gun whose hub is listed as not fitting
- **THEN** the files are written, the command prints the fault, and the
  parts list begins by saying not to build this gun yet and why

#### Scenario: Opening the modular gun's guide
- **WHEN** a reader opens the guide of a gun with known faults
- **THEN** it begins by saying not to build that gun yet, and why
