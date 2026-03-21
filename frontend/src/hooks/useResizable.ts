import {
  type RefObject,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

interface UseResizableOptions {
  minWidth: number;
  maxWidth: number;
  initialWidth?: number;
  containerRef?: RefObject<HTMLElement | null>;
}

/**
 * ドラッグによるパネルリサイズを実現するフック。
 * TaskViewの左右パネル分割で使用。初期幅はコンテナの50%で計算する。
 */
export function useResizable({
  minWidth,
  maxWidth,
  initialWidth,
  containerRef,
}: UseResizableOptions) {
  const [width, setWidth] = useState(initialWidth ?? 0);
  const initialized = useRef(false);

  // On mount, compute 50% of container width if containerRef is provided
  useLayoutEffect(() => {
    if (initialized.current) return;
    if (containerRef?.current) {
      const halfWidth = Math.round(containerRef.current.offsetWidth / 2);
      setWidth(Math.min(maxWidth, Math.max(minWidth, halfWidth)));
      initialized.current = true;
    } else if (initialWidth != null) {
      initialized.current = true;
    }
  }, [containerRef, minWidth, maxWidth, initialWidth]);
  const isDragging = useRef(false);
  const startX = useRef(0);
  const startWidth = useRef(0);

  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      isDragging.current = true;
      startX.current = e.clientX;
      startWidth.current = width;
      document.body.style.userSelect = "none";
      document.body.style.cursor = "col-resize";
    },
    [width],
  );

  useEffect(() => {
    function onMouseMove(e: MouseEvent) {
      if (!isDragging.current) return;
      const delta = e.clientX - startX.current;
      const newWidth = Math.min(
        maxWidth,
        Math.max(minWidth, startWidth.current + delta),
      );
      setWidth(newWidth);
    }

    function onMouseUp() {
      if (!isDragging.current) return;
      isDragging.current = false;
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
    }

    document.addEventListener("mousemove", onMouseMove);
    document.addEventListener("mouseup", onMouseUp);
    return () => {
      document.removeEventListener("mousemove", onMouseMove);
      document.removeEventListener("mouseup", onMouseUp);
      if (isDragging.current) {
        document.body.style.userSelect = "";
        document.body.style.cursor = "";
        isDragging.current = false;
      }
    };
  }, [minWidth, maxWidth]);

  return { width, handleMouseDown };
}
