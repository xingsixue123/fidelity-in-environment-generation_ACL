`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] a,
    input wire [7:0] b,
    input wire [7:0] c,
    output reg [7:0] d
);
reg [7:0] pending;
always @(posedge clk or negedge rst_n) if(!rst_n) begin pending<=0;d<=0;end
else begin pending <= (a<b)?((a<c)?a:c):((b<c)?b:c); d<=pending;end
endmodule
