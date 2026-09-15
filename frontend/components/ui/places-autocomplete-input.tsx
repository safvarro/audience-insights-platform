"use client";

import { useEffect, useRef } from "react";
import { Input } from "@/components/ui/input";

const GOOGLE_MAPS_API_KEY = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY;

export interface PlaceSelection {
  address: string;
  lat: number;
  lng: number;
}

interface PlacesAutocompleteInputProps
  extends Omit<React.ComponentProps<typeof Input>, "onChange"> {
  value: string;
  onChange: (value: string) => void;
  onPlaceSelect?: (place: PlaceSelection) => void;
}

let googleMapsLoadPromise: Promise<void> | null = null;

function loadGoogleMapsScript(): Promise<void> {
  if (googleMapsLoadPromise) return googleMapsLoadPromise;

  if (typeof window !== "undefined" && window.google?.maps?.places) {
    googleMapsLoadPromise = Promise.resolve();
    return googleMapsLoadPromise;
  }

  if (!GOOGLE_MAPS_API_KEY) {
    return Promise.reject(new Error("Missing Google Maps API key"));
  }

  googleMapsLoadPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `https://maps.googleapis.com/maps/api/js?key=${GOOGLE_MAPS_API_KEY}&libraries=places`;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => {
      googleMapsLoadPromise = null;
      reject(new Error("Failed to load Google Maps script"));
    };
    document.head.appendChild(script);
  });

  return googleMapsLoadPromise;
}

export function PlacesAutocompleteInput({
  value,
  onChange,
  onPlaceSelect,
  disabled,
  ...props
}: PlacesAutocompleteInputProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const autocompleteRef = useRef<google.maps.places.Autocomplete | null>(null);
  const isInitializedRef = useRef(false);
  const onChangeRef = useRef(onChange);
  const onPlaceSelectRef = useRef(onPlaceSelect);

  onChangeRef.current = onChange;
  onPlaceSelectRef.current = onPlaceSelect;

  useEffect(() => {
    if (isInitializedRef.current || !inputRef.current) return;

    let listener: google.maps.MapsEventListener | null = null;

    loadGoogleMapsScript()
      .then(() => {
        if (!inputRef.current || isInitializedRef.current) return;
        isInitializedRef.current = true;

        const autocomplete = new google.maps.places.Autocomplete(
          inputRef.current,
          {
            types: ["geocode"],
            fields: ["formatted_address", "name", "geometry.location"],
          },
        );

        autocompleteRef.current = autocomplete;
        listener = autocomplete.addListener("place_changed", () => {
          const place = autocomplete.getPlace();
          if (!place.geometry?.location) return;

          const address = place.formatted_address || place.name || "";
          const lat = place.geometry.location.lat();
          const lng = place.geometry.location.lng();

          onChangeRef.current(address);
          onPlaceSelectRef.current?.({ address, lat, lng });
        });
      })
      .catch(() => {
        // Silently fall back to plain text input
      });

    return () => {
      if (listener) google.maps.event.removeListener(listener);
    };
  }, []);

  return (
    <Input
      ref={inputRef}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      {...props}
    />
  );
}
