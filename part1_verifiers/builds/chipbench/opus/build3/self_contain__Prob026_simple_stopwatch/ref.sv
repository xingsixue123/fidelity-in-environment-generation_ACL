// Reference model: stopwatch. After reset second=0, minute=0; each edge second counts 1..60; the edge
// after second==60 sets second=1 and increments minute. Once minute reaches 60 counting stops:
// minute holds 60 and second holds its value (1). (The paused value of second is not specified;
// the testbench accepts 0 or 1 there, but no further counting.)
// Async active-low reset.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    reg [5:0] sec;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sec <= 6'd0; minute <= 6'd0;
        end else if (minute != 6'd60) begin
            if (sec == 6'd60) begin sec <= 6'd1; minute <= minute + 6'd1; end
            else sec <= sec + 6'd1;
        end
    end
    always @(*) second = sec;
endmodule
