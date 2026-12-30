`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0;wire[3:0]rq,dq;integer errors=0,samples=0;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.Q(rq));TopModule d(.clk(clk),.rst_n(rst_n),.Q(dq));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rq!==(rq^dq^rq))errors=errors+1;end
    initial begin #7 rst_n=1;repeat(40)@(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;repeat(40)@(negedge clk);#2 $finish;end
    initial begin #3000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
