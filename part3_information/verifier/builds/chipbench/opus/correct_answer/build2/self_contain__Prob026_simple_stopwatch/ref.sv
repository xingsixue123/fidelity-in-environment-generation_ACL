module RefModule (
    input            clk,
    input            rst_n,    // active-low asynchronous reset
    output reg [5:0] second,
    output reg [5:0] minute
);
    wire paused = (minute == 6'd60);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else if (!paused) begin
            if (second == 6'd60) begin
                second <= 6'd1;                 // 1..60, 60 wraps to 1
                minute <= minute + 6'd1;        // and carries into the minute counter
            end else begin
                second <= second + 6'd1;
            end
        end
    end
endmodule
