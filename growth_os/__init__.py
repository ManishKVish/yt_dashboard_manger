"""growth_os — the new growth system, built beside the publisher.

Phases 1 to 6 built these modules:

  limits        platform limits, in one place
  research      topic candidates from our archive, our queues and a trend read
  calendar      the week plan in the real slots
  channels      brand sheet and story template per channel
  storytelling  one storyboard per topic
  production    one rendered preview per channel, with QC
  packaging     three different packages per video
  approval      the approval state machine and the content hash
  adapter       the queue row, the queue lock and one publish call
  analytics     one reading per post, with a quality word
  performance   equal-age table and a recommendation with its evidence

Nothing in this package publishes a video on its own. The autopilot still does
the upload, from a queue row this package writes only when a human approved it.
"""
