`timescale 1ns/1ps
module tb;
    reg clk_fast=0; always #5 clk_fast=~clk_fast;
    reg clk_slow=0; always #50 clk_slow=~clk_slow;
    reg rst_n,data_in; wire do_r,do_d;
    wire all_r=do_r, all_d=do_d;
    RefModule r(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(do_r));
    TopModule d(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(do_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b di=%b ref=%b dut=%b",$time,rst_n,data_in,all_r,all_d); end end endtask
    always @(posedge clk_fast) begin #1; check; end
    always @(posedge clk_slow) begin #1; check; end
    initial begin
        rst_n=0;data_in=0; repeat(6) @(negedge clk_fast);
        @(negedge clk_fast); rst_n=1;
        repeat(10) @(negedge clk_fast);
        // pulse data_in for one fast cycle at several well-separated times
        @(negedge clk_fast); data_in=1;
        @(negedge clk_fast); data_in=0;
        repeat(60) @(negedge clk_fast);
        @(negedge clk_fast); data_in=1;
        @(negedge clk_fast); data_in=0;
        repeat(60) @(negedge clk_fast);
        @(negedge clk_fast); data_in=1;
        @(negedge clk_fast); data_in=0;
        repeat(80) @(negedge clk_fast);
        for(i=0;i<200;i=i+1) begin @(negedge clk_fast); data_in=($urandom%30==0); if(i%80==0) rst_n=($urandom%8==0); end
        repeat(60) @(negedge clk_fast);
        @(negedge clk_fast); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
