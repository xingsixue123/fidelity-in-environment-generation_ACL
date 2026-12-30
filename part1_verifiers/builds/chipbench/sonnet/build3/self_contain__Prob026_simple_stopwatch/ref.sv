// Reference: simple stopwatch. After reset second=0, minute=0.
// second: 0 -> 1 -> ... -> 60 -> 1 (minute+1); once minute reaches 60 everything holds (second=1, minute=60).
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
