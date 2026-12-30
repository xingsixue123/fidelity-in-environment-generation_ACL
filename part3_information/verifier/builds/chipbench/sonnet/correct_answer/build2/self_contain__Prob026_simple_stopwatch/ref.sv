// Reference model: stopwatch. After reset second=0, minute=0. Each clock: second 0->1->...->60; the edge after
// second==60 sets second=1 and minute+1. When minute reaches 60 (second=1 at that edge) counting stops.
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
        end else if (minute < 6'd60) begin
            if (second == 6'd60) begin
                second <= 6'd1;
                minute <= minute + 6'd1;
            end else begin
                second <= second + 6'd1;
            end
        end
    end
endmodule
