`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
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
always @* begin
 out1=rst&&!sel&&(credit>=price); out2=rst&&sel&&(credit>=price);
 out3=rst&&(credit>price);
end
always @(posedge clk or negedge rst)
 if(!rst) credit<=0;
 else if(credit>=price) credit<=0;
 else if(d1) credit<=credit+1;
 else if(d2) credit<=credit+2;

endmodule
