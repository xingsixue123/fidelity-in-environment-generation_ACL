// Reference: stopwatch. After reset second=0, minute=0. second counts 1..60 (first count edge after reset gives 1);
// when second==60 the next edge wraps it to 1 and minute increments. When minute reaches 60 (second==1 at that point)
// the stopwatch pauses (both counters hold). Async active-low reset clears both counters.
module RefModule (
    input clk,
    input rst_n,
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
