`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,set=0;
    reg [3:0] set_num=0;
    wire rz,dz;wire[3:0]rn,dn;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(rz),.number(rn));
    TopModule d(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(dz),.number(dn));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rz,rn}!==({rz,rn}^{dz,dn}^{rz,rn}))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<500;i=i+1)begin @(negedge clk);set=($urandom_range(0,5)==0);set_num=$urandom;end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;repeat(40)begin @(negedge clk);set=0;end
        #2 $finish;
    end
    initial begin #15000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
