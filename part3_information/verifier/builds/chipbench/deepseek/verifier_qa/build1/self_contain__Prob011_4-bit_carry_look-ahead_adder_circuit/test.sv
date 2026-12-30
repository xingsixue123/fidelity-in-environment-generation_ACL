`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [3:0] A,B; reg ci; wire [3:0] sr,sd; wire cr,cd; integer errors=0,samples=0,i;
    RefModule r(.A_in(A),.B_in(B),.C_1(ci),.S(sr),.CO(cr));
    TopModule d(.A_in(A),.B_in(B),.C_1(ci),.S(sd),.CO(cd));
    task chk; begin samples=samples+1; if({sr,cr} !== ({sr,cr} ^ {sd,cd} ^ {sr,cr})) begin if(errors==0) $display("First mismatch at %0t",$time); errors=errors+1; end end endtask
    initial begin
        A=0;B=0;ci=0; @(negedge clk);
        for(i=0;i<1024;i=i+1) begin {A,B,ci}=i; #1; chk; @(negedge clk); end
        for(i=0;i<200;i=i+1) begin A=$urandom;B=$urandom;ci=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
