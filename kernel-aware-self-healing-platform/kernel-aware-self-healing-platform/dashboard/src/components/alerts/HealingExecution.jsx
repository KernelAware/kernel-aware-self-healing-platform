import React from 'react'

import {
  Wrench,
  CheckCircle,
  XCircle,
  LoaderCircle,
  Circle
} from 'lucide-react'


export default function HealingExecution({
  incident
}) {

  const healing = incident?.healing


  if (!healing) {
    return null
  }


  return (
    <div className="
      rounded-lg
      border border-border
      bg-card
    ">


      {/* HEADER */}

      <div className="
        flex items-center justify-between
        border-b border-border
        p-4
      ">

        <div className="
          flex items-center gap-2
        ">

          <Wrench
            size={17}
            className="text-success"
          />

          <h2 className="font-semibold">
            Healing Execution
          </h2>

        </div>


        <HealingStatus
          status={healing.status}
        />

      </div>


      <div className="space-y-5 p-4">


        {/* EXECUTION INFO */}

        <div className="
          grid grid-cols-2
          gap-4
          md:grid-cols-4
        ">

          <Info
            label="Action"
            value={healing.action}
          />

          <Info
            label="Executor"
            value={healing.executor}
          />

          <Info
            label="Attempts"
            value={
              `${healing.attempts || 0} /
              ${
                (healing.max_retries || 0)
                + 1
              }`
            }
          />

          <Info
            label="Execution Time"
            value={
              healing.execution_time ||
              'Running'
            }
          />

        </div>


        {/* STEPS */}

        {healing.steps && (

          <div>

            <p className="
              mb-3
              text-xs uppercase
              tracking-wide
              text-muted-foreground
            ">
              Execution Steps
            </p>


            <div className="space-y-2">

              {healing.steps.map(
                (step, index) => (

                  <div
                    key={index}
                    className="
                      flex
                      items-center
                      justify-between
                      rounded-md
                      border border-border
                      bg-secondary
                      px-3 py-2.5
                    "
                  >

                    <div className="
                      flex items-center gap-2
                    ">

                      <StepIcon
                        status={step.status}
                      />

                      <span className="
                        text-sm
                        text-foreground
                      ">
                        {step.name}
                      </span>

                    </div>


                    <span className="
                      text-xs
                      text-muted-foreground
                    ">
                      {step.status}
                    </span>

                  </div>

                )
              )}

            </div>

          </div>

        )}


        {/* VERIFICATION */}

        {healing.verification && (

          <div className="
            rounded-lg
            border border-success/20
            bg-success/5
            p-4
          ">

            <div className="
              mb-4
              flex items-center gap-2
            ">

              <CheckCircle
                size={16}
                className="text-success"
              />

              <h3 className="font-medium">
                Healing Verification
              </h3>

            </div>


            <div className="
              grid grid-cols-2
              gap-4
              md:grid-cols-4
            ">

              <Info
                label="Metric"
                value={
                  healing.verification.metric
                }
              />

              <Info
                label="Before"
                value={
                  healing.verification.before
                }
              />

              <Info
                label="After"
                value={
                  healing.verification.after
                }
              />

              <Info
                label="Result"
                value={
                  healing.verification.result
                }
              />

            </div>

          </div>

        )}

      </div>

    </div>
  )
}


function StepIcon({ status }) {

  switch (status) {

    case 'SUCCESS':
      return (
        <CheckCircle
          size={15}
          className="text-success"
        />
      )

    case 'FAILED':
      return (
        <XCircle
          size={15}
          className="text-destructive"
        />
      )

    case 'RUNNING':
      return (
        <LoaderCircle
          size={15}
          className="
            animate-spin
            text-accent
          "
        />
      )

    default:
      return (
        <Circle
          size={15}
          className="text-muted-foreground"
        />
      )
  }
}


function HealingStatus({ status }) {

  let style = `
    border-border
    bg-secondary
    text-muted-foreground
  `


  if (status === 'SUCCESS') {

    style = `
      border-success/30
      bg-success/10
      text-success
    `
  }


  if (status === 'FAILED') {

    style = `
      border-destructive/30
      bg-destructive/10
      text-destructive
    `
  }


  if (status === 'RUNNING') {

    style = `
      border-accent/30
      bg-accent/10
      text-accent
    `
  }


  return (
    <span className={`
      rounded
      border
      px-2 py-1
      text-xs
      font-semibold
      ${style}
    `}>
      {status}
    </span>
  )
}


function Info({ label, value }) {

  return (
    <div>

      <p className="
        text-xs uppercase
        tracking-wide
        text-muted-foreground
      ">
        {label}
      </p>

      <p className="
        mt-1
        text-sm
        text-foreground
      ">
        {value || 'N/A'}
      </p>

    </div>
  )
}