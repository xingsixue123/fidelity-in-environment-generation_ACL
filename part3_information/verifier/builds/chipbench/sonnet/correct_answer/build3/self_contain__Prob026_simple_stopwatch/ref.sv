// Reference model: simple stopwatch.
// second: 0 after reset, then 1..60 cyclic; minute increments when second wraps 60 -> 1;
// counting stops (both counters frozen) once minute == 60.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    wire running = (minute != 6'd60);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else if (running) begin
            if (second == 6'd60) begin
                second <= 6'd1;
                minute <= minute + 6'd1;
            end else begin
                second <= second + 6'd1;
            end
        end
    end
endmodule
