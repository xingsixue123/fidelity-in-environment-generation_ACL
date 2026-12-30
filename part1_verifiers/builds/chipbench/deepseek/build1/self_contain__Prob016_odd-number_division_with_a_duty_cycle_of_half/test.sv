`timescale 1ns/1ps
module tb;
    reg clk_in=0; always #5 clk_in=~clk_in;
    reg rst; wire out_r,out_d;
    wire all_r=out_r, all_d=out_d;
    RefModule r(.clk_in(clk_in),.rst(rst),.clk_out7(out_r));
    TopModule d(.clk_in(clk_in),.rst(rst),.clk_out7(out_d));
    integer errors=0,samples=0,i; reg check_on=0;
    task check; begin if(check_on) begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b ref=%b dut=%b",$time,rst,all_r,all_d); end end end endtask
    always @(posedge clk_in) begin #1; check; end
    always @(negedge clk_in) begin #1; check; end
    initial begin
        rst=0; repeat(4) @(negedge clk_in); @(negedge clk_in); rst=1;
        repeat(3) @(negedge clk_in); check_on=1;
        repeat(700) @(negedge clk_in);
        @(negedge clk_in); rst=0; repeat(2) @(negedge clk_in);
        @(negedge clk_in); rst=1;
        repeat(100) @(negedge clk_in);
        @(negedge clk_in); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
