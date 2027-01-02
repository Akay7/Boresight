# project-documentation Specification

## Purpose

Lets someone new to the project learn what it is, choose a way to use it, and
get it working from its documentation alone, and keeps that documentation in
agreement with the project.

## Requirements

### Requirement: The main README is an entrance
The main README SHALL say what Boresight is, list every way to use it with
what each needs and how far it has been proven, and link the guide for each.
It SHALL name what each top-level folder of the project holds. It SHALL be at
most 200 lines long.

#### Scenario: Choosing a gun
- **WHEN** a newcomer with a phone and no other hardware reads the main README
- **THEN** it tells them that a phone is enough, and links the phone's guide

#### Scenario: Finding what a folder is for
- **WHEN** a reader sees a top-level folder in the repository
- **THEN** the main README says in one line what it holds

#### Scenario: The README grows back
- **WHEN** a change makes the main README longer than 200 lines
- **THEN** the test suite fails, and its message says that guides belong in
  the documentation folder

### Requirement: Each subject has one home
Each subject SHALL be explained in one document. Any other document that needs
it SHALL link to it instead of repeating it. A short quick start MAY repeat a
command.

#### Scenario: Access to the virtual pointer
- **WHEN** the phone, ESP32-CAM, Pi and experiment guides need the user to
  grant access to `/dev/uinput`
- **THEN** each links to the one section that gives the rule

### Requirement: Each way to use it has a guide to the first shot
The phone, the ESP32-CAM and the Raspberry Pi gun SHALL each have a guide that
goes from nothing to a first shot, in numbered steps. Each guide SHALL say
what the user sees when a step has worked, and what to do about the usual
failures.

#### Scenario: A board that does not aim
- **WHEN** a user has followed the ESP32-CAM guide and the cursor does not move
- **THEN** the guide tells them, from the board's LED, what is wrong and what
  to do

### Requirement: The documentation says what has been proven
One document SHALL say, for each part of the project, whether it has run on
real hardware, has run only in tests or simulation, or is not built. A claim
of real use SHALL say on what and when. No other document SHALL contradict it.

#### Scenario: The Raspberry Pi gun
- **WHEN** a reader looks up the Pi gun before it has run on a Pi
- **THEN** the status document, the main README and the Pi's guide all say
  that it is untested on a Pi

### Requirement: Links in the documentation lead somewhere
Every link in the project's documents to a file, or to a section of one, SHALL
lead to one that exists. The test suite SHALL fail on one that does not, and
name the document and the link.

#### Scenario: A renamed section
- **WHEN** a heading that another document links to is renamed
- **THEN** the test suite fails, naming the document and the link

### Requirement: Examples in the documentation work
The settings files, messages and commands that the guides show SHALL be ones
the programs accept, and the test suite SHALL check them.

#### Scenario: An option that was removed
- **WHEN** a guide shows a command with an option that the program no longer has
- **THEN** the test suite fails, naming the document and the option

### Requirement: Programs point to documents that exist
A program's message or generated file that sends the user to the documentation
SHALL name a document and a section that exist.

#### Scenario: No access to the virtual pointer
- **WHEN** the server cannot open `/dev/uinput`
- **THEN** its message names the document and section that give the rule, and
  both exist
