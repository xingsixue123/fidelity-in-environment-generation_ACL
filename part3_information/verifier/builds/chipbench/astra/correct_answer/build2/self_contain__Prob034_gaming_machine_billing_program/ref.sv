`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [9:0] money,
    input wire set,
    input wire boost,
    output logic [9:0] remain,
    output logic yellow,
    output logic red
);

wire [1:0] charge=boost?2:1;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin remain<=0;yellow<=0;red<=0;end
 else begin
  yellow<=remain>0 && remain<10;red<=remain<charge;
  if(set)remain<=remain+money;
  else if(remain>=charge)remain<=remain-charge;
 end
endmodule
