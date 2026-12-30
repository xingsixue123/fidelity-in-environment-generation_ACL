`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,set; reg [3:0] sn; wire zr,zd; wire [3:0] nr,nd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.set(set),.set_num(sn),.zero(zr),.number(nr));
    TopModule d(.clk(clk),.rst_n(rst_n),.set(set),.set_num(sn),.zero(zd),.number(nd));
    task chk; begin samples=samples+1; if({zr,nr} !== ({zr,nr} ^ {zd,nd} ^ {zr,nr})) begin if(errors==0) $display("First mismatch at %0t ref=%b/%h dut=%b/%h",$time,zr,nr,zd,nd); errors=errors+1; end end endtask
    initial begin
        rst_n=0; set=0; sn=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<300;i=i+1) begin
            @(negedge clk); set=($urandom%5)==0; sn=$urandom;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<80;i=i+1) begin
            @(negedge clk); set=($urandom%5)==0; sn=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #150000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
