`timescale 1ns/1ps
module tb;
    reg clk_in=0,rst=0;wire rc,dc;integer errors=0,samples=0;
    always #5 clk_in=~clk_in;
    RefModule r(.clk_in(clk_in),.rst(rst),.clk_out7(rc));TopModule d(.clk_in(clk_in),.rst(rst),.clk_out7(dc));
    always @(posedge clk_in or negedge clk_in or negedge rst)begin #1;samples=samples+1;if(rc!==(rc^dc^rc))errors=errors+1;end
    initial begin #7 rst=1;repeat(100)@(negedge clk_in);#2 rst=0;#3;@(negedge clk_in);rst=1;repeat(100)@(negedge clk_in);#2 $finish;end
    initial begin #6000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
