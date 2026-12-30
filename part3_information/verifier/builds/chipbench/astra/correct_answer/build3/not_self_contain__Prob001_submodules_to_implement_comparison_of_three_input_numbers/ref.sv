`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire [8-1:0] a,
 input wire [8-1:0] b,
 input wire [8-1:0] c,
 output logic [8-1:0] d
);

reg [7:0] first;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin first<=0; d<=0; end
 else begin first<=(a<b)?((a<c)?a:c):((b<c)?b:c); d<=first; end

endmodule
