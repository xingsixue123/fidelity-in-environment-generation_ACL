// Reference: stopwatch. second counts 1..60 (0 only after reset); the edge after second shows 60
// sets second to 1 and increments minute; when minute reaches 60 everything freezes (second = 1,
// minute = 60) until reset. Async active-low reset.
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
