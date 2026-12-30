`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    output logic [3:0] Q
);

always @(posedge clk or negedge rst_n)
 if(!rst_n)Q<=0;else Q<={~Q[0],Q[3:1]};
endmodule
