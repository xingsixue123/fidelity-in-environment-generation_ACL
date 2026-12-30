`timescale 1ns/1ps
`default_nettype wire
// Simple stopwatch.  Asynchronous active-low reset: second = minute = 0.
// second: 0 (after reset) -> 1 -> ... -> 60 -> 1 -> ...; when it wraps 60 -> 1 the minute counter increments.
// When minute reaches 60 the stopwatch pauses (both counters hold: minute = 60, second = 1).
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [5:0] second,
    output reg  [5:0] minute
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else if (minute != 6'd60) begin
            if (second == 6'd60) begin
                second <= 6'd1;
                minute <= minute + 6'd1;
            end else begin
                second <= second + 6'd1;
            end
        end
    end
endmodule
