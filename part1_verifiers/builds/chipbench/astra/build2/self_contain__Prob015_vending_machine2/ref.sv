`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst,
    input wire d1,
    input wire d2,
    input wire sel,
    output reg out1,
    output reg out2,
    output reg out3
);
integer credit;
always @*begin out1=0;out2=0;out3=0;if(rst)begin
out1=!sel && credit>=3;out2=sel && credit>=5;out3=(out1||out2) && credit>(sel?5:3);end end
always @(posedge clk or negedge rst)if(!rst)credit<=0;
else if(out1||out2)credit<=0;else if(d1)credit<=credit+1;else if(d2)credit<=credit+2;
endmodule
