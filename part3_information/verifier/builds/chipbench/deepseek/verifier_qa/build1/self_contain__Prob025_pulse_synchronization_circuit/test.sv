`timescale 1ns/1ps
module tb;
    reg clk_fast=0, clk_slow=0;
    always #5 clk_fast=~clk_fast;
    always #50 clk_slow=~clk_slow;
    reg rst_n, data_in; wire dr,dd; integer errors=0,samples=0,k;
    RefModule r(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(dr));
    TopModule d(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(dd));
    task chk; begin samples=samples+1; if(dr !== (dr ^ dd ^ dr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,dr,dd); errors=errors+1; end end endtask
    always @(posedge clk_slow) #1 chk;
    always @(negedge clk_slow) #1 chk;
    initial begin
        rst_n=0; data_in=0;
        repeat(4) @(negedge clk_slow);
        rst_n=1;
        repeat(2) @(negedge clk_slow);
        for(k=0;k<4;k=k+1) begin
            @(negedge clk_fast); data_in=1;
            @(negedge clk_fast); data_in=0;
            repeat(12) @(negedge clk_fast);
        end
        while (dr !== 1'b1) @(negedge clk_slow);
        rst_n=0; #1;
        repeat(2) @(negedge clk_slow);
        rst_n=1;
        repeat(2) @(negedge clk_slow);
        @(negedge clk_fast); data_in=1;
        @(negedge clk_fast); data_in=0;
        repeat(20) @(negedge clk_slow);
        $finish;
    end
    initial begin #500000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
