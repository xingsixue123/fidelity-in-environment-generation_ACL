`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,mode; wire [3:0] nr,nd; wire zr,zd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.mode(mode),.number(nr),.zero(zr));
    TopModule d(.clk(clk),.rst_n(rst_n),.mode(mode),.number(nd),.zero(zd));
    task chk; begin samples=samples+1; if({nr,zr} !== ({nr,zr} ^ {nd,zd} ^ {nr,zr})) begin if(errors==0) $display("First mismatch at %0t ref=%h/%b dut=%h/%b",$time,nr,zr,nd,zd); errors=errors+1; end end endtask
    initial begin
        rst_n=0; mode=1;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<400;i=i+1) begin @(negedge clk); mode=$urandom&1; @(posedge clk); #1; chk; end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<100;i=i+1) begin @(negedge clk); mode=$urandom&1; @(posedge clk); #1; chk; end
        $finish;
    end
    initial begin #150000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
