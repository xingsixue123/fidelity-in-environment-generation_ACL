`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst,
    input wire d1,
    input wire d2,
    input wire sel,
    output logic out1,
    output logic out2,
    output logic out3
);

integer credit;
wire [3:0] price=sel?5:3;
assign out1=rst && !sel && credit>=price;
assign out2=rst && sel && credit>=price;
assign out3=rst && credit>price;
always @(posedge clk or negedge rst)
 if(!rst)credit<=0;
 else if(credit>=price)credit<=0;
 else credit<=credit+(d1?1:d2?2:0);
endmodule
