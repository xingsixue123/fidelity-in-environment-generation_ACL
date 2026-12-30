`timescale 1ns/1ps
`default_nettype wire
// Hexadecimal settable counter with a one-cycle-delayed output stage.
//  count  : internal counter; async active-low reset to 0; set ? set_num : count + 1 at every rising edge.
//  number : registered copy of count (lags it by exactly one cycle); zero = registered (count == 0), i.e. zero == (number == 0)
//           for every cycle after the first clock edge following reset.
//  While rst_n is low: count = number = zero = 0 (asynchronously).  zero rises at the first clk edge after rst_n goes high.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       set,
    input  wire [3:0] set_num,
    output reg        zero,
    output reg  [3:0] number
);
    reg [3:0] count;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count  <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            count  <= set ? set_num : count + 4'd1;
            number <= count;
            zero   <= (count == 4'd0);
        end
    end
endmodule
