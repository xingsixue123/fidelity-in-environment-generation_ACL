// Reference model: simple stopwatch. After the async active-low reset both counters are 0; the first edge
// makes second = 1. second counts 1..60; on the edge where it is 60 it wraps to 1 and minute += 1.
// When minute reaches 60 (i.e. minute == 60, second == 1) counting pauses: both registers hold.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else if (minute == 6'd60) begin
            second <= second;     // paused
            minute <= minute;
        end else if (second == 6'd60) begin
            second <= 6'd1;
            minute <= minute + 6'd1;
        end else begin
            second <= second + 6'd1;
        end
    end
endmodule
