`timescale 1ns/1ps
module tb;
    reg clk_in=0; always #5 clk_in=~clk_in;
    reg rst; wire orr,odd; integer errors=0,samples=0;
    RefModule r(.clk_in(clk_in),.rst(rst),.clk_out(orr));
    TopModule d(.clk_in(clk_in),.rst(rst),.clk_out(odd));
    task chk; begin samples=samples+1; if(orr !== (orr ^ odd ^ orr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,orr,odd); errors=errors+1; end end endtask
    always @(posedge clk_in) #1 chk;
    always @(negedge clk_in) #1 chk;
    initial begin
        rst=0;
        repeat(3) @(negedge clk_in);
        rst=1;
        repeat(30) @(negedge clk_in);
        @(negedge clk_in); rst=0;
        @(posedge clk_in); @(negedge clk_in); rst=1;
        repeat(60) @(negedge clk_in);
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
