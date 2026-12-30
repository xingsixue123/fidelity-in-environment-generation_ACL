`timescale 1ns/1ps
module tb;
    reg clk_in=0; always #5 clk_in=~clk_in;
    reg rst; wire or7,od7; integer errors=0,samples=0;
    RefModule r(.clk_in(clk_in),.rst(rst),.clk_out7(or7));
    TopModule d(.clk_in(clk_in),.rst(rst),.clk_out7(od7));
    task chk; begin samples=samples+1; if(or7 !== (or7 ^ od7 ^ or7)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,or7,od7); errors=errors+1; end end endtask
    always @(posedge clk_in) #1 chk;
    always @(negedge clk_in) #1 chk;
    initial begin
        rst=0;
        repeat(3) @(negedge clk_in);
        rst=1;
        repeat(10) @(negedge clk_in);
        @(negedge clk_in); rst=0;
        @(posedge clk_in); @(negedge clk_in); rst=1;
        repeat(25) @(negedge clk_in);
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
