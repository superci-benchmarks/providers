import * as React from "react"

export function useBroken(a: boolean) {
  if (a) {
    React.useState(0)
  }
}
