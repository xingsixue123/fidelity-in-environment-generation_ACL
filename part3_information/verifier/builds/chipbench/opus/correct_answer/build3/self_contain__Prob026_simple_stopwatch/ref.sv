// Reference model: stopwatch. After reset second = minute = 0; each edge: second counts 1..60, and the edge
// after second = 60 sets second = 1 and increments minute; once minute = 60 counting stops.
// Asynchronous active-low reset.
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
                second <= 6'd1; minute <= minute + 6'd1;
            end else
                second <= second + 6'd1;
        end
    end
endmodule
