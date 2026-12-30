`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst,
    input wire d1,
    input wire d2,
    input wire sel,
    output logic out1,
    output logic out2,
    output logic out3);
integer amount;
wire enough=amount >= (sel?5:3);
always @* begin
 out1=rst&&!sel&&enough; out2=rst&&sel&&enough;
 out3=rst&&enough&&(amount>(sel?5:3));
end
always @(posedge clk or negedge rst)
 if(!rst) amount<=0;
 else if(enough) amount<=0;
 else if(d1) amount<=amount+1;
 else if(d2) amount<=amount+2;
endmodule
