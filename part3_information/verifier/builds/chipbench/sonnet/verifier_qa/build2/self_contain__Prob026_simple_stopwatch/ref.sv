module RefModule (
    input clk,
    input rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    // second: 0 (reset) -> 1 .. 60 -> 1 ..; minute increments on the edge where second goes 60 -> 1;
    // when minute reaches 60 the stopwatch pauses (second stays 1, minute stays 60) until reset.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else if (minute == 6'd60) begin
            // paused
        end else if (second == 6'd60) begin
            second <= 6'd1;
            minute <= minute + 6'd1;
        end else begin
            second <= second + 6'd1;
        end
    end
endmodule
