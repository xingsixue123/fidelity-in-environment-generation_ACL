`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,mode=1;
    wire rz,dz;wire[3:0]rn,dn;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.mode(mode),.number(rn),.zero(rz));TopModule d(.clk(clk),.rst_n(rst_n),.mode(mode),.number(dn),.zero(dz));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rz,rn}!==({rz,rn}^{dz,dn}^{rz,rn}))errors=errors+1;end
    initial begin #7 rst_n=1;for(i=0;i<500;i=i+1)begin @(negedge clk);mode=(i%37<18);end @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;repeat(40)begin @(negedge clk);mode=$urandom;end #2 $finish;end
    initial begin #15000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
