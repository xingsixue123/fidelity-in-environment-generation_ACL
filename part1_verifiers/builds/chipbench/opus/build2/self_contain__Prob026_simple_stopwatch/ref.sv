`timescale 1 ps/1 ps
// Reference: stopwatch. After reset second=minute=0; second counts 1..60 (0 -> 1 at the first edge);
// the edge with second==60 sets second=1 and minute+1; once minute==60 both counters hold
// (final state minute=60, second=1). Asynchronous active-low reset.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [5:0] second,
    output reg  [5:0] minute
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0; minute <= 6'd0;
        end else if (minute == 6'd60) begin
            // paused
        end else if (second == 6'd60) begin
            second <= 6'd1; minute <= minute + 6'd1;
        end else begin
            second <= second + 6'd1;
        end
    end
endmodule
