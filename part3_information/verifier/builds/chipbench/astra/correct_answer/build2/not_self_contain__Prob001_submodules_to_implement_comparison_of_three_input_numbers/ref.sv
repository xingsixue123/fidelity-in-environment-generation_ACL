`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [7:0] a,
    input wire [7:0] b,
    input wire [7:0] c,
    output logic [7:0] d
);

reg [7:0] pending;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin pending<=0;d<=0;end
 else begin pending<=(a<b && a<c)?a:(b<c)?b:c;d<=pending;end
endmodule
