`timescale 1ns/1ps
module tb;
    reg clk_in=0,rst=0;wire rc,dc;integer errors=0,samples=0;
    always #2 clk_in=~clk_in;
    RefModule r(.clk_in(clk_in),.rst(rst),.clk_out(rc));TopModule d(.clk_in(clk_in),.rst(rst),.clk_out(dc));
    always @(posedge clk_in or negedge clk_in or negedge rst)begin #0.2;samples=samples+1;if(rc!==(rc^dc^rc))errors=errors+1;end
    initial begin #3 rst=1;repeat(1800)@(negedge clk_in);#1 rst=0;#1;@(negedge clk_in);rst=1;repeat(900)@(negedge clk_in);#1 $finish;end
    initial begin #20000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
