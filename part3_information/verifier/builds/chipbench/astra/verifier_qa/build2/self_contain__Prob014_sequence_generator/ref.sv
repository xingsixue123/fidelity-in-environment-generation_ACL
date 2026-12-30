`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic data);
reg [5:0] rotation;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin rotation<=6'b001011; data<=0; end
 else begin data<=rotation[5]; rotation<={rotation[4:0],rotation[5]}; end
endmodule
