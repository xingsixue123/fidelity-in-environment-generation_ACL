`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [3:0] mul_a,
    input wire [3:0] mul_b,
    output reg [7:0] mul_out
);
reg [7:0] pipe_product;
always @(posedge clk or negedge rst_n) if(!rst_n)begin pipe_product<=0;mul_out<=0;end
else begin pipe_product<=mul_a*mul_b;mul_out<=pipe_product;end
endmodule
