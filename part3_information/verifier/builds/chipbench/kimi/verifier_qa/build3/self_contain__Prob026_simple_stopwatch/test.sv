`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0;
    wire [5:0] rs,rm,ds,dm;
    integer errors=0,samples=0;
    always #1 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.second(rs),.minute(rm));TopModule d(.clk(clk),.rst_n(rst_n),.second(ds),.minute(dm));
    always @(posedge clk or negedge clk or negedge rst_n)begin #0.1;samples=samples+1;if({rs,rm}!==({rs,rm}^{ds,dm}^{rs,rm}))errors=errors+1;end
    initial begin #0.5 rst_n=1;repeat(3720)@(negedge clk);rst_n=0;#0.3;@(negedge clk);rst_n=1;repeat(150)@(negedge clk);#0.2 $finish;end
    initial begin #20000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
