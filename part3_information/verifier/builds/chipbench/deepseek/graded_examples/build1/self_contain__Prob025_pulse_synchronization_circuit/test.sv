`timescale 1ns/1ps
module tb;
    reg clk_fast=0; always #5 clk_fast=~clk_fast;
    reg clk_slow=0; always #50 clk_slow=~clk_slow;
    reg rst_n, data_in;
    wire out_r, out_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(out_r));
    TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(out_d));
    task check; begin
        samples=samples+1;
        if(out_d!==out_r) begin
            if(errors<5) $display("MISMATCH at %0t: di=%b ref=%b dut=%b",$time,data_in,out_r,out_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk_slow) begin #1; check; end
    always @(negedge clk_slow) begin #1; check; end
    initial begin
        rst_n=0; data_in=0;
        #120 rst_n=1;
        for(i=0;i<25;i=i+1) begin
            @(negedge clk_fast); data_in=1;
            @(negedge clk_fast); data_in=0;
            repeat(60) @(negedge clk_fast);
        end
        @(negedge clk_fast); rst_n=0; #1; check;
        repeat(3) @(negedge clk_slow);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
