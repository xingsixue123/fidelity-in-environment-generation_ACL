module RefModule (
    input            clk,
    input            rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    // Asynchronous active-low reset to 0/0. second counts 1..60, wrapping to 1
    // and incrementing minute; once minute reaches 60 everything holds.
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
