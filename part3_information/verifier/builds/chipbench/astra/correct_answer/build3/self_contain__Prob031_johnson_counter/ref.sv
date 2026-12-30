`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 output logic [4-1:0] Q
);

always @(posedge clk or negedge rst_n) if(!rst_n) Q<=0; else Q<={~Q[0],Q[3:1]};

endmodule
