`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [3:0] mul_a,
    input wire [3:0] mul_b,
    output logic [7:0] mul_out
);

reg [7:0] pending;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin pending<=0;mul_out<=0;end
 else begin pending<=mul_a*mul_b;mul_out<=pending;end
endmodule
