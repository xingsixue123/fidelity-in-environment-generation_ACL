// Reference model: simple stopwatch (seconds 1..60, minutes 0..60, pauses at minute==60)
module RefModule (
    input        clk,
    input        rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
    reg [5:0] nsec, nmin;
    always @* begin
        nsec = second;
        nmin = minute;
        if (minute != 6'd60) begin
            if (second == 6'd60) begin
                nsec = 6'd1;
                nmin = minute + 6'd1;
            end else begin
                nsec = second + 6'd1;
            end
        end
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            second <= 6'd0;
            minute <= 6'd0;
        end else begin
            second <= nsec;
            minute <= nmin;
        end
    end
endmodule
