// Reference: decimal up/down counter (mode=1 up 0..9, mode=0 down 9..0); zero is registered from
// the current number (high in the cycle after number is 0). Async active-low reset.
module RefModule (
    input            clk,
    input            rst_n,
    input            mode,
    output reg [3:0] number,
    output reg       zero
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)    number <= 4'd0;
        else if (mode) number <= (number >= 4'd9) ? 4'd0 : number + 4'd1;
        else           number <= (number == 4'd0) ? 4'd9 : number - 4'd1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) zero <= 1'b0;
        else        zero <= (number == 4'd0);
    end
endmodule
