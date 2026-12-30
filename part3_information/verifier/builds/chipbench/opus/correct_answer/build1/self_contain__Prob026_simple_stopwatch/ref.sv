`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: stopwatch.  From reset (0,0): second 1..60, at 60 -> 1 and minute+1;
// once minute is 60 both counters stop (minute=60, second=1).  rst_n asynchronous.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0; minute <= 6'd0;
        end else if (minute != 6'd60) begin
            if (second == 6'd60) begin
                second <= 6'd1;
                minute <= minute + 6'd1;
            end else
                second <= second + 6'd1;
        end
    end
endmodule
