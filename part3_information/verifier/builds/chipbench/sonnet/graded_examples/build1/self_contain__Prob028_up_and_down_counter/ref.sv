`timescale 1ns/1ps
`default_nettype wire
// Decimal up/down counter (0..9), active-low ASYNCHRONOUS reset.
// zero is a registered flag: it is 1 in the cycle right after the edge at which
// number was 0 (it is registered from the present value of number, not the next one).
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       mode,
    output reg  [3:0] number,
    output reg        zero
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            zero <= (number == 4'd0);
            if (mode)
                number <= (number == 4'd9) ? 4'd0 : number + 4'd1;   // count up 0..9, wrap to 0
            else
                number <= (number == 4'd0) ? 4'd9 : number - 4'd1;   // count down, wrap 0 -> 9
        end
    end
endmodule
