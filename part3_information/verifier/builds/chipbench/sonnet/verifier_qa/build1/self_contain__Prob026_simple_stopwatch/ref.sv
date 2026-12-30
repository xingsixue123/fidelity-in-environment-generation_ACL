module RefModule (
    input            clk,
    input            rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    // second: 0 (after reset) -> 1 .. 60 -> 1 ..., minute++ on the edge where second wraps 60 -> 1.
    // When minute reaches 60 the stopwatch pauses (second = 1, minute = 60) until reset.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else if (minute == 6'd60) begin
            second <= second;
            minute <= minute;
        end else if (second == 6'd60) begin
            second <= 6'd1;
            minute <= minute + 6'd1;
        end else begin
            second <= second + 6'd1;
        end
    end
endmodule
