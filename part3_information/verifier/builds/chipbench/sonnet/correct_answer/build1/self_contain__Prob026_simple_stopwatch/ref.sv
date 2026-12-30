// Reference model: simple stopwatch.
// Asynchronous active-low reset: second=0, minute=0.
// Afterwards second counts 1..60; when second is 60 the next edge wraps it to 1 and increments minute.
// When minute reaches 60 (together with second=1) the stopwatch pauses (both counters hold).
module RefModule (
    input            clk,
    input            rst_n,        // active low, asynchronous
    output reg [5:0] second,
    output reg [5:0] minute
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
